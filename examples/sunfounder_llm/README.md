# SunFounder LLM (Brick example)

This is the minimal host App for the **`sunfounder:sunfounder_llm`** Brick.

The Brick owns the voice/chat/robot runtime **and the Web UI assets**. The host
App supplies the API key configuration. The Qcar MCU firmware is a separate
repository asset under `firmware/qcar_llm/` and is not part of this App or the
Brick release.

```text
examples/sunfounder_llm/
├── app.yaml                     # cloud_llm + sunfounder:sunfounder_llm
├── python/main.py               # imports the Brick and starts its run()
├── tests/                       # 81 host/core tests
├── VOICE_ACTIONS_CN.md          # voice-command reference (Chinese)
└── README.md
```

The Brick source is:

```text
src/sunfounder/sunfounder_llm/
```

## Host contract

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
        API_MODEL: "default"       # keep this value for provider default
        API_BASE_URL: "default"    # keep this value for no custom endpoint
        VOICE_API_KEY: "optional"  # or an OpenAI key for STT with a non-OpenAI chat provider
```

`python/main.py`:

```python
from sunfounder.sunfounder_llm.app import run

run()
```

The host App does not need `assets/` or a local Brick copy.

## Run

1. Install the `sunfounder:sunfounder_llm` Brick on the board (or use the
   Community Bricks catalog when published).
2. Flash the Qcar firmware from `firmware/qcar_llm/` separately (for example,
   copy its `sketch.ino` and `sketch.yaml` into an App Lab App's `sketch/`
   directory once). This example App deliberately has no sketch.
3. Copy/import this folder as an App Lab App.
4. Put your API key in the App Lab **CloudLLM** Brick Configuration.
5. Start the App. The Brick starts its own WebUI and opens at:

```text
http://<board-ip>:7000/
```

The Brick manifest declares port `7000` and `requires_display: webview`.

The board needs internet access for CloudLLM, OpenAI speech-to-text and Edge
TTS.

## Tests

From the repository root:

```bash
python -m unittest discover -s examples/sunfounder_llm/tests
```

The tests import the Brick from `src/sunfounder/sunfounder_llm`; there is no
local Brick copy in the example.
