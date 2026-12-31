# Qcar Arduino libraries

Modular Arduino stack for the Qcar on Arduino UNO Q + Robot Shield V1.0,
running in Arduino App Lab.

| Directory | Library name | Version | Dependencies | Responsibility |
| --- | --- | --- | --- | --- |
| `robot_shield/` | `robot_shield` | 0.3.0 | `Arduino_HardwareServo` | Direct-IO hardware drivers: H-bridge motor, servo, grayscale, battery and HC-SR04 |
| `Qcar/` | `Qcar` | 0.10.0 | `robot_shield` | High-level motion, modes, stops, grayscale line following, gimbal, battery and sonar |
| `Qcar_bridge/` | `Qcar_bridge` | 0.1.0 | `Qcar`, `Arduino_RouterBridge` | App Lab Bridge commands, sketch-level `bridgeXxx` helpers and telemetry |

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

## Direct-IO Robot Shield note

`robot_shield` is the direct-IO driver for the Qcar's Robot Shield V1.0
(MOTOR0 D2/D3, MOTOR1 D5/D6, servos D9/D10, grayscale A0/A2/A3). It is **not**
the upstream I2C co-processor RobotShield 1.0.6 library, which uses a
co-processor at 0x20 and a different API. Do not install both Arduino
libraries in the same sketch environment; their `RobotShield.h` headers
collide.

## Pin map

- Motors: D2/D3, D5/D6
- Pan / tilt servos: D9 / D10
- Ultrasonic: TRIG D11, ECHO D12
- Grayscale: left A0, middle A2, right A3
- Battery: A4, charge status: A5

## Firmware

The existing monolithic Qcar firmware remains under
[`firmware/qcar_llm/`](../firmware/qcar_llm/README.md). The libraries in this
directory are the modular stack for new App Lab sketches.
