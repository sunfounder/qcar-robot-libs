# SunFounder LLM Brick

## Overview

`sunfounder:sunfounder_llm` packages the complete Qcar Cloud LLM demo as one
Python-only App Lab Brick. It includes both the Python runtime and the front-end
assets, and starts its own Web UI on port `7000` inside the host App container.

Included:

- CloudLLM chat service and provider/key selection
- microphone capture, OpenAI speech-to-text and Edge TTS
- local voice-intent parsing and deterministic robot actions
- the listening/thinking/speaking conversation session
- microphone diagnostic
- the compiled front end under `static/`
- vendored `qcar_hardware` and `qcar_body` libraries
- a small `app.run()` entry point that starts the WebUI and heartbeat loop

The host App supplies the CloudLLM API key. The Qcar firmware is flashed separately
from [`firmware/qcar_llm/`](https://github.com/sunfounder/qcar-robot-libs/tree/main/firmware/qcar_llm)
in the repository; a Brick cannot contain or flash an App Lab sketch, and the brick
release does not include it.

## Features

- Web UI served by the Brick itself on `http://<board-ip>:7000/`
- `requires_display: webview` makes App Lab open the interface automatically
- declares `required_devices: [microphone, speaker]` for startup validation
- host `main.py` can be only two lines
- no local Brick copy is required in the host App
- no API key is embedded in the Brick

## Prerequisites

- Arduino UNO Q with a Qcar-compatible robot and its Qcar firmware flashed separately.
- App Lab with:
  - `arduino:cloud_llm`
  - `sunfounder:sunfounder_llm`
- A microphone and speaker for voice features.
- The App Lab base image supplies `numpy` and PyAudio; they are not installed
  by this Brick's `requirements.txt`.
- Network access for CloudLLM, OpenAI speech-to-text and Edge TTS.
- A user-owned API key configured in `arduino:cloud_llm`.

## Code example and usage

### Host App

`app.yaml`:

```yaml
bricks:
  - arduino:cloud_llm:
      variables:
        API_KEY: EDIT_API_KEY_IN_CLOUD_LLM_BRICK
  - sunfounder:sunfounder_llm:
      version: "1.2.0"
      variables:
        API_PROVIDER: "auto"
        API_MODEL: "default"
        API_BASE_URL: "default"
        VOICE_API_KEY: "optional"
```

`python/main.py`:

```python
from sunfounder.sunfounder_llm.app import run

run()
```

The host App itself needs only:

```text
my-app/
├── app.yaml
└── python/main.py
```

Flash the Qcar firmware from `firmware/qcar_llm/` separately before expecting robot
motion or MCU telemetry. The reference host App is `examples/sunfounder_llm/`.

## Web UI and assets

The files served at port `7000` are inside this Brick:

```text
static/
├── index.html
├── app.js
├── style.css
└── libs/
```

The host App does **not** need an `assets/` folder. The Brick constructs the
App Lab `WebUI` with its own `static/` directory and exposes port `7000`.
If you prefer your own front end, import the core classes and build a custom
host instead of using `app.run()`.

## Configuration

- The chat API key comes from `arduino:cloud_llm` (`API_KEY`).
- `API_PROVIDER` defaults to `auto`; `API_MODEL` and `API_BASE_URL` use the
  neutral default `default` (leave it unchanged to use provider defaults).
- `VOICE_API_KEY` defaults to the neutral value `optional`; set it to an
  OpenAI key for speech-to-text when the chat provider is not OpenAI.
- Empty `default_value` fields are treated as required by App Lab; that is why
  the neutral defaults above exist.
- `API_KEY` is never sent to the browser.
- Microphone audio is sent to OpenAI for transcription; chat text is sent to
  the configured CloudLLM provider; replies are sent to Edge TTS.

## Methods

`from sunfounder.sunfounder_llm.app import run` starts the bundled UI.

For custom host code use the core API:

```python
from sunfounder.sunfounder_llm import ChatService, VoiceSession, MicTestSession
from sunfounder.sunfounder_llm import QCar, UnoQCar
```

See [`docs/API.md`](../../../docs/API.md) in the repository for details.

## Errors

- `ChatUnavailable`: no usable API key/LLM provider configuration.
- `ChatBusy`: a chat request is already running.
- `NoSpeech` / `NoAudio` / `VoiceCancelled`: microphone/transcription outcomes.
- Robot calls fail or report MCU offline when the Qcar firmware is not flashed/running
  or the board is disconnected.

## License

MIT. The vendored `qcar_hardware` and `qcar_body` libraries are part of this
repository under the same license.
