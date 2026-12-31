# Qcar Arduino Libraries

The modular Arduino stack for the Qcar robot on Arduino UNO Q + Robot Shield
V1.0, running in Arduino App Lab.

| Directory | Library name | Version | Dependencies | Responsibility |
| --- | --- | --- | --- | --- |
| [`robot_shield/`](robot_shield/README.md) | `robot_shield` | 0.3.0 | `Arduino_HardwareServo` | Direct-IO H-bridge motor, servo, grayscale, battery and HC-SR04 drivers |
| [`Qcar/`](Qcar/README.md) | `Qcar` | 0.10.0 | `robot_shield` | High-level motion, modes, soft/hard stops, grayscale line following, gimbal, battery and sonar |
| [`Qcar_bridge/`](Qcar_bridge/README.md) | `Qcar_bridge` | 0.1.0 | `Qcar`, `Arduino_RouterBridge` | App Lab Bridge commands, sketch-level `bridgeXxx` helpers and telemetry |

```text
sketch.ino
    ↓  bridgeXxx(...) / Bridge commands
Qcar_bridge
    ↓  QCar API + telemetry
Qcar
    ↓  hardware drivers
robot_shield
    ↓
Robot Shield V1.0 pins
```

## Install in an App Lab app

Copy the three directories into the app's `libraries/` folder and add them to
`sketch/sketch.yaml`:

```yaml
profiles:
  default:
    platforms:
      - platform: arduino:zephyr
    libraries:
      - Arduino_HardwareServo (0.0.1)
      - dir: ../libraries/robot_shield
      - dir: ../libraries/Qcar
      - dir: ../libraries/Qcar_bridge

default_profile: default
```

The sketch then includes:

```cpp
#include <QCarBridge.h>
```

`QCarBridge.h` includes `QCar.h`; `QCar.h` includes `RobotShield.h`.

## Minimal sketch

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

`QCarBridge::update()` must run continuously for motor control, watchdog and
telemetry.

## Examples

Small App Lab sketch examples are under [`examples/`](examples/README.md):

- [`move_car.ino`](examples/move_car/move_car.ino) — forward, backward, turn left, turn right
- [`gimbal.ino`](examples/gimbal/gimbal.ino) — pan, tilt, combined position and center
- [`line_follow.ino`](examples/line_follow/line_follow.ino) — white/black calibration and line following

See [`examples/README.md`](examples/README.md) for the idle Python host and
calibration notes.

## Direct-IO Robot Shield note

`robot_shield` is the direct-IO driver for the Qcar's Robot Shield V1.0
(MOTOR0 D2/D3, MOTOR1 D5/D6, servos D9/D10, grayscale A0/A2/A3). It is **not**
the upstream I2C co-processor `RobotShield` 1.0.6 library, which uses a
co-processor at `0x20` and a different API. Both libraries provide a
`RobotShield.h` header, so do not install them side by side.

## Pin map

- Motors: D2/D3, D5/D6
- Pan / tilt servos: D9 / D10
- Ultrasonic: TRIG D11, ECHO D12
- Grayscale: left A0, middle A2, right A3
- Battery: A4, charge status: A5

## License

[MIT](LICENSE) © SunFounder.
