# Qcar Cloud LLM Demo Brick API

The Brick exports its Python API from `sunfounder.llm_demo` when installed from the
Arduino Brick Registry. The local copy in the example imports the same code as
`llm_demo`.

```python
from sunfounder.llm_demo import ChatService, VoiceSession, MicTestSession
from sunfounder.llm_demo import QCar, UnoQCar, Speaker
```

## Chat

### `ChatService(llm=None)`

Thin wrapper around the host App's CloudLLM object.

- `ready() -> bool` — whether a usable LLM object is available.
- `busy() -> bool` — whether a request is running.
- `ask(text) -> str` — ask the LLM; raises `ChatUnavailable` when not configured
  or `ChatBusy` when a previous request is still running.
- `clear()` — clear the conversation history.

Helpers in `chat_core`:

- `choose_api_key(entry_key, env_key)`
- `choose_provider(api_key, provider_setting, base_url)`
- `choose_voice_key(voice_key, chat_key, provider)`
- `model_id_for_provider(provider, model)`
- `clean_text(text)`

## Voice

### `VoiceSession(body, chat, capture, transcribe, speak, send_state,
send_transcript, send_reply, api_key, silent_turns=2, log=print)`

Runs the listening/thinking/speaking conversation loop against a robot body.
The host App supplies the capture, transcription, speech, and UI callbacks.

- `start() -> (ok, message)`
- `stop() -> bool`
- `wait(timeout=None) -> bool`
- `active() -> bool`, `busy() -> bool`
- `snapshot() -> dict`

### `MicTestSession(capture, transcribe, api_key, send_result, send_state,
log=print)`

Microphone-only diagnostic; same `start/stop/wait/active/busy/snapshot` shape.

### `Speaker`

Wraps Edge TTS and audio playback.

- `say(text, voice)` — synthesize and play one reply.

### `capture(...)` / `transcribe(...)`

Microphone capture and OpenAI speech-to-text helpers. Audio is sent to OpenAI;
the host App must provide a valid API key and disclose that network use.

Exceptions: `VoiceError`, `NoAudio`, `NoSpeech`, `VoiceCancelled`.

## Voice actions

- `VoiceActions(body, log=print)` — executes parsed intents against the robot body.
- `requires_confirmation(intent, slots, default_speed=None) -> bool`.
- `confirmation_prompt(intent, slots) -> str`.
- `parse_voice_command(text)` / `normalize_voice_text(text)` — local intent parser.

## Robot hardware

- `QCar` — low-level hardware API over Arduino App Lab `Bridge`; connect, motors,
  servos, LEDs, telemetry, E-STOP.
- `UnoQCar` — high-level bounded motion, safety, LED/gimbal helpers and expressive
  robot states. Methods include `start`, `forward`, `backward`, `turn_left`,
  `turn_right`, `stop_all`, `status`, `tick` and `shutdown`.

## Lifecycle and host App

This Brick is intentionally unmanaged: it exposes classes and functions, while the
host App owns `WebUI`, CloudLLM, API keys, WebSocket handlers and `App.run()`.
Initialize Brick objects before `App.run()` and pass the host App's callbacks to
`VoiceSession` / `MicTestSession`.

The complete reference host is `examples/cloud_llm_demo/python/main.py`. The
example uses the local Brick path `llm_demo`; when installed from the Registry,
change imports to `sunfounder.llm_demo` and register `sunfounder:llm_demo` in `app.yaml`.
