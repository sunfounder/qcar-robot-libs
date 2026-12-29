# Qcar Robot Libraries

Reusable Python libraries extracted from the **Qcar Cloud LLM Demo** and shaped after the
layering used by SunFounder's PiCar-X (`robot_hat` / `vilib` / product-level library).

The repository contains three importable packages under `libs/` and complete App Lab
application projects under `examples/`, including the full LLM application at
`examples/cloud_llm_demo/`. App-level voice, chat, STT/TTS and Web UI code stays outside
the libraries.

## Packages and application

| Directory | Import name | Distribution name | Responsibility |
| --- | --- | --- | --- |
| `libs/robot_hat/` | `robot_hat` | `qcar-robot-hat` | Hardware API over Arduino App Lab `Bridge`: connection, telemetry, motor/PWM, servo, LED, sensors and E-STOP |
| `libs/vilib/` | `vilib` | `qcar-vilib` | Colour CSI camera wrapper (`Vision`); detection/model features are future work |
| `libs/unoq_car/` | `unoq_car` | `qcar-unoq-car` | High-level robot body: bounded motion, safety, LED/gimbal helpers and expressive states |
| `examples/cloud_llm_demo/` | App Lab app | — | Complete Qcar voice + text LLM application, migrated to the libraries |

`unoq_car` depends on `robot_hat`. `vilib` is independent and optional.

```text
robot_hat       Python hardware API    (like robot_hat for PiCar-X)
    ↑
unoq_car        high-level robot API   (like picarx for PiCar-X)

vilib           camera / future vision (like vilib for PiCar-X)

cloud_llm_demo  full App Lab app      (voice, LLM, STT/TTS, web UI)
```

## Repository layout

```text
qcar-robot-libs/
├── libs/
│   ├── robot_hat/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── robot_hat/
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
│   ├── vilib/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── vilib/
│   │   │   ├── __init__.py
│   │   │   ├── camera_color.py
│   │   │   └── vision.py
│   │   └── tests/
│   ├── unoq_car/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── unoq_car/
│   │   │   ├── __init__.py
│   │   │   ├── car.py
│   │   │   ├── expressive.py
│   │   │   ├── motion.py
│   │   │   └── safety.py
│   │   └── tests/
├── examples/
│   ├── cloud_llm_demo/          # complete App Lab LLM app
│   │   ├── app.yaml
│   │   ├── bricks/llm_demo/     # reusable voice/chat/robot Brick
│   │   ├── python/main.py       # host WebUI wiring
│   │   ├── assets/
│   │   └── sketch/
│   ├── camera_snapshot.py
│   ├── robot_hat_heartbeat.py
│   └── unoq_car_move.py
├── requirements-dev.txt
└── README.md
```

## Requirements

- Arduino UNO Q with the Qcar sketch providing the `Bridge` commands used by `robot_hat`.
- Arduino App Lab's Python runtime for `arduino.app_utils` / `arduino.app_peripherals`.
- A CSI camera for `vilib.Vision`; OpenCV for JPEG encoding.
- Python 3.10+ for development and tests.

The Qcar sketch is not included in the Python packages. It must be supplied by the
application (the App Lab app's `sketch/` directory). `robot_hat` is the Linux-side client,
analogous to SunFounder's `robot_hat`, while the firmware runs on the Qcar MCU.

## Install for development

From the repository root:

```bash
python -m pip install -e ./libs/robot_hat
python -m pip install -e ./libs/vilib
python -m pip install -e ./libs/unoq_car
```

or:

```bash
python -m pip install -r requirements-dev.txt
```

For App Lab delivery, the packages can be vendored inside an app or a Custom Brick, or
listed in a Brick's `requirements.txt` after they are published under the distribution names
above.

## Quick start

Inside an App Lab app that has the Qcar sketch:

```python
import time

from arduino.app_utils import App
from unoq_car import UnoQCar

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
from vilib import Vision

vision = Vision()          # default 640x480, 10 fps; uses the UNO Q CSI camera
vision.start()
frame = vision.capture()   # BGR numpy array
jpeg = vision.latest_jpeg()
vision.stop()
```

## LLM example

`examples/cloud_llm_demo/` is the full Qcar Cloud LLM Demo migrated to the libraries. It is a
ready-to-import App Lab application and includes the Qcar `sketch/`, web assets, tests and a
thin host `python/main.py`. The reusable voice/chat/robot core is packaged as the local
`bricks/llm_demo/` Brick, which vendors `robot_hat`, `unoq_car` and the voice modules so the
example can run without publishing packages to PyPI.

See [`examples/cloud_llm_demo/README.md`](examples/cloud_llm_demo/README.md) for API key setup and
run instructions. The API key in the example is blank; configure it in App Lab's CloudLLM
Brick or in the example's `python/main.py`.

## Tests

The library tests use fake cars/cameras and do not need a board or OpenCV. The example
tests use fake App Lab modules and hardware:

```bash
python -m unittest discover -s libs/robot_hat/tests
python -m unittest discover -s libs/vilib/tests
python -m unittest discover -s libs/unoq_car/tests
python -m unittest discover -s examples/cloud_llm_demo/tests
```

## Layer notes

- `robot_hat` hardware components:
  - `device.py`: Bridge transport, telemetry, connection/heartbeat state.
  - `motor.py`: wheel PWM and differential-drive commands, target state and heartbeat.
  - `servo.py`: pan/tilt servo angle state, limits and center.
  - `led.py`: LED strip colour, blink, off and self-test.
  - `sensors.py`: ultrasonic, grayscale and battery views over telemetry.
  - `safety.py`: E-STOP and MCU auto-guard commands.
  - `robot.py`: `QCar` facade that composes the components and preserves the old API.
- `unoq_car` modules:
  - `car.py`: `UnoQCar` high-level controller.
  - `motion.py`: open-loop motion limits and conversions.
  - `safety.py`: local motion-safety defaults and gating.
  - `expressive.py`: LED, head and wheel expression presets.
  - `RobotBody` remains an alias of `UnoQCar`.
- `vilib` is a new minimal camera wrapper. The LLM demo has no camera/vision code;
  detection, face/QR recognition and model integration are future additions.
- `examples/cloud_llm_demo/bricks/llm_demo/` is the reusable Brick: it contains the voice
  modules, intent/action layer, conversation session, microphone diagnostic, `robot_hat` and
  `unoq_car`. The host App keeps `app.yaml`, `assets/`, `python/main.py` and `sketch/`.
- CloudLLM setup, Web UI wiring and WebSocket message handlers remain application-level code
  in `examples/cloud_llm_demo/python/main.py`.
- The original app's `python/qcar`, `python/robot_body.py` and voice modules were replaced by
  imports from the vendored Brick and libraries.

## Before publishing

- Pick and add a project license (`LICENSE`).
- Replace the placeholder `Repository` URLs in each `pyproject.toml`.
- Decide whether to publish the packages separately or provide them through a Custom Brick.
- The import names `robot_hat` and `vilib` overlap with SunFounder's Raspberry Pi packages;
  do not install both in the same Python environment unless intentional. Distribution names
  are prefixed with `qcar-` to reduce PyPI collisions.
