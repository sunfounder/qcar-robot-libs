# llm_demo Brick

Reusable core of the **Qcar Cloud LLM Demo**:

- CloudLLM chat service and provider/key selection (`chat_core`)
- microphone capture, OpenAI transcription and Edge TTS (`voice_io`)
- local intent parser and deterministic robot actions (`voice_intents`, `voice_actions`)
- listening/thinking/speaking conversation loop (`voice_session`)
- microphone diagnostic (`mic_test`)
- robot/hardware libraries used by the demo (`robot_hat`, `unoq_car`)

The Brick intentionally does **not** contain:

- `app.yaml`
- the Web UI (`assets/`)
- `python/main.py` and its WebSocket/WebUI wiring
- the Qcar MCU `sketch/`
- API keys

Those belong to the host App. The Brick's Python code runs in the host App
container and is imported from `python/main.py`.

A Registry-ready copy of this Brick, with id `sunfounder:llm_demo`, is maintained under
`src/sunfounder/llm_demo/` in this repository.

## Add to an App

Copy this directory into your App:

```text
my-app/
└── bricks/
    └── llm_demo/
```

Then add it to `app.yaml`:

```yaml
bricks:
  - arduino:web_ui: {}
  - arduino:cloud_llm:
      variables:
        API_KEY: EDIT_API_KEY_IN_MAIN_PY
  - llm_demo: {}
```

The App still needs its own `sketch/` and Web UI. The LLM demo App in
`examples/cloud_llm_demo/` is the reference host App.

## Requirements

`requirements.txt` contains the Python dependencies (`edge-tts`, `miniaudio`).
App Lab installs them for the hosting App when the Brick is used.

The host App must provide `arduino:web_ui` and `arduino:cloud_llm` (or use the
same CloudLLM API key handling in its own `main.py`). A Qcar `sketch/` is needed
for robot motion, LEDs and sensors.

## Import

```python
from llm_demo import ChatService, VoiceSession, MicTestSession
from llm_demo import QCar, UnoQCar
```

The host App's `main.py` creates the WebUI handlers and passes its callbacks into
`VoiceSession` / `MicTestSession`; see `examples/cloud_llm_demo/python/main.py`
for the complete reference.

## Tests

The host App keeps the existing tests under `examples/cloud_llm_demo/tests/`.
