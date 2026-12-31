# RobotShield (low-level layer)

Low-level direct-IO drivers for **Robot Shield V1.0** on Arduino UNO Q.

| Driver | Hardware |
|---|---|
| `RobotShield::Motor` | One H-bridge channel (e.g. D2/D3 or D5/D6) |
| `RobotShield::Servo` | One 50 Hz servo signal (e.g. D9 or D10) |
| `RobotShield::Grayscale` | Three analog line probes (default A0/A2/A3) |
| `RobotShield::Battery` | Battery / 3 on A4, charging status on A5 |
| `RobotShield::Ultrasonic` | HC-SR04 TRIG / ECHO pins |

This layer only knows pins and hardware timing. It does not know the Qcar's
wheel speeds, differential mixing, ramps, Bridge commands or Python protocol.

The upstream SunFounder `RobotShield 1.0.6` library is for a different board
with an I2C co-processor at 0x20 and is not used by this direct-IO library.

## Motor

`Motor(pin_a, pin_b)`; `begin()`, `setPwm(-255..255)`, `setPower(-100..100)`,
`brake()`, `coast()`, `setInverted(bool)`.

Zero PWM coasts. `brake()` drives both H-bridge inputs HIGH. The Zephyr
`pinMode(OUTPUT)` workaround is contained in the driver.

## Servo

`Servo(pin)`; `begin()` attaches the hardware PWM channel and centers at 90
degrees. `setAngle(0..180)` changes the angle, `angle()` reads the last
requested angle, and `detach()` releases the channel. It uses
`Arduino_HardwareServo` for stable 50 Hz servo timing.

## Grayscale

`Grayscale(left_pin, middle_pin, right_pin)` defaults to A0/A2/A3;
`begin()` and `update()` sample the probes. Getters `left()`, `middle()` and
`right()` return raw values 0..1023. The driver does not decide threshold,
line side or steering.

## Battery

`Battery(adc_pin, charge_pin)`; `begin()` and `update()` sample the inputs.
Getters: `millivolts()`, `charging()`, `hasBattery()`, `lowBattery()`.

`NO_BATTERY_MV = 5500`, `LOW_BATTERY_MV = 6800`.

## Ultrasonic

`Ultrasonic(trig_pin, echo_pin)`; call `begin()` once and `update()` from the
main loop. `update()` triggers every 50 ms and uses an interrupt to measure the
echo without blocking for the echo pulse. `centimeters()` returns the last
reading or `-1`; `hasEcho()` says whether it is valid.

Only one `Ultrasonic` instance is supported, because the echo input uses one
shared interrupt handler.

## Dependencies

Arduino core and `Arduino_HardwareServo` (for `RobotShield::Servo`). The
sketch application supplies `Arduino_RouterBridge`; the Qcar motion layer is
in the separate `QCar` library.
