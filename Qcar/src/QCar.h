/**
 * @file QCar.h
 * @brief High-level motion and peripheral API for the Qcar.
 *
 * QCar uses the RobotShield low-level drivers for the two motor channels,
 * grayscale line sensors, battery/charging inputs, pan/tilt servos and the
 * HC-SR04 ultrasonic sensor. It owns the Qcar-specific behavior: mode state,
 * soft/hard stops, differential mixing, line following, gimbal angles, ramp,
 * reverse brake, watchdog and low-battery stop.
 *
 * The library has no Bridge dependency. The app sketch supplies the Bridge
 * adapter and telemetry frame.
 */

#ifndef QCAR_H
#define QCAR_H

#include <Arduino.h>
#include <RobotShield.h>

class QCar {
public:
  enum Mode : uint8_t {
    ModeIdle = 0,       // motors released, waiting
    ModeManual = 1,     // direct forward/backward/turn control
    ModeHardStop = 2,   // immediate brake, latched (keeps old E-STOP value)
    ModeFault = 3,      // fault, latched
    ModeLineFollow = 4, // grayscale line following
    ModeSoftStop = 5,   // normal ramp-down stop, not latched
  };

  enum Action : uint8_t {
    ActionForward = 0,
    ActionBackward = 1,
    ActionTurnLeft = 2,
    ActionTurnRight = 3,
  };

  QCar();

  /** Configure motors, grayscale, servos, battery and ultrasonic; enter Idle. */
  void begin();

  /** Call from loop(): sensors plus the 100 Hz control loop. */
  void update();

  /**
   * Change mode. 0 on success, -1 invalid mode, -2 a latched HardStop/Fault
   * must be cleared first. ModeLineFollow uses the default line-follow speed.
   */
  int setDriveMode(int mode);

  /** High-level motion: power is 0..100 percent. */
  int forward(int power_pct);
  int backward(int power_pct);
  int turnLeft(int power_pct);
  int turnRight(int power_pct);

  /**
   * @brief Move at the minimum non-zero wheel PWM that crosses the deadband.
   *
   * The default is 70/255. Use setMinMovePwm() after measuring the real
   * start-up threshold; without encoders this cannot be auto-detected.
   */
  int forwardMin();
  int backwardMin();

  /** Minimum non-zero wheel PWM used by forwardMin()/backwardMin(). */
  void setMinMovePwm(int pwm);
  int minMovePwm() const { return _minMovePwm; }

  /**
   * @brief Blocking convenience: move in one direction for a duration,
   *        keep the watchdog fed, then stop and wait 100 ms.
   *
   * Idle, SoftStop and LineFollow are resumed as Manual automatically. It
   * refuses to run from HardStop or Fault. The method calls update() itself,
   * so do not use it from inside an update callback.
   */
  bool moveFor(Action action, int power_pct, unsigned long duration_ms);

  /** Normal stop: ramp down, hold brake; not latched. */
  void softStop();

  /** Emergency stop: brake immediately and latch until cleared. */
  void hardStop();

  /** Clear HardStop and return to ModeIdle. */
  void clearHardStop();

  /** Clear Fault and return to ModeIdle. */
  void clearFault();

  /** Release both H-bridges immediately and let the wheels roll freely. */
  void releaseMotors();

  /** Start grayscale line following; false if HardStop/Fault is latched. */
  bool startLineFollow(int power_pct = 25);
  void stopLineFollow();
  bool isLineFollowing() const { return _mode == ModeLineFollow; }
  bool isLineLost() const { return _lineLost; }

  /**
   * @brief Calibrate line detection from raw white and black readings.
   *
   * The midpoint becomes the detection level. If black reads lower than white,
   * the sensor expects a dark line; otherwise it expects a bright line.
   */
  void calibrateLineSensor(int white_value, int black_value);
  int lineDetectLevel() const { return _lineThreshold; }
  bool detectsDarkLine() const { return _lineOnLow; }

  int readGrayscaleLeft() const { return _grayscale.left(); }
  int readGrayscaleMiddle() const { return _grayscale.middle(); }
  int readGrayscaleRight() const { return _grayscale.right(); }

  /** Pan/tilt gimbal angles in degrees, 0..180. */
  void setPan(int angle_deg);
  void setTilt(int angle_deg);
  void setGimbal(int pan_deg, int tilt_deg);
  void centerGimbal();

  int panAngle() const { return _pan.angle(); }
  int tiltAngle() const { return _tilt.angle(); }

  /** Last HC-SR04 distance in cm, or -1 when no echo is available. */
  int readDistanceCm() const { return _sonar.centimeters(); }

  /** Ramped wheel command in percent, -100..100. */
  int leftPower() const;
  int rightPower() const;

  /** Raw motor output, -255..255. Use this for diagnostics/Bridge telemetry. */
  int leftMotorOutput() const { return _leftPwm; }
  int rightMotorOutput() const { return _rightPwm; }
  int batteryMillivolts() const { return _battery.millivolts(); }
  bool isCharging() const { return _battery.charging(); }
  bool isLowBattery() const { return _battery.lowBattery(); }
  bool hasBattery() const { return _battery.hasBattery(); }
  Mode currentMode() const { return (Mode)_mode; }

  /** Telemetry flag bits matching the Qcar Python protocol. */
  uint16_t statusFlags() const;

private:
  int setMotionTarget(int forward_mm_s, int turn_mrad_s);
  int enterManualMotion();
  bool isOnLine(int raw) const;
  void updateLineFollow(unsigned long now);
  void updateMotors(unsigned long now);

  RobotShield::Motor _left;
  RobotShield::Motor _right;
  RobotShield::Servo _pan;
  RobotShield::Servo _tilt;
  RobotShield::Grayscale _grayscale;
  RobotShield::Battery _battery;
  RobotShield::Ultrasonic _sonar;

  // Written by Bridge callbacks, read by the loop-owned update().
  volatile uint8_t _mode = ModeIdle;
  volatile int _targetLeft = 0;
  volatile int _targetRight = 0;
  volatile unsigned long _lastCmdMs = 0;
  volatile int _minMovePwm = 70;
  volatile int _lineBaseSpeed = 0;
  volatile int _lineLastError = 0;
  volatile unsigned long _lineLastSeenMs = 0;
  volatile bool _lineLost = false;
  volatile int _lineThreshold = 6;
  volatile bool _lineOnLow = true;

  int _leftPwm = 0;
  int _rightPwm = 0;
  unsigned long _brakeUntilMs = 0;
  unsigned long _lastControlMs = 0;
  volatile unsigned long _lastLineMs = 0;
};

#endif // QCAR_H
