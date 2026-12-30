# Qcar Cloud LLM Demo Brick

## Overview

`sunfounder:llm_demo` packages the reusable core of the Qcar Cloud LLM Demo for Arduino
App Lab:

- CloudLLM chat service and provider/key selection
- microphone capture, OpenAI speech-to-text and Edge TTS
- local voice-intent parsing and deterministic robot actions
- the listening/thinking/speaking conversation session
- microphone diagnostic
- the vendored `robot_hat` and `unoq_car` robot libraries

This is a **core Brick**, not a standalone App. The host App must provide the Web UI,
`python/main.py` wiring, the `sketch/` firmware and the API-key configuration. A
complete reference host is in the repository at
`examples/cloud_llm_demo/`.

## Features

- Works with a host App's CloudLLM Brick (`arduino:cloud_llm`) and WebUI
  (`arduino:web_ui`).
- Includes the Qcar robot libraries, so no PyPI installation is required.
- Keeps API keys out of the Brick; the host App supplies them at runtime.
- Runs on the Linux side of an Arduino UNO Q; voice input needs a microphone and
  TTS playback needs a speaker.

## Prerequisites

- Arduino UNO Q with a Qcar-compatible robot and its Qcar firmware/sketch.
- App Lab with the following Bricks in the host App:
  - `arduino:web_ui`
  - `arduino:cloud_llm`
  - `sunfounder:llm_demo`
- A microphone and speaker for voice features.
- Network access to the configured CloudLLM provider, OpenAI speech-to-text and
  Microsoft Edge TTS.
- A user-owned API key. **No API key is bundled or stored in this Brick.**

The host App's `sketch/` is required for motor, servo, LED and sensor control. A local
App that uses a copy of this Brick can follow the full reference in
`examples/cloud_llm_demo/`.

## Install and use

1. Install `sunfounder:llm_demo` from the Arduino Community Bricks catalog in App Lab.
2. Add it to the host App's `app.yaml`:

```yaml
bricks:
  - arduino:web_ui: {}
  - arduino:cloud_llm:
      variables:
        API_KEY: YOUR_KEY_HERE
  - sunfounder:llm_demo: {}
```

3. Import the Brick in the host App:

```python
from sunfounder.llm_demo import ChatService, VoiceSession, MicTestSession
from sunfounder.llm_demo import QCar, UnoQCar
```

4. Copy or adapt the host wiring and Web UI from
   `examples/cloud_llm_demo/python/main.py` and `examples/cloud_llm_demo/assets/`.
   The repository example uses a local copy of the same Brick and therefore imports
   it as `llm_demo`; when installed from the Registry, use `sunfounder.llm_demo`.

## Configuration

The Brick has no variables. Provider/API-key settings are supplied by the host App's
`arduino:cloud_llm` Brick or by host environment variables. Use an App Lab **secret**
variable for the key where available, and never commit a real key to the repository.

Voice features send microphone audio to OpenAI for transcription and send reply text
to the configured LLM/TTS providers. Review the host App's network and privacy
requirements before deployment.

## API

See [`docs/API.md`](../../../docs/API.md) in the repository for the exported classes
and methods. The main entry points are `ChatService`, `VoiceSession`,
`MicTestSession`, `QCar` and `UnoQCar`.

## Errors

- `ChatUnavailable`: no usable API key/LLM provider configuration.
- `ChatBusy`: a chat request is already running.
- `NoSpeech` / `NoAudio` / `VoiceCancelled`: microphone or transcription outcomes.
- Robot calls fail or report MCU offline when the host App's Qcar sketch is not
  running or the board is disconnected.

## License

MIT. The vendored `robot_hat` and `unoq_car` libraries are part of this repository
under the same license.
