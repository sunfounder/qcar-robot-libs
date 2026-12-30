# qcar_hardware

Python hardware API for the Arduino UNO Q Qcar robot. It is the Linux-side client for the
Qcar MCU sketch and uses Arduino App Lab's `Bridge` for every hardware command.

## Install

```bash
python -m pip install -e ./libs/qcar_hardware
```

Distribution name: `qcar-hardware`; import name: `qcar_hardware`.

## Modules

- `bridge.py` — lazy wrapper around `arduino.app_utils.Bridge`
- `config.py` — `QCarConfig` motion/servo limits
- `telemetry.py` — `Telemetry` CSV parser and flags
- `device.py` — `QCarDevice`: Bridge transport, connect/heartbeat state, telemetry
- `motor.py` — `Motors`: wheel PWM, differential drive and target heartbeat
- `led.py` — `LEDStrip`: colour, blink, off and self-test
- `servo.py` — `PanTilt`: pan/tilt angle state, limits and center
- `sensors.py` — `Ultrasonic`, `Grayscale`, `Battery`, and the combined `Sensors` view
- `safety.py` — `SafetyGuard`: E-STOP and MCU auto-guard commands
- `robot.py` — `QCar`: compatibility facade that composes the components

The low-level components can be used without the facade:

```python
from qcar_hardware import QCar

car = QCar()
car.connect()
car.motors.set_pwm(60, 60)
car.leds.set_color(0, 255, 0, 30)
car.pan_tilt.set(10, -5)
car.sensors.ultrasonic.read()
car.safety.set_auto_guard(300, True)
car.update()
```

`QCar` also keeps the original API (`forward()`, `set_cam()`, `set_leds()`, etc.) as
compatibility methods that delegate to the same components.

## Quick start

```python
import time

from qcar_hardware import QCar

car = QCar()
car.connect()
car.forward(40)          # sets a target; update() sends the 20 Hz heartbeat

for _ in range(100):
    car.update()
    time.sleep(0.02)

car.stop()
```

The sketch must implement the commands used by the components, including `ping`,
`set_mode`, `set_twist`, `set_wheel_pwm`, `set_servo`, `set_leds`, `set_auto_guard`,
`stop` and `estop`.

## Firmware note

The Python package does not contain the MCU firmware and cannot flash it. The Qcar firmware
lives in `firmware/qcar_llm/` at the repository root and must be flashed separately; without
it, Bridge calls fail.

## Tests

```bash
python -m unittest discover -s libs/qcar_hardware/tests
```
