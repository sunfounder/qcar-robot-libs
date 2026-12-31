# QCarBridge (App Lab adapter)

Bridge adapter for the `QCar` library on Arduino UNO Q App Lab.

```text
sketch.ino
        ↓  bridgeXxx(...)
QCarBridge (this library)
        ↓  QCar commands + 14-field telemetry
Qcar
```

It exposes the high-level QCar API to sketches as ordinary global functions and
to the Python side as Bridge RPC commands. It also sends the 14-field telemetry
frame (`qcar_telemetry`) every 100 ms.

## Requirements

- [`Qcar`](../Qcar/README.md)
- Arduino App Lab's `Arduino_RouterBridge`

## Sketch usage

```cpp
#include <QCarBridge.h>

void setup() {
  Serial.begin(115200);
  QCarBridge::begin();
  bridgeSetDriveMode(QCar::ModeManual);
  bridgeForward(40);
}

void loop() {
  QCarBridge::update();
  delay(1);
}
```

Functions such as `bridgeForward`, `bridgeSoftStop`, `bridgeHardStop`,
`bridgeStartLineFollow`, `bridgeForwardMin` and `bridgeSetGimbal` are declared
in [`src/QCarBridge.h`](src/QCarBridge.h). The `QCarBridge::update()` call is
required for control, watchdog and telemetry.

## Bridge commands

| Command | Purpose |
|---|---|
| `ping`, `set_mode` | Connection and mode |
| `forward`, `backward`, `turn_left`, `turn_right` | Manual motion |
| `stop`, `soft_stop`, `hard_stop` | Stops |
| `clear_hard_stop`, `clear_fault` | Clear latched states |
| `forward_min`, `backward_min` | Minimum-PWM movement |
| `set_min_move_pwm`, `min_move_pwm` | Deadband tuning |
| `start_line_follow`, `stop_line_follow` | Grayscale line following |
| `calibrate_line_sensor` | White/black calibration |
| `set_pan`, `set_tilt`, `set_gimbal` | Pan/tilt servos |

`QCarBridge::begin()` must be called once after `Serial.begin()`.
