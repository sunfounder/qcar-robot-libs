# Qcar App Lab sketch examples

These examples use the `Qcar_bridge` functions. Keep `QCarBridge::update()` in
`loop()` so motion control, watchdog and telemetry keep running.

The three libraries are at the repository root. An App Lab app needs them under
its own `libraries/` folder and listed in `sketch/sketch.yaml` (see the root
[README](../README.md#install-in-an-app-lab-app)).

Recommended idle Python host, so Python does not interfere with the sketch:

```python
import time

from arduino.app_utils import App, Bridge

Bridge.provide("qcar_telemetry", lambda _data: None)


def loop():
    time.sleep(0.05)


App.run(user_loop=loop)
```

## Examples

| Example | What it shows |
| --- | --- |
| [`move_car/move_car.ino`](move_car/move_car.ino) | Forward, backward, turn left and turn right using `bridgeMoveFor` |
| [`gimbal/gimbal.ino`](gimbal/gimbal.ino) | Pan, tilt, combined gimbal position and center |
| [`line_follow/line_follow.ino`](line_follow/line_follow.ino) | Calibrate grayscale probes and start line following |

### move_car

Lift the wheels for the first run. The blocking `bridgeMoveFor` helper runs each
action, keeps the watchdog fed, then soft-stops.

### gimbal

Moves the pan/tilt servos only; it does not drive the wheels. Angles are 0..180
degrees.

### line_follow

Before running, measure the white and black readings with:

```cpp
bridgeReadGrayscaleLeft();
bridgeReadGrayscaleMiddle();
bridgeReadGrayscaleRight();
```

Replace `900` and `80` in the example with the measured white and black
averages. Put the car on the line before starting the app. The example follows
the line at 25% power; it soft-stops when the line is lost or an obstacle is
within 150 mm.
