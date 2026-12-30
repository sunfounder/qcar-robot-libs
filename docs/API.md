# SunFounder LLM Brick API

The Brick is imported as:

```python
from sunfounder.sunfounder_llm import ChatService, VoiceSession, MicTestSession
from sunfounder.sunfounder_llm import QCar, UnoQCar
```

It also ships a ready-to-run host runtime and front end:

```python
from sunfounder.sunfounder_llm.app import run

run()
```

`run()` creates the Brick's own `WebUI` (port 7000, assets from the Brick's
`static/`) and the Qcar heartbeat loop. The host App's `main.py` can be just
those two lines. The host supplies the CloudLLM API key; the Qcar firmware in
`firmware/qcar_llm/` is flashed separately and is not part of the Brick release.

## Bundled front end

```text
static/
├── index.html
├── app.js
├── style.css
└── libs/
```

The Brick exposes port `7000` and declares `requires_display: webview`. The
host App's `assets/` directory is not used by this demo. The WebUI uses
Socket.IO; endpoints and message names are the same as the original demo.

## Chat

### `ChatService(llm=None)`

- `ready() -> bool` — whether a usable LLM object is available.
- `busy() -> bool` — whether a request is running.
- `ask(text) -> str` — ask the LLM; raises `ChatUnavailable` or `ChatBusy`.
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

Runs the listening/thinking/speaking loop. The bundled `app.run()` wires this
class to the Brick-owned WebUI.

- `start() -> (ok, message)`
- `stop() -> bool`
- `wait(timeout=None) -> bool`
- `active() -> bool`, `busy() -> bool`
- `snapshot() -> dict`

### `MicTestSession(capture, transcribe, api_key, send_result, send_state,
log=print)`

Microphone-only diagnostic with the same start/stop/wait/activity methods.

### `Speaker`

- `say(text, voice)` — synthesize and play one reply.

### `capture(...)` / `transcribe(...)`

Microphone capture and OpenAI speech-to-text helpers.

Exceptions: `VoiceError`, `NoAudio`, `NoSpeech`, `VoiceCancelled`.

## Voice actions

- `VoiceActions(body, log=print)` — execute parsed intents.
- `requires_confirmation(intent, slots, default_speed=None) -> bool`.
- `confirmation_prompt(intent, slots) -> str`.
- `parse_voice_command(text)` / `normalize_voice_text(text)`.

## Robot hardware

- `QCar` — low-level hardware API over Arduino App Lab `Bridge`.
- `UnoQCar` — high-level bounded motion, safety, LED/gimbal helpers and
  expressive states. Methods include `start`, `forward`, `backward`,
  `turn_left`, `turn_right`, `stop_all`, `status`, `tick` and `shutdown`.

## Host requirements

- Qcar firmware flashed separately (App Lab cannot flash a sketch from a Brick).
- `arduino:cloud_llm` for the API key.
- A user-owned API key; no key is embedded in the Brick.
- `VOICE_API_KEY` is an optional Brick variable for OpenAI STT when the chat
  provider is not OpenAI.

The reference host is `examples/sunfounder_llm/`.
