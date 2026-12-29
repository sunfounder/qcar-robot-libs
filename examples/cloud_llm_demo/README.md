# Qcar Cloud LLM Demo (library example)

This is the original **Qcar Cloud LLM Demo** migrated to use the libraries in this
repository. It is a complete Arduino App Lab application: voice + text chat, CloudLLM
answers, on-board microphone/STT, Edge TTS, LEDs and voice-commanded Qcar motion.

The example includes local copies of the two libraries it needs:

```text
examples/cloud_llm_demo/
├── app.yaml                     # web_ui + cloud_llm; API_KEY sentinel
├── assets/                      # chat and voice web UI
├── sketch/                      # Qcar MCU firmware (motors, servos, sensors, 16 LEDs)
├── python/
│   ├── main.py                  # CloudLLM setup, Web UI and voice wiring
│   ├── chat_core.py             # provider/key selection and chat service
│   ├── voice_io.py              # microphone capture, OpenAI transcription, Edge TTS
│   ├── voice_intents.py         # local intent/slots parser
│   ├── voice_actions.py         # deterministic voice-action executor
│   ├── voice_session.py         # listening/thinking/speaking conversation loop
│   ├── mic_test.py              # microphone-only diagnostic
│   ├── audio_setup.py           # app-owned ALSA capture route
│   ├── requirements.txt         # edge-tts, miniaudio
│   ├── robot_hat/               # local copy of libs/robot_hat/robot_hat
│   └── unoq_car/                # local copy of libs/unoq_car/unoq_car
├── tests/                       # 81 app tests (no board, no cloud, fake hardware)
├── VOICE_ACTIONS_CN.md          # voice-command reference (Chinese)
└── README.md
```

## Run in Arduino App Lab

1. Copy/import this folder as an App Lab App (the original app name is
   `Qcar Cloud LLM Demo`). The included `sketch/` must be flashed with the App.
2. Put your API key in the App Lab **CloudLLM** Brick Configuration, or edit
   `API_KEY` at the top of `python/main.py`. The key is intentionally blank in the
   repository and must never be committed.
3. Keep the `edge-tts` and `miniaudio` requirements installed by App Lab.
4. Start the App and open `http://<board-ip>:7000/`.

The board needs internet access for CloudLLM, OpenAI speech-to-text and Edge TTS.
The app does not contain camera/vision features.

## Library migration

- `main.py` imports `QCar` from `robot_hat` and the body controller from `unoq_car`.
- `voice_actions.py` and `voice_session.py` import their constants from `unoq_car`.
- The old `python/qcar` and `python/robot_body.py` files were removed.
- The two library copies under `python/` are vendored so the example is directly
  importable into App Lab without publishing packages to PyPI. If you change the
  canonical libraries under `libs/`, copy those package folders into `python/` again.

## Tests

From the repository root:

```bash
python -m unittest discover -s examples/cloud_llm_demo/tests
```

The tests stub the App Lab runtime, CloudLLM, microphone and hardware, and verify
the intent parser, voice actions, voice session, chat gate and body state machine.
