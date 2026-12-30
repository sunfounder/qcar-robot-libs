# Qcar Cloud LLM Demo (Brick example)

This is the original **Qcar Cloud LLM Demo** migrated to a local App Lab Brick. It is a
complete App Lab application: voice + text chat, CloudLLM answers, on-board
microphone/STT, Edge TTS, LEDs and voice-commanded Qcar motion.

The reusable core is packaged as `bricks/llm_demo/`. The host App keeps the Web UI,
`python/main.py` and the Qcar `sketch/`.

```text
examples/cloud_llm_demo/
├── app.yaml                     # web_ui + cloud_llm + llm_demo; API_KEY sentinel
├── assets/                      # chat and voice web UI
├── sketch/                      # Qcar MCU firmware
├── bricks/
│   └── llm_demo/                # reusable voice/chat/robot Brick
│       ├── brick_config.yaml
│       ├── __init__.py
│       ├── requirements.txt
│       ├── robot_hat/           # vendored hardware library
│       ├── unoq_car/            # vendored high-level robot library
│       ├── chat_core.py
│       ├── voice_io.py
│       ├── voice_intents.py
│       ├── voice_actions.py
│       ├── voice_session.py
│       ├── audio_setup.py
│       ├── mic_test.py
│       └── README.md
├── python/
│   └── main.py                  # CloudLLM setup, Web UI and voice wiring
├── tests/                       # 81 app tests (no board, no cloud, fake hardware)
├── VOICE_ACTIONS_CN.md          # voice-command reference (Chinese)
└── README.md
```

## Run in Arduino App Lab

1. Copy/import this folder as an App Lab App. The included `sketch/` must be flashed with the App.
2. Put your API key in the App Lab **CloudLLM** Brick Configuration, or edit
   `API_KEY` at the top of `python/main.py`. The key is intentionally blank in the
   repository and must never be committed.
3. The `llm_demo` Brick's `requirements.txt` installs `edge-tts` and `miniaudio`.
4. Start the App and open `http://<board-ip>:7000/`.

The board needs internet access for CloudLLM, OpenAI speech-to-text and Edge TTS.
The app does not contain camera/vision features.

## Brick boundary

The Brick `llm_demo` owns the reusable logic:

- provider/key selection and `ChatService`
- microphone capture, transcription and Edge TTS
- local voice-intent parsing and deterministic robot actions
- the listening/thinking/speaking conversation session
- microphone diagnostic
- vendored `robot_hat` and `unoq_car`

The host App owns:

- `app.yaml`, Web UI assets and `python/main.py` WebSocket handlers
- the Qcar `sketch/`
- API-key configuration and App-level settings

The host `python/main.py` imports the Brick modules from `llm_demo.*`; the App's
`app.yaml` must include `llm_demo: {}`.

A Registry-ready copy of the same Brick lives at
[`../../src/sunfounder/llm_demo/`](../../src/sunfounder/llm_demo/README.md). When it is installed
from the Arduino Brick Registry, use id `sunfounder:llm_demo` and imports
`from sunfounder.llm_demo ...` instead of the local copy.

## Tests

From the repository root:

```bash
python -m unittest discover -s examples/cloud_llm_demo/tests
```

The tests stub the App Lab runtime, CloudLLM, microphone and hardware, and verify
the intent parser, voice actions, voice session, chat gate and body state machine.
