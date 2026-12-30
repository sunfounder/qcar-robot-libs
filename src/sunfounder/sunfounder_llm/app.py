"""Qcar Cloud LLM voice demo.

English web chat using Arduino CloudLLM plus on-board voice input, a Qcar body
with conversation-state LEDs, idle liveliness, bounded voice-commanded turns,
and Edge TTS spoken answers.

The Brick reads API_KEY from App Lab's CloudLLM Brick configuration. The
constants below are Brick defaults and should not contain a committed key.
Do not commit or share a real key.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

# ============================================================================
# BRICK DEFAULTS
# ============================================================================
# API_KEY is intentionally empty: the host App's CloudLLM Brick Configuration
# supplies API_KEY to the Brick environment.
API_KEY = ""
# "auto" (detect from the key prefix), "openai", "anthropic", "google" or "custom".
API_PROVIDER = "auto"

# Optional model name, e.g. "gpt-4o-mini" (OpenAI), "claude-sonnet-5" (Anthropic),
# "gemini-3.6-flash" (Google). Leave "" to use the default listed below.
API_MODEL = ""

# Only for another OpenAI-compatible endpoint, e.g. "https://api.deepseek.com/v1".
# A non-empty API_BASE_URL switches the demo into custom-endpoint mode; then
# API_MODEL is required and must be the raw model name that endpoint expects.
API_BASE_URL = ""

# Speech-to-text currently uses OpenAI's transcription API. Leave "" to use
# API_KEY when it is an OpenAI key (auto-selected). The host App can set the
# optional Brick variable VOICE_API_KEY when the chat provider is not OpenAI.
VOICE_API_KEY = ""
# Optional environment overrides, exposed as Brick variables.
API_PROVIDER = os.environ.get("API_PROVIDER", API_PROVIDER).strip() or "auto"
API_MODEL = os.environ.get("API_MODEL", API_MODEL).strip()
if API_MODEL.lower() in {"default", "auto"}:
    API_MODEL = ""
API_BASE_URL = os.environ.get("API_BASE_URL", API_BASE_URL).strip()
if API_BASE_URL.lower() in {"default", "auto", "none"}:
    API_BASE_URL = ""
# ============================================================================

from arduino.app_bricks.cloud_llm import CloudLLM, CloudModel
from arduino.app_bricks.web_ui import WebUI
from arduino.app_utils import App, Bridge

from .chat_core import (
    MAX_CHARS,
    ChatBusy,
    ChatService,
    ChatUnavailable,
    choose_api_key,
    choose_provider,
    choose_voice_key,
    clean_text,
    model_id_for_provider,
)
from .qcar_hardware import QCar
from .audio_setup import ensure_capture_route
from .mic_test import MicTestSession
from .qcar_body import IDLE, UnoQCar
from .voice_io import Speaker, capture as capture_microphone, transcribe
from .voice_session import VoiceSession

SYSTEM_PROMPT = (
    "You are Qcar, a small friendly robot car made with Arduino. "
    "Always reply in English. Keep answers short, natural, and easy to read aloud; "
    "usually one or two sentences. Be honest when you do not know something. "
    "Do not claim to see, move, or control anything unless you have been given "
    "that capability."
)

# Default model per provider when API_MODEL is empty.  OpenAI uses gpt-4o-mini,
# which the cloud-LLM app already on this lab board is using successfully.
PROVIDER_DEFAULTS = {
    "anthropic": CloudModel.ANTHROPIC_CLAUDE,
    "openai": "openai:gpt-4o-mini",
    "google": CloudModel.GOOGLE_GEMINI,
}

TTS_VOICE = "en-US-JennyNeural"
SPEAK_TEXT_REPLIES = True
TTS_TEST_TEXT = "Hello. I am Qcar. I can speak with cloud text to speech."
LISTEN_WAIT_S = 6.0
SILENT_TURNS_BEFORE_IDLE = 2

ENV_API_KEY = os.environ.get("API_KEY", "").strip()
EFFECTIVE_KEY = choose_api_key(API_KEY, ENV_API_KEY)
BASE_URL = (API_BASE_URL or "").strip()

provider_name = "unknown"
model = ""
init_error = ""

try:
    provider_name = choose_provider(EFFECTIVE_KEY, API_PROVIDER, BASE_URL)
except ValueError as exc:
    init_error = str(exc)

if not init_error:
    if provider_name == "custom":
        if not BASE_URL:
            init_error = "API_PROVIDER is 'custom' but API_BASE_URL is empty."
        elif not (API_MODEL or "").strip():
            init_error = "API_PROVIDER is 'custom' but API_MODEL is empty."
        else:
            model = (API_MODEL or "").strip()
    elif provider_name in PROVIDER_DEFAULTS:
        model = model_id_for_provider(provider_name, API_MODEL) or PROVIDER_DEFAULTS[provider_name]
    else:
        init_error = "Unknown API_PROVIDER. Use auto, openai, anthropic, google or custom."

if not init_error and not EFFECTIVE_KEY:
    init_error = (
        "No API key is configured. Set API_KEY in App Lab's CloudLLM Brick "
        "Configuration, then restart the app."
    )

model_display = getattr(model, "value", str(model)) if model else ""
VOICE_KEY = choose_voice_key(
    os.environ.get("VOICE_API_KEY", VOICE_API_KEY), EFFECTIVE_KEY, provider_name
)

llm = None
if not init_error:
    try:
        cloud_kwargs = {
            "model": model,
            "system_prompt": SYSTEM_PROMPT,
            "api_key": EFFECTIVE_KEY,
            "timeout": 45,
            "temperature": 0.4,
            "max_tokens": 220,
        }
        if BASE_URL:
            cloud_kwargs["base_url"] = BASE_URL
        llm = CloudLLM(**cloud_kwargs).with_memory(max_messages=10)
        print(
            f"[CHAT] CloudLLM ready: provider={provider_name} model={model_display}",
            flush=True,
        )
    except Exception as exc:  # noqa: BLE001 - the page must still load and explain
        init_error = "CloudLLM failed to initialize. Check the App Lab logs."
        print(f"[CHAT] CloudLLM init failed: {type(exc).__name__}: {exc}", flush=True)
else:
    print(f"[CHAT] {init_error}", flush=True)

service = ChatService(llm)
ui = WebUI(
    port=7000,
    assets_dir_path=str(Path(__file__).resolve().parent / "static"),
)

# ------------------------------------------------------------------- robot body
qcar = QCar()
Bridge.provide("qcar_telemetry", qcar.on_telemetry)
body = UnoQCar(qcar)
if not body.start():
    print("[BODY] Qcar MCU not ready at startup; the 20 Hz loop will keep retrying.", flush=True)

# ----------------------------------------------------------------- voice wiring
speaker = Speaker()
# The app owns the capture routing it needs. Keep this out of host UCM/systemd
# files so a fresh board or a power cycle works with no SSH setup.
ensure_capture_route()
speaker_lock = threading.Lock()
tts_state_lock = threading.Lock()
tts_active_count = 0
# One admission lock for all interactive modes (chat / voice / microphone test).
session_lock = threading.Lock()
chat_inflight = False


def tts_is_busy() -> bool:
    with tts_state_lock:
        return tts_active_count > 0


def speak_text(text: str) -> None:
    """Speak text via the cloud TTS path, serialized across all callers."""
    global tts_active_count
    with tts_state_lock:
        tts_active_count += 1
    try:
        with speaker_lock:
            speaker.say(text, TTS_VOICE)
    finally:
        with tts_state_lock:
            tts_active_count -= 1


def start_tts(text: str, on_done=None):
    """Run TTS off the WebUI handler thread; on_done(ok, error) is optional."""
    def worker() -> None:
        error = ""
        try:
            speak_text(text)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
            print(f"[TTS] failed: {error}", flush=True)
        if on_done is not None:
            try:
                on_done(not error, error)
            except Exception as exc:  # noqa: BLE001
                print(f"[TTS] callback failed: {exc}", flush=True)

    thread = threading.Thread(target=worker, name="qcar-tts", daemon=True)
    thread.start()
    return thread


def mic_capture(stop_event):
    # One microphone stream per utterance; the session loops for follow-ups.
    # Pause the wheel wiggles as soon as speech starts, so motor noise is not
    # recorded with the user's voice. The gimbal scan and LED continue.
    def on_speech_start():
        body.pause_liveliness_wheels()

    try:
        return capture_microphone(
            stop_event=stop_event,
            wait_s=LISTEN_WAIT_S,
            on_speech_start=on_speech_start,
        )
    finally:
        body.resume_liveliness_wheels()


def send_voice_state(payload) -> None:
    ui.send_message("voice_state", payload)


def send_voice_transcript(text: str) -> None:
    ui.send_message("voice_transcript", {"text": text})


def send_voice_reply(ok: bool, text: str) -> None:
    ui.send_message("voice_reply", {"ok": bool(ok), "text": text})


voice = VoiceSession(
    body=body,
    chat=service,
    capture=mic_capture,
    transcribe=transcribe,
    speak=speak_text,
    send_state=send_voice_state,
    send_transcript=send_voice_transcript,
    send_reply=send_voice_reply,
    api_key=VOICE_KEY,
    silent_turns=SILENT_TURNS_BEFORE_IDLE,
    log=lambda message: print(message, flush=True),
)

voice_hint = ""
if not VOICE_KEY:
    if provider_name == "openai":
        voice_hint = (
            "Voice input needs an OpenAI API key. Set API_KEY in App Lab's "
            "CloudLLM Brick Configuration."
        )
    else:
        voice_hint = (
            "Voice input uses OpenAI speech-to-text; set VOICE_API_KEY in the "
            "Brick configuration, or use an OpenAI chat key."
        )

print(
    f"[VOICE] speech-to-text configured: {bool(VOICE_KEY)}; "
    f"TTS voice={TTS_VOICE}; silent turns before idle={SILENT_TURNS_BEFORE_IDLE}",
    flush=True,
)


# ------------------------------------------------------------- microphone test
def mic_test_capture(stop_event):
    # No body animation here: this mode isolates microphone -> transcript.
    def on_speech_start():
        ui.send_message(
            "mic_test_state",
            {"active": True, "message": "Hearing speech — recording…", "ready": True},
        )

    return capture_microphone(
        stop_event=stop_event,
        wait_s=LISTEN_WAIT_S,
        on_speech_start=on_speech_start,
    )


def send_mic_test_state(payload) -> None:
    ui.send_message("mic_test_state", payload)


def send_mic_test_result(payload) -> None:
    ui.send_message("mic_test_result", payload)


mic_test = MicTestSession(
    capture=mic_test_capture,
    transcribe=transcribe,
    api_key=VOICE_KEY,
    send_result=send_mic_test_result,
    send_state=send_mic_test_state,
    log=lambda message: print(message, flush=True),
)
print(f"[MIC TEST] ready={bool(VOICE_KEY)}", flush=True)


# ------------------------------------------------------------------ UI payloads
def send_chat_state(client=None) -> None:
    payload = {
        "ready": service.ready,
        "configured": bool(EFFECTIVE_KEY),
        "provider": provider_name,
        "model": model_display,
        "error": init_error,
        "max_chars": MAX_CHARS,
        "voice_ready": bool(VOICE_KEY),
        "voice_hint": voice_hint,
    }
    if client is None:
        ui.send_message("chat_state", payload)
    else:
        ui.send_message("chat_state", payload, client)


def send_voice_state(client=None) -> None:
    payload = voice.snapshot()
    if client is None:
        ui.send_message("voice_state", payload)
    else:
        ui.send_message("voice_state", payload, client)


# --------------------------------------------------------------------- handlers
def on_chat(client=None, data=None) -> None:
    global chat_inflight
    data = data if isinstance(data, dict) else {}
    # ``rc`` marks this project's page; stale tabs of other apps are ignored.
    if not data.get("rc"):
        return
    seq = data.get("seq")
    with session_lock:
        if voice.busy:
            busy_error = "Voice mode is active. End voice mode before typing."
        elif mic_test.busy:
            busy_error = "Microphone test is active. Stop it before typing."
        elif chat_inflight or service.busy:
            busy_error = "I am still answering the previous message. Please wait."
        else:
            busy_error = ""
            chat_inflight = True
    if busy_error:
        ui.send_message(
            "chat_reply",
            {"ok": False, "seq": seq, "error": busy_error},
            client,
        )
        return
    text = clean_text(data.get("text"))
    if not text:
        with session_lock:
            chat_inflight = False
        ui.send_message(
            "chat_reply",
            {"ok": False, "seq": seq, "error": "Please type a message first."},
            client,
        )
        return
    try:
        answer = service.ask(text)
    except ChatBusy:
        ui.send_message(
            "chat_reply",
            {
                "ok": False,
                "seq": seq,
                "error": "I am still answering the previous message. Please wait.",
            },
            client,
        )
        return
    except ChatUnavailable:
        ui.send_message(
            "chat_reply",
            {"ok": False, "seq": seq, "error": init_error or "CloudLLM is not configured."},
            client,
        )
        return
    except Exception as exc:  # noqa: BLE001 - never show raw provider errors to the page
        print(f"[CHAT] request failed: {type(exc).__name__}: {exc}", flush=True)
        ui.send_message(
            "chat_reply",
            {
                "ok": False,
                "seq": seq,
                "error": "The cloud model request failed. Check the network, API key and model.",
            },
            client,
        )
        return
    finally:
        with session_lock:
            chat_inflight = False
    if not answer:
        answer = "I do not have an answer for that."
    ui.send_message(
        "chat_reply",
        {
            "ok": True,
            "seq": seq,
            "text": answer,
            "provider": provider_name,
            "model": model_display,
        },
        client,
    )
    print(f"[CHAT] replied ({len(answer)} chars) model={model_display}", flush=True)
    if SPEAK_TEXT_REPLIES:
        # Speak typed-chat answers as well, so the car can talk before the
        # microphone path is finished. The voice session already speaks via the
        # same serialized speak_text().
        start_tts(answer)


def on_clear_chat(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    try:
        service.clear()
    except Exception as exc:  # noqa: BLE001
        print(f"[CHAT] clear failed: {type(exc).__name__}: {exc}", flush=True)
        ui.send_message(
            "chat_cleared",
            {"ok": False, "error": "Could not clear the conversation."},
            client,
        )
        return
    ui.send_message("chat_cleared", {"ok": True}, client)


def on_get_chat_state(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    send_chat_state(client)


def on_voice_start(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    error = ""
    with session_lock:
        if mic_test.busy:
            error = "Finish the microphone test before starting voice mode."
        elif chat_inflight or service.busy:
            error = "Wait for the current chat reply before starting voice mode."
        elif tts_is_busy():
            error = "Audio is still playing. Wait for it to finish before starting voice mode."
        else:
            ok, message = voice.start()
            if not ok:
                error = message or "Could not start voice mode."
    if error:
        ui.send_message(
            "voice_reply",
            {"ok": False, "text": error},
            client,
        )
        print(f"[VOICE] start refused: {error}", flush=True)


def on_voice_stop(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    voice.stop()


def on_mic_test_start(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    error = ""
    with session_lock:
        if voice.busy:
            error = "Finish the voice session before testing the microphone."
        elif chat_inflight or service.busy:
            error = "Wait for the current chat reply before testing the microphone."
        elif tts_is_busy():
            error = "Audio is still playing. Wait for it to finish before testing the microphone."
        else:
            ok, message = mic_test.start()
            if not ok:
                error = message or "Could not start the microphone test."
    if error:
        ui.send_message(
            "mic_test_result",
            {"ok": False, "error": error},
            client,
        )
        print(f"[MIC TEST] start refused: {error}", flush=True)


def on_get_mic_test_state(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    ui.send_message("mic_test_state", mic_test.snapshot(), client)


def on_speak_test(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    error = ""
    with session_lock:
        if voice.busy or mic_test.busy:
            error = "Stop voice mode / the microphone test before testing the speaker."
        elif chat_inflight or service.busy:
            error = "Wait for the current chat reply to finish."
        elif tts_is_busy():
            error = "Audio is already playing. Wait for it to finish."

    if error:
        ui.send_message(
            "speak_test_result",
            {"ok": False, "error": error},
            client,
        )
        return

    def done(ok: bool, error: str) -> None:
        ui.send_message(
            "speak_test_result",
            {
                "ok": ok,
                "error": "" if ok else "Text-to-speech playback failed. Check the App Lab logs.",
            },
            client,
        )

    start_tts(TTS_TEST_TEXT, on_done=done)


def on_robot_stop(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    if not data.get("rc"):
        return
    with session_lock:
        was_active = voice.active
        voice.stop()
        mic_test.stop()
        body.stop_motion()
        body.set_state(IDLE)
    if not was_active:
        # The session was already idle; still tell every page that the robot stopped.
        ui.send_message(
            "voice_state",
            {"active": False, "state": IDLE, "message": "Robot stopped."},
        )


def on_get_voice_state(client=None, data=None) -> None:
    data = data if isinstance(data, dict) else {}
    send_voice_state(client)


ui.on_message("chat", on_chat)
ui.on_message("chat_clear", on_clear_chat)
ui.on_message("get_chat_state", on_get_chat_state)
ui.on_message("voice_start", on_voice_start)
ui.on_message("voice_stop", on_voice_stop)
ui.on_message("mic_test_start", on_mic_test_start)
ui.on_message("speak_test", on_speak_test)
ui.on_message("robot_stop", on_robot_stop)
ui.on_message("get_voice_state", on_get_voice_state)
ui.on_message("get_mic_test_state", on_get_mic_test_state)


def loop() -> None:
    body.tick()
    time.sleep(0.02)


def _shutdown() -> None:
    try:
        voice.stop()
    except Exception:  # noqa: BLE001
        pass
    try:
        mic_test.stop()
    except Exception:  # noqa: BLE001
        pass
    try:
        body.shutdown()
    except Exception:  # noqa: BLE001
        pass
    try:
        with speaker_lock:
            speaker.close()
    except Exception:  # noqa: BLE001
        pass


def run() -> None:
    """Start the Brick's WebUI and the Qcar heartbeat loop."""
    try:
        App.run(user_loop=loop)
    finally:
        _shutdown()
