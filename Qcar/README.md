# Qcar (high-level layer)

Qcar motion and peripheral API built on the `robot_shield` low-level drivers.

```text
Qcar_bridge / sketch
        ↓  bridgeXxx(...)
QCar / Qcar (this library)
        ↓  mode, stops, mixing, line-follow, ramp, watchdog, policy
robot_shield (Motor / Servo / Grayscale / Battery / Ultrasonic)
        ↓
Robot Shield V1.0 pins
```

Qcar owns the Qcar-specific behavior and does not touch pins directly. The
lower layer is [`robot_shield`](../robot_shield/README.md). The library itself
has no Bridge dependency; the App Lab adapter is [`Qcar_bridge`](../Qcar_bridge/README.md).

## Public API

```cpp
#include <QCar.h>
```

- `begin()` — initialize motors, grayscale, pan/tilt servos, battery and
  HC-SR04 drivers; enter `ModeIdle`. Both servos are centred at 90 degrees.
- `update()` — call from `loop()`; polls grayscale and ultrasonic sensors and
  runs the 100 Hz motor/battery control loop.
- `setDriveMode(int)` — `0=Idle`, `1=Manual`, `2=HardStop`, `3=Fault`,
  `4=LineFollow`, `5=SoftStop`. `HardStop` and `Fault` are latched.
- `forward(powerPct)`, `backward(powerPct)`, `turnLeft(powerPct)`,
  `turnRight(powerPct)` — power is 0..100 percent. Any of these resumes from
  Idle/SoftStop/LineFollow into Manual, except when latched.
- `moveFor(Action, powerPct, durationMs)` — blocking timed action.
- `softStop()` — normal ramp-down stop, then brake hold; not latched.
- `hardStop()` — immediate brake and latch. Requires `clearHardStop()`.
- `clearHardStop()` / `clearFault()` — return a latched state to `ModeIdle`.
- `releaseMotors()` — set Idle and release both H-bridges.
- `forwardMin()` / `backwardMin()` — move at the minimum non-zero wheel PWM
  (the deadband floor). Tune with `setMinMovePwm(pwm)`; read with
  `minMovePwm()`. Default is 70/255.
- `startLineFollow(powerPct)` / `stopLineFollow()` — grayscale line follow.
  On line loss it searches for up to 300 ms, then soft-stops and sets
  `isLineLost()`. An obstacle within 150 mm soft-stops it.
- `calibrateLineSensor(whiteValue, blackValue)` — compute the midpoint
  detection level and dark/bright polarity from raw readings. Read back with
  `lineDetectLevel()` and `detectsDarkLine()`.
- `readGrayscaleLeft()`, `readGrayscaleMiddle()`, `readGrayscaleRight()` —
  raw grayscale readings, 0..1023.
- `setPan(angleDeg)`, `setTilt(angleDeg)`, `setGimbal(panDeg, tiltDeg)` —
  pan/tilt angles, 0..180; hardware clamps out-of-range values.
- `centerGimbal()`, `panAngle()`, `tiltAngle()`.
- `readDistanceCm()` — last HC-SR04 reading, or `-1` if no echo.
- `leftPower()`, `rightPower()` — ramped wheel command, -100..100 percent.
- `leftMotorOutput()`, `rightMotorOutput()` — raw -255..255 for diagnostics.
- `batteryMillivolts()`, `isCharging()`, `isLowBattery()`, `hasBattery()`,
  `currentMode()`, `statusFlags()`.

`forward(50)` maps to 300 mm/s and `turnLeft(50)` maps to 1250 mrad/s. The
current Qcar has no wheel encoders, so there is no absolute "drive N cm" API;
the application controls duration, while Qcar controls direction, mixing and
speed.

`moveFor()` is blocking for simple sketch demos. It calls `QCar::update()`
itself but does not send Bridge telemetry. Do not use it while Python is also
sending motion commands.

## Mode and safety

- `ModeIdle`: motors released.
- `ModeManual`: direct motion.
- `ModeLineFollow`: grayscale line following.
- `ModeSoftStop`: ramp to zero, then hold brake; not latched.
- `ModeHardStop`: immediate brake; latched; requires `clearHardStop()`.
- `ModeFault`: latched; requires `clearFault()`.
- Low battery, line loss and front obstacle enter SoftStop.
- Communication watchdog zeros the target after 300 ms and enters SoftStop
  after 1000 ms.
- Soft and hard stop are software-level stops. They do not cut motor power;
  a physical power cut needs an external safety circuit.

Flags: bit 0 hard stop/fault, bit 1 low battery, bit 4 sonar echo, bit 5 line
lost, bit 7 charging, bit 8 no battery.

## Line-follow calibration

1. Put the probes on white and read `readGrayscaleLeft/Middle/Right()`.
2. Put them on black and read again.
3. Call `calibrateLineSensor(whiteAverage, blackAverage)`.

The midpoint becomes `lineDetectLevel()`. If black is lower than white,
`detectsDarkLine()` is true. The default before calibration is level 6 and a
dark line.

## Calibration values

- PWM range 0..255, deadband `minMovePwm()` default 70.
- Maximum wheel speed 600 mm/s, maximum yaw 2500 mrad/s.
- Track width 150 mm, right motor inverted.
- Ramp: 8/10 ms; reverse brake: 60 ms.
- Line follow: 900 mrad/s steering, 650 mrad/s search, 150 mm obstacle stop,
  300 ms line-loss timeout.

## Pin mapping

- Motors: MOTOR0 D2/D3, MOTOR1 D5/D6.
- Battery: A4 (Vbat / 3), charge: A5.
- Pan: D9, tilt: D10.
- Ultrasonic: TRIG D11, ECHO D12.
- Grayscale: left/middle/right A0/A2/A3.

`robot_shield` uses `Arduino_HardwareServo` for the servos. The App Lab sketch
profile must include it.
