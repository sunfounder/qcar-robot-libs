# Qcar Robot Libraries

Reusable Qcar-specific libraries for the new Qcar robot. The repository contains the
Python packages and App Lab Brick, the existing monolithic firmware, and the modular Arduino
libraries for Qcar sketches. The Python layers use Qcar's own package names and do not reuse
the package names of SunFounder's other robot projects.

The repository contains three importable packages under `libs/`, the Registry-ready
`sunfounder:sunfounder_llm` Brick under `src/`, and complete App Lab application projects under
`examples/`, including the SunFounder LLM host App at `examples/sunfounder_llm/`.
The project is MIT licensed.

## Packages and application

| Directory | Import name | Distribution name | Responsibility |
| --- | --- | --- | --- |
| `libs/qcar_hardware/` | `qcar_hardware` | `qcar-hardware` | Hardware API over Arduino App Lab `Bridge`: connection, telemetry, motor/PWM, servo, LED, sensors and E-STOP |
| `libs/qcar_vision/` | `qcar_vision` | `qcar-vision` | Colour CSI camera wrapper (`Vision`); detection/model features are future work |
| `libs/qcar_body/` | `qcar_body` | `qcar-body` | High-level robot body: bounded motion, safety, LED/gimbal helpers and expressive states |
| `examples/sunfounder_llm/` | App Lab app | — | Minimal Python/UI host App for the SunFounder LLM Brick; Qcar firmware is separate |
| `src/sunfounder/sunfounder_llm/` | `sunfounder.sunfounder_llm` | Brick | SunFounder LLM Brick with its own Web UI, voice/chat/robot runtime and static assets |

`qcar_body` depends on `qcar_hardware`. `qcar_vision` is independent and optional.

```text
qcar_hardware    low-level hardware API over App Lab Bridge
    ↑
qcar_body        high-level Qcar body controller

qcar_vision      camera / future vision

sunfounder_llm   full Brick + host     (voice, LLM, STT/TTS, Brick-owned web UI)
```

## Arduino libraries

The modular Qcar Arduino stack lives under [`arduino/`](arduino/README.md) and is
used by Arduino App Lab sketches:

| Directory | Library | Version | Responsibility |
| --- | --- | --- | --- |
| `arduino/robot_shield/` | `robot_shield` | 0.3.0 | Direct-IO motor, servo, grayscale, battery and ultrasonic drivers |
| `arduino/Qcar/` | `Qcar` | 0.10.0 | High-level motion, mode/stop state machine, line following, gimbal, battery and sonar |
| `arduino/Qcar_bridge/` | `Qcar_bridge` | 0.1.0 | App Lab Bridge commands, sketch-level `bridgeXxx` helpers and telemetry |

Dependencies are `Arduino_HardwareServo` (for `robot_shield`), `robot_shield`
(for `Qcar`) and `Qcar` + `Arduino_RouterBridge` (for `Qcar_bridge`).

`robot_shield` is the direct-IO driver for the Qcar's Robot Shield V1.0. It is
**not** the upstream I2C co-processor `RobotShield` 1.0.6 library; both provide
a `RobotShield.h` header, so do not install them side by side. See
[`arduino/README.md`](arduino/README.md) for the App Lab profile and usage.

## Repository layout

```text
qcar-robot-libs/
├── libs/
│   ├── qcar_hardware/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── qcar_hardware/
│   │   │   ├── __init__.py
│   │   │   ├── bridge.py
│   │   │   ├── config.py
│   │   │   ├── device.py
│   │   │   ├── motor.py
│   │   │   ├── led.py
│   │   │   ├── servo.py
│   │   │   ├── sensors.py
│   │   │   ├── safety.py
│   │   │   ├── robot.py
│   │   │   └── telemetry.py
│   │   └── tests/
│   ├── qcar_vision/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── qcar_vision/
│   │   │   ├── __init__.py
│   │   │   ├── camera_color.py
│   │   │   └── vision.py
│   │   └── tests/
│   ├── qcar_body/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── qcar_body/
│   │   │   ├── __init__.py
│   │   │   ├── car.py
│   │   │   ├── expressive.py
│   │   │   ├── motion.py
│   │   │   └── safety.py
│   │   └── tests/
├── arduino/
│   ├── robot_shield/            # Direct-IO Robot Shield drivers (Arduino library)
│   ├── Qcar/                    # High-level Qcar API (Arduino library)
│   ├── Qcar_bridge/             # App Lab Bridge adapter (Arduino library)
│   └── README.md
├── src/
│   └── sunfounder/
│       └── sunfounder_llm/      # Brick Registry source (id sunfounder:sunfounder_llm)
│           ├── brick_config.yaml
│           ├── __init__.py
│           ├── README.md
│           ├── requirements.txt
│           ├── app.py           # Brick-owned WebUI/heartbeat runtime
│           ├── static/          # HTML/CSS/JS front end inside the Brick
│           └── ...
├── examples/
│   └── sunfounder_llm/          # minimal host App (Python + UI)
│       ├── app.yaml
│       ├── python/main.py       # imports Brick run()
│       └── tests/
├── firmware/
│   └── qcar_llm/                # full Qcar MCU firmware, flashed separately
│       ├── sketch.ino
│       └── sketch.yaml
├── snippets/                    # plain Python usage snippets (not registry examples)
├── docs/
│   └── API.md
├── .github/
│   └── workflows/
│       └── release.yml
├── LICENSE
├── requirements-dev.txt
└── README.md
```

## Requirements

- Arduino UNO Q with the Qcar firmware flashed separately, providing the `Bridge` commands used by `qcar_hardware`.
- Arduino App Lab's Python runtime for `arduino.app_utils` / `arduino.app_peripherals`.
- For Arduino-side development, the modular libraries under `arduino/` and
  `Arduino_HardwareServo` (plus `Arduino_RouterBridge` for the Bridge adapter).
- A CSI camera for `qcar_vision.Vision`; OpenCV for JPEG encoding.
- Python 3.10+ for development and tests.

The Qcar firmware is not included in the Python packages or in the Brick release. It lives in
`firmware/qcar_llm/` and must be flashed separately, for example by copying `sketch.ino` and
`sketch.yaml` into an App Lab App's `sketch/` directory once. `qcar_hardware` is the Linux-side
client; the firmware runs on the Qcar MCU.

## Install for development

From the repository root:

```bash
python -m pip install -e ./libs/qcar_hardware
python -m pip install -e ./libs/qcar_vision
python -m pip install -e ./libs/qcar_body
```

or:

```bash
python -m pip install -r requirements-dev.txt
```

For App Lab delivery, the packages can be vendored inside an app or a Custom Brick, or
listed in a Brick's `requirements.txt` after they are published under the distribution names
above.

## Quick start

After flashing the Qcar firmware, inside an App Lab app:

```python
import time

from arduino.app_utils import App
from qcar_body import UnoQCar

car = UnoQCar()


def loop():
    # App loop at roughly 20 Hz; tick() sends the MCU heartbeat and runs motions.
    car.tick()
    time.sleep(0.02)


if car.start():
    car.forward(power=40, duration=1.0)
    try:
        App.run(user_loop=loop)
    finally:
        car.shutdown()
else:
    print("Qcar MCU is not available; check the sketch and Bridge.")
```

Camera capture:

```python
from qcar_vision import Vision

vision = Vision()          # default 640x480, 10 fps; uses the UNO Q CSI camera
vision.start()
frame = vision.capture()   # BGR numpy array
jpeg = vision.latest_jpeg()
vision.stop()
```

## SunFounder LLM Brick

`src/sunfounder/sunfounder_llm/` is the complete Brick, version 1.2.0. It contains the
voice/chat/robot runtime **and** the Web UI assets in `static/`. The Brick starts its own
App Lab `WebUI` on port 7000 and declares `requires_display: webview`.

The host App at `examples/sunfounder_llm/` is intentionally minimal:

```python
from sunfounder.sunfounder_llm.app import run

run()
```

The host App supplies the CloudLLM API key. Qcar firmware is flashed separately and is not part
of the Brick release. The host no longer contains `sketch/`, `assets/`, WebUI handlers or a local
Brick copy. See
[`examples/sunfounder_llm/README.md`](examples/sunfounder_llm/README.md) and
[`src/sunfounder/sunfounder_llm/README.md`](src/sunfounder/sunfounder_llm/README.md).

The Registry metadata is in
[`src/sunfounder/sunfounder_llm/brick_config.yaml`](src/sunfounder/sunfounder_llm/brick_config.yaml).
`docs/API.md` documents the API and `.github/workflows/release.yml` is the official
Brick Registry release workflow.

## Tests

The library tests use fake cars/cameras and do not need a board or OpenCV. The example
tests use fake App Lab modules and hardware:

```bash
python -m unittest discover -s libs/qcar_hardware/tests
python -m unittest discover -s libs/qcar_vision/tests
python -m unittest discover -s libs/qcar_body/tests
python -m unittest discover -s examples/sunfounder_llm/tests
```

## Layer notes

- `qcar_hardware` hardware components:
  - `device.py`: Bridge transport, telemetry, connection/heartbeat state.
  - `motor.py`: wheel PWM and differential-drive commands, target state and heartbeat.
  - `servo.py`: pan/tilt servo angle state, limits and center.
  - `led.py`: LED strip colour, blink, off and self-test.
  - `sensors.py`: ultrasonic, grayscale and battery views over telemetry.
  - `safety.py`: E-STOP and MCU auto-guard commands.
  - `robot.py`: `QCar` facade that composes the components and preserves the old API.
- `qcar_body` modules:
  - `car.py`: `UnoQCar` high-level controller.
  - `motion.py`: open-loop motion limits and conversions.
  - `safety.py`: local motion-safety defaults and gating.
  - `expressive.py`: LED, head and wheel expression presets.
  - `RobotBody` remains an alias of `UnoQCar`.
- `qcar_vision` is a new minimal camera wrapper. The LLM demo has no camera/vision code;
  detection, face/QR recognition and model integration are future additions.
- `src/sunfounder/sunfounder_llm/` is the Brick: it contains the voice modules, intent/action
  layer, conversation session, microphone diagnostic, `qcar_hardware`, `qcar_body`, the WebUI
  runtime in `app.py` and the static front end in `static/`.
- The host App keeps only `app.yaml` and `python/main.py` (which calls `app.run()`); the Qcar
  firmware is a separate top-level `firmware/qcar_llm/` asset.
- CloudLLM setup, Web UI wiring and WebSocket message handlers run from the Brick's
  `app.py`; the host does not duplicate them.
- The original app's `python/qcar`, `python/robot_body.py` and voice modules were replaced by
  imports from the vendored Brick and libraries.

## Before publishing

- The project license is MIT (`LICENSE`).
- The `Repository` URLs in each `pyproject.toml` point at this GitHub repository.
- Decide whether to publish the packages separately or provide them through a Custom Brick.
- The package and import names (`qcar_hardware`, `qcar_body`, `qcar_vision`) are Qcar-specific;
  do not rename them back to packages from SunFounder's other robot projects.
- Distribution names are `qcar-hardware`, `qcar-body` and `qcar-vision`.
- For the Brick Registry, the GitHub repository must be public, the release tag must equal
  the `version` in `src/sunfounder/sunfounder_llm/brick_config.yaml`, and the release workflow must run
  successfully before submitting the Brick.
