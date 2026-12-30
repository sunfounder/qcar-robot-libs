# qcar_body

High-level body controller for the Arduino UNO Q Qcar robot. It builds on `qcar_hardware` and
adds bounded motion, LED state colours, gimbal helpers, safety checks and expressive
listening/speaking animations.

## Install

```bash
python -m pip install -e ./libs/qcar_hardware
python -m pip install -e ./libs/qcar_body
```

Distribution name: `qcar-body`; import name: `qcar_body`.

## Quick start

```python
import time

from arduino.app_utils import App
from qcar_body import UnoQCar

car = UnoQCar()


def loop():
    car.tick()
    time.sleep(0.02)


if car.start():
    car.forward(power=40, duration=1.0)
    try:
        App.run(user_loop=loop)
    finally:
        car.shutdown()
```

`forward()`/`backward()`/`turn_left()`/`turn_right()` start bounded or continuous
commands; keep calling `tick()` at roughly 20 Hz so the MCU heartbeat and motion timing
continue. `stop()` cancels motion, and `shutdown()` releases the body and turns LEDs off.

## Modules

- `car.py` — `UnoQCar` high-level controller
- `motion.py` — open-loop motion limits and conversions
- `safety.py` — local motion-safety defaults and gating
- `expressive.py` — LED, head and wheel expression presets

## Public API overview

- Lifecycle: `start()`, `connect()`, `tick()`, `shutdown()`
- Motion: `forward()`, `backward()`, `turn_left()`, `turn_right()`, `arc_left()`,
  `arc_right()`, `request_move()`, `request_turn()`, `request_arc()`, `stop()`,
  `stop_all()`, `emergency_stop()`, `clear_emergency_stop()`
- Speed: `set_speed()`, `adjust_speed()`, `speed_percent`
- Safety: `set_front_guard()`, `set_guard_distance()`, `set_cliff_protection()`,
  `set_cliff_threshold()`
- LEDs: `set_led_color()`, `set_led_blink()`, `adjust_led_brightness()`, `leds_off()`,
  `leds_on()`, `led_test()`
- Gimbal: `set_gimbal_pose()`, `pan_gimbal()`, `tilt_gimbal()`, `center_gimbal()`,
  `scan_gimbal()`
- State/status: `set_state()`, `state`, `status()`, `voice_status()`

States are strings: `idle`, `listening`, `thinking`, `speaking` and `error`. The constants
are exported from `qcar_body`.

`RobotBody` is retained as an alias of `UnoQCar` for code migrated from the original
`robot_body.py`. Voice parsing, cloud chat, STT/TTS and Web UI are intentionally outside
this library.

## Tests

```bash
python -m unittest discover -s libs/qcar_body/tests
```
