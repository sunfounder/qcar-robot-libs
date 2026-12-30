"""Voice conversation orchestration for the Qcar Cloud LLM demo.

A small session manager that drives the body state (LED + liveliness), captures
one utterance at a time from the board microphone, transcribes it, handles a
few deterministic movement commands, and otherwise asks the CloudLLM service
and speaks the answer. No App Lab imports, so it can be unit tested with fakes.
"""

from __future__ import annotations

import threading
import time

from .chat_core import ChatBusy
from .qcar_body import ERROR, IDLE, LISTENING, SPEAKING, THINKING, TURN_DURATION_S
from .voice_actions import (
    ActionResult,
    VoiceActions,
    confirmation_prompt,
    requires_confirmation,
)
from .voice_intents import normalize_voice_text, parse_voice_command
from .voice_io import NoSpeech, VoiceCancelled

_CONFIRM_WORDS = {"confirm", "yes", "yes confirm", "do it", "go ahead", "proceed", "confirmed"}
_CANCEL_WORDS = {"cancel", "no", "abort", "never mind", "nevermind", "stop"}

# ----------------------------------------------------------------- voice session
class VoiceSession:
    """One microphone conversation at a time; body animations run in its tick."""

    def __init__(
        self,
        *,
        body,
        chat,
        capture,
        transcribe,
        speak,
        send_state,
        send_transcript,
        send_reply,
        api_key: str = "",
        silent_turns: int = 2,
        turn_wait_s: float = TURN_DURATION_S + 1.5,
        log=print,
    ) -> None:
        self._body = body
        self._chat = chat
        self._capture = capture
        self._transcribe = transcribe
        self._speak = speak
        self._send_state = send_state
        self._send_transcript = send_transcript
        self._send_reply = send_reply
        self._api_key = str(api_key or "").strip()
        self._silent_turns = max(1, int(silent_turns))
        self._turn_wait_s = max(0.5, float(turn_wait_s))
        self._log = log
        self._actions = VoiceActions(body, log=log)
        self._pending_confirm: dict | None = None
        self._speak_enabled = True

        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._active = False
        self._state = IDLE
        self._message = ""

    # ------------------------------------------------------------- public API
    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    @property
    def busy(self) -> bool:
        with self._lock:
            thread = self._thread
            return self._active or (thread is not None and thread.is_alive())

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "active": self._active,
                "state": self._state,
                "message": self._message,
                "ready": bool(self._api_key),
            }

    def start(self) -> tuple[bool, str]:
        with self._lock:
            if self._active:
                return False, "Voice mode is already active."
            if self._thread is not None and self._thread.is_alive():
                return False, "Voice mode is still stopping. Try again in a moment."
            if not self._api_key:
                return (
                    False,
                    "Voice input needs an OpenAI API key for speech-to-text. Put it in "
                    "API_KEY in the CloudLLM Brick configuration (with OpenAI) "
                "or VOICE_API_KEY in this Brick.",
                )
            if getattr(self._chat, "busy", False):
                return False, "The previous answer is still being generated. Please wait."
            self._stop.clear()
            self._pending_confirm = None
            self._speak_enabled = True
            self._active = True
            self._state = LISTENING
            self._message = "Listening…"
            self._body.set_state(LISTENING)
            self._send_state(
                {"active": True, "state": LISTENING, "message": "Listening…"}
            )
            self._thread = threading.Thread(
                target=self._run, name="qcar-voice", daemon=True
            )
            self._thread.start()
        return True, ""

    def stop(self) -> bool:
        with self._lock:
            was_active = self._active
            self._stop.set()
            self._active = False
            self._state = IDLE
            self._message = "Voice mode stopped."
            self._pending_confirm = None
            self._body.stop_motion()
            self._body.set_state(IDLE)
            if was_active:
                self._send_state(
                    {"active": False, "state": IDLE, "message": "Voice mode stopped."}
                )
        return was_active

    def wait(self, timeout: float | None = None) -> bool:
        with self._lock:
            thread = self._thread
        if thread is None:
            return True
        thread.join(timeout)
        return not thread.is_alive()

    # -------------------------------------------------------------- internals
    def _enter(self, state: str, message: str) -> bool:
        """Thread-side stage change; ignored once a stop has been requested."""
        with self._lock:
            if self._stop.is_set():
                return False
            self._state = state
            self._message = message
            self._body.set_state(state)
            self._send_state({"active": True, "state": state, "message": message})
        return True

    def _finish_idle(self, message: str) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            self._active = False
            self._state = IDLE
            self._message = message
            self._pending_confirm = None
            self._body.stop_motion()
            self._body.set_state(IDLE)
            self._send_state({"active": False, "state": IDLE, "message": message})

    def _finish_error(self, message: str) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            self._active = False
            self._state = ERROR
            self._message = message
            self._pending_confirm = None
            self._body.stop_motion()
            self._body.set_state(ERROR)
            self._send_reply(False, message)
            self._send_state({"active": False, "state": ERROR, "message": message})

    def _safe_speak(self, text: str, *, force: bool = False) -> None:
        if not (force or self._speak_enabled):
            return
        try:
            self._speak(text)
        except Exception as exc:  # noqa: BLE001 - TTS is best effort after the text reply
            self._log(f"[VOICE] TTS failed: {type(exc).__name__}: {exc}")

    def _reply_and_speak(self, text: str, *, ok: bool = True) -> None:
        self._send_reply(ok, text)
        if self._enter(SPEAKING, "Speaking…"):
            self._safe_speak(text)

    def _execute_action(self, action: dict) -> str | None:
        result: ActionResult = self._actions.execute(action["intent"], action.get("slots", {}))
        if result.mute is not None:
            self._speak_enabled = not result.mute
        self._send_reply(result.ok, result.text)
        if result.speak or result.force_speak:
            if self._enter(SPEAKING, "Speaking…"):
                self._safe_speak(result.text, force=result.force_speak)
                if result.wait_event is not None:
                    result.wait_event.wait(
                        result.wait_timeout
                        if result.wait_timeout is not None
                        else self._turn_wait_s
                    )
        elif result.wait_event is not None:
            result.wait_event.wait(
                result.wait_timeout
                if result.wait_timeout is not None
                else self._turn_wait_s
            )
        if result.end:
            return "end"
        return None

    def _handle_text(self, text: str) -> str | None:
        phrase = normalize_voice_text(text)
        if self._pending_confirm is not None:
            action = self._pending_confirm
            if phrase in _CONFIRM_WORDS:
                self._pending_confirm = None
                self._log(f"[VOICE] confirmed -> {action.get('intent')}")
                return self._execute_action(action)
            if phrase in _CANCEL_WORDS:
                self._pending_confirm = None
                self._reply_and_speak("Cancelled.")
                return None
            self._pending_confirm = None

        action = parse_voice_command(text)
        self._log(
            f"[VOICE] heard {text[:160]!r} -> "
            f"{action.get('intent') if action else 'chat'}"
        )
        if action is None:
            return self._handle_chat(text)
        if requires_confirmation(
            action["intent"],
            action["slots"],
            default_speed=getattr(self._body, "speed_percent", 50.0),
        ):
            self._pending_confirm = action
            self._reply_and_speak(confirmation_prompt(action["intent"], action["slots"]))
            return None
        return self._execute_action(action)

    def _handle_chat(self, text: str) -> str | None:
        if not self._chat.ready:
            message = (
                "My language model is not configured. Set API_KEY in App Lab's "
                "CloudLLM Brick Configuration and restart the app."
            )
            self._reply_and_speak(message, ok=False)
            return None
        try:
            answer = self._chat.ask(text)
        except ChatBusy:
            self._reply_and_speak("I'm still thinking about the previous question. Please wait.", ok=False)
            return None
        except Exception as exc:  # noqa: BLE001
            self._log(f"[VOICE] chat failed: {type(exc).__name__}: {exc}")
            self._reply_and_speak(
                "I couldn't reach the cloud language model. Check the API key and network.",
                ok=False,
            )
            return None
        if self._stop.is_set():
            return None
        answer = str(answer or "").strip() or "I don't have an answer for that."
        self._reply_and_speak(answer, ok=True)
        return None

    def _run(self) -> None:
        silent_left = self._silent_turns
        try:
            while not self._stop.is_set():
                try:
                    audio = self._capture(self._stop)
                except VoiceCancelled:
                    return
                except NoSpeech:
                    silent_left -= 1
                    if silent_left <= 0:
                        self._finish_idle("Voice mode ended after silence.")
                        return
                    self._send_state(
                        {
                            "active": True,
                            "state": LISTENING,
                            "message": "No speech heard — move closer and try again.",
                        }
                    )
                    continue
                except Exception as exc:  # noqa: BLE001
                    self._log(f"[VOICE] capture failed: {type(exc).__name__}: {exc}")
                    self._finish_error(
                        "I couldn't open the microphone. Check the audio connection and logs."
                    )
                    return

                if self._stop.is_set():
                    return
                if not self._enter(THINKING, "Thinking…"):
                    return
                try:
                    text = self._transcribe(audio, self._api_key)
                except Exception as exc:  # noqa: BLE001
                    if self._stop.is_set():
                        return
                    self._log(f"[VOICE] transcription failed: {type(exc).__name__}: {exc}")
                    self._finish_error(
                        "I couldn't turn that into text. Check the OpenAI key and network."
                    )
                    return
                text = str(text or "").strip()
                if not text:
                    silent_left -= 1
                    if silent_left <= 0:
                        self._finish_idle("Voice mode ended after silence.")
                        return
                    if not self._enter(LISTENING, "I didn't catch that — please try again."):
                        return
                    continue
                if self._stop.is_set():
                    return
                self._log(f"[VOICE] transcript: {text[:160]!r}")
                self._send_transcript(text)
                silent_left = self._silent_turns
                outcome = self._handle_text(text)
                if self._stop.is_set():
                    return
                if outcome == "end":
                    self._finish_idle("Voice mode ended.")
                    return
                if not self._enter(LISTENING, "Listening…"):
                    return
        except Exception as exc:  # noqa: BLE001
            self._log(f"[VOICE] unexpected failure: {type(exc).__name__}: {exc}")
            if not self._stop.is_set():
                self._finish_error("Voice mode stopped because of an unexpected error.")
