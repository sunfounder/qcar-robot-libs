/**
 * @file QCar.cpp
 * @brief High-level Qcar behavior on top of the RobotShield drivers.
 */

#include "QCar.h"
#include <math.h>

namespace {

const int PIN_SONAR_TRIG = 11;
const int PIN_SONAR_ECHO = 12;
const int PIN_PAN_SERVO = 9;
const int PIN_TILT_SERVO = 10;
const int PIN_GRAY_LEFT = A0;
const int PIN_GRAY_MIDDLE = A2;
const int PIN_GRAY_RIGHT = A3;

const int PWM_MAX = 255;
const int MAX_RAMP_STEP = 8;
const int MAX_WHEEL_MM_S = 600;
const int MAX_YAW_MRAD_S = 2500;
const int TRACK_WIDTH_MM = 150;
const int REVERSE_BRAKE_MS = 60;

const unsigned long WATCHDOG_MS = 300;
const unsigned long WATCHDOG_STOP_MS = 1000;

const bool LEFT_INVERT = false;
const bool RIGHT_INVERT = true;

const int LINE_TURN_RATE = 900;
const int LINE_SEARCH_RATE = 650;
const int LINE_STOP_MM = 150;
const int LINE_DEFAULT_POWER_PCT = 25;
const unsigned long LINE_UPDATE_MS = 50;
const unsigned long LINE_LOST_TIMEOUT_MS = 300;

int clampInt(int value, int lo, int hi) {
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

float clampFloat(float value, float lo, float hi) {
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

int rampToward(int current, int target, int step) {
  if (target > current) return (current + step > target) ? target : current + step;
  if (target < current) return (current - step < target) ? target : current - step;
  return current;
}

int speedToPwm(float v, int deadband) {
  const float u = clampFloat(v / (float)MAX_WHEEL_MM_S, -1.0f, 1.0f);
  if (fabsf(u) < 0.01f) return 0;

  const int floor = clampInt(deadband, 0, PWM_MAX);
  const float magnitude = (float)floor +
                          (float)(PWM_MAX - floor) * fabsf(u);
  const int pwm = (int)(magnitude + 0.5f);
  return (u > 0.0f) ? pwm : -pwm;
}

int pwmToPower(int pwm) {
  if (pwm == 0) return 0;
  const int magnitude = (abs(pwm) * 100 + 127) / 255;
  return (pwm < 0) ? -magnitude : magnitude;
}

} // namespace

QCar::QCar()
    : _left(RobotShield::Board::MOTOR0_IN1, RobotShield::Board::MOTOR0_IN2),
      _right(RobotShield::Board::MOTOR1_IN1, RobotShield::Board::MOTOR1_IN2),
      _pan(PIN_PAN_SERVO),
      _tilt(PIN_TILT_SERVO),
      _grayscale(PIN_GRAY_LEFT, PIN_GRAY_MIDDLE, PIN_GRAY_RIGHT),
      _battery(RobotShield::Board::BATTERY_ADC, RobotShield::Board::CHARGE_STATUS),
      _sonar(PIN_SONAR_TRIG, PIN_SONAR_ECHO) {
  _left.id("M0");
  _right.id("M1");
}

void QCar::begin() {
  _left.begin();
  _right.begin();
  _left.setInverted(LEFT_INVERT);
  _right.setInverted(RIGHT_INVERT);

  _pan.begin();
  _tilt.begin();
  _grayscale.begin();

  _battery.begin();
  _sonar.begin();

  _mode = ModeIdle;
  _targetLeft = 0;
  _targetRight = 0;
  _leftPwm = 0;
  _rightPwm = 0;
  _brakeUntilMs = 0;
  _lineBaseSpeed = 0;
  _lineLastError = 0;
  _lineLastSeenMs = millis();
  _lineLost = false;

  _lastControlMs = millis();
  _lastCmdMs = _lastControlMs;
  _lastLineMs = _lastControlMs;
}

void QCar::update() {
  _sonar.update();
  _grayscale.update();

  const unsigned long now = millis();
  if (now - _lastControlMs < 10) return;

  _lastControlMs = now;
  _battery.update();

  if (_mode == ModeLineFollow && (now - _lastLineMs >= LINE_UPDATE_MS)) {
    _lastLineMs = now;
    updateLineFollow(now);
  }

  updateMotors(now);
}

int QCar::setDriveMode(int mode) {
  if (mode < ModeIdle || mode > ModeSoftStop) return -1;

  if ((_mode == ModeHardStop || _mode == ModeFault) && mode != _mode) {
    return -2;
  }

  switch (mode) {
    case ModeIdle:
      _mode = ModeIdle;
      _targetLeft = 0;
      _targetRight = 0;
      _lineLost = false;
      _lastCmdMs = millis();
      return 0;

    case ModeManual:
      _mode = ModeManual;
      _targetLeft = 0;
      _targetRight = 0;
      _lineLost = false;
      _lastCmdMs = millis();
      return 0;

    case ModeLineFollow:
      return startLineFollow(LINE_DEFAULT_POWER_PCT) ? 0 : -2;

    case ModeSoftStop:
      softStop();
      return 0;

    case ModeHardStop:
      hardStop();
      return 0;

    case ModeFault:
      _mode = ModeFault;
      _targetLeft = 0;
      _targetRight = 0;
      _lineLost = false;
      _left.brake();
      _right.brake();
      _leftPwm = 0;
      _rightPwm = 0;
      _lastCmdMs = millis();
      return 0;
  }

  return -1;
}

int QCar::setMotionTarget(int forward_mm_s, int turn_mrad_s) {
  if (_mode == ModeHardStop || _mode == ModeFault) return -2;

  forward_mm_s = clampInt(forward_mm_s, -MAX_WHEEL_MM_S, MAX_WHEEL_MM_S);
  turn_mrad_s = clampInt(turn_mrad_s, -MAX_YAW_MRAD_S, MAX_YAW_MRAD_S);

  const float turnRad = (float)turn_mrad_s / 1000.0f;
  const float halfTrack = (float)TRACK_WIDTH_MM * 0.5f;
  float vLeft = (float)forward_mm_s - turnRad * halfTrack;
  float vRight = (float)forward_mm_s + turnRad * halfTrack;

  const float maxAbs = fmaxf(fabsf(vLeft), fabsf(vRight));
  if (maxAbs > (float)MAX_WHEEL_MM_S) {
    const float scale = (float)MAX_WHEEL_MM_S / maxAbs;
    vLeft *= scale;
    vRight *= scale;
  }

  const int deadband = clampInt(_minMovePwm, 0, PWM_MAX);
  _targetLeft = speedToPwm(vLeft, deadband);
  _targetRight = speedToPwm(vRight, deadband);
  _lastCmdMs = millis();
  return 0;
}

int QCar::enterManualMotion() {
  if (_mode == ModeHardStop || _mode == ModeFault) return -2;

  if (_mode != ModeManual) {
    _mode = ModeManual;
    _lineLost = false;
  }
  return 0;
}

int QCar::forward(int power_pct) {
  if (enterManualMotion() != 0) return -2;
  power_pct = clampInt(power_pct, 0, 100);
  return setMotionTarget(power_pct * MAX_WHEEL_MM_S / 100, 0);
}

int QCar::backward(int power_pct) {
  if (enterManualMotion() != 0) return -2;
  power_pct = clampInt(power_pct, 0, 100);
  return setMotionTarget(-power_pct * MAX_WHEEL_MM_S / 100, 0);
}

int QCar::turnLeft(int power_pct) {
  if (enterManualMotion() != 0) return -2;
  power_pct = clampInt(power_pct, 0, 100);
  return setMotionTarget(0, power_pct * MAX_YAW_MRAD_S / 100);
}

int QCar::turnRight(int power_pct) {
  if (enterManualMotion() != 0) return -2;
  power_pct = clampInt(power_pct, 0, 100);
  return setMotionTarget(0, -power_pct * MAX_YAW_MRAD_S / 100);
}

int QCar::forwardMin() {
  if (enterManualMotion() != 0) return -2;

  const int pwm = clampInt(_minMovePwm, 0, PWM_MAX);
  _targetLeft = pwm;
  _targetRight = pwm;
  _lastCmdMs = millis();
  return 0;
}

int QCar::backwardMin() {
  if (enterManualMotion() != 0) return -2;

  const int pwm = clampInt(_minMovePwm, 0, PWM_MAX);
  _targetLeft = -pwm;
  _targetRight = -pwm;
  _lastCmdMs = millis();
  return 0;
}

void QCar::setMinMovePwm(int pwm) {
  _minMovePwm = clampInt(pwm, 0, PWM_MAX);
}

bool QCar::moveFor(Action action, int power_pct, unsigned long duration_ms) {
  if (action > ActionTurnRight) return false;
  if (enterManualMotion() != 0) return false;

  const unsigned long start = millis();
  do {
    int result;
    switch (action) {
      case ActionForward:   result = forward(power_pct);   break;
      case ActionBackward:  result = backward(power_pct);  break;
      case ActionTurnLeft:  result = turnLeft(power_pct);  break;
      case ActionTurnRight: result = turnRight(power_pct); break;
      default:              return false;
    }

    if (result != 0) {
      if (_mode != ModeHardStop && _mode != ModeFault) softStop();
      return false;
    }

    update();
    if (millis() - start >= duration_ms) break;
    delay(20);
  } while (true);

  softStop();
  const unsigned long stopStart = millis();
  while (millis() - stopStart < 500) {
    update();
    if (_leftPwm == 0 && _rightPwm == 0) break;
    delay(10);
  }
  delay(100);
  return true;
}

void QCar::softStop() {
  if (_mode == ModeHardStop || _mode == ModeFault) return;

  _mode = ModeSoftStop;
  _targetLeft = 0;
  _targetRight = 0;
  _lastCmdMs = millis();
}

void QCar::hardStop() {
  _mode = ModeHardStop;
  _targetLeft = 0;
  _targetRight = 0;
  _left.brake();
  _right.brake();
  _leftPwm = 0;
  _rightPwm = 0;
  _brakeUntilMs = 0;
  _lastCmdMs = millis();
}

void QCar::clearHardStop() {
  if (_mode != ModeHardStop) return;

  _mode = ModeIdle;
  _targetLeft = 0;
  _targetRight = 0;
  _lineLost = false;
  _leftPwm = 0;
  _rightPwm = 0;
  _brakeUntilMs = 0;
  _left.coast();
  _right.coast();
  _lastCmdMs = millis();
}

void QCar::clearFault() {
  if (_mode != ModeFault) return;

  _mode = ModeIdle;
  _targetLeft = 0;
  _targetRight = 0;
  _lineLost = false;
  _leftPwm = 0;
  _rightPwm = 0;
  _brakeUntilMs = 0;
  _left.coast();
  _right.coast();
  _lastCmdMs = millis();
}

void QCar::releaseMotors() {
  if (_mode == ModeHardStop || _mode == ModeFault) return;

  _mode = ModeIdle;
  _targetLeft = 0;
  _targetRight = 0;
  _lineLost = false;
  _leftPwm = 0;
  _rightPwm = 0;
  _brakeUntilMs = 0;
  _lastCmdMs = millis();
  _left.coast();
  _right.coast();
}

bool QCar::startLineFollow(int power_pct) {
  if (_mode == ModeHardStop || _mode == ModeFault) return false;

  power_pct = clampInt(power_pct, 0, 100);
  const unsigned long now = millis();

  _mode = ModeLineFollow;
  _targetLeft = 0;
  _targetRight = 0;
  _lineBaseSpeed = power_pct * MAX_WHEEL_MM_S / 100;
  _lineLastError = 0;
  _lineLastSeenMs = now;
  _lineLost = false;
  _lastCmdMs = now;
  _lastLineMs = now;

  _grayscale.update();
  updateLineFollow(now);
  return true;
}

void QCar::stopLineFollow() {
  if (_mode != ModeLineFollow) return;
  softStop();
}

void QCar::calibrateLineSensor(int white_value, int black_value) {
  white_value = clampInt(white_value, 0, 1023);
  black_value = clampInt(black_value, 0, 1023);
  _lineThreshold = (white_value + black_value) / 2;
  _lineOnLow = (black_value <= white_value);
}

bool QCar::isOnLine(int raw) const {
  return _lineOnLow ? (raw < _lineThreshold) : (raw > _lineThreshold);
}

void QCar::updateLineFollow(unsigned long now) {
  if (_mode != ModeLineFollow) return;
  if (_lineBaseSpeed <= 0) {
    softStop();
    return;
  }

  const int distance_cm = _sonar.centimeters();
  if (distance_cm >= 0 && distance_cm <= LINE_STOP_MM) {
    softStop();
    return;
  }

  const bool left_on = isOnLine(_grayscale.left());
  const bool middle_on = isOnLine(_grayscale.middle());
  const bool right_on = isOnLine(_grayscale.right());

  if (left_on || middle_on || right_on) {
    _lineLastSeenMs = now;
    _lineLost = false;

    const int error = (left_on ? 1 : 0) - (right_on ? 1 : 0);
    if (error != 0) _lineLastError = error;

    setMotionTarget(_lineBaseSpeed, error * LINE_TURN_RATE);
    return;
  }

  if (now - _lineLastSeenMs >= LINE_LOST_TIMEOUT_MS) {
    _lineLost = true;
    softStop();
    return;
  }

  setMotionTarget(0, _lineLastError * LINE_SEARCH_RATE);
}

int QCar::leftPower() const {
  return pwmToPower(_leftPwm);
}

int QCar::rightPower() const {
  return pwmToPower(_rightPwm);
}

void QCar::setPan(int angle_deg) {
  _pan.setAngle(angle_deg);
}

void QCar::setTilt(int angle_deg) {
  _tilt.setAngle(angle_deg);
}

void QCar::setGimbal(int pan_deg, int tilt_deg) {
  setPan(pan_deg);
  setTilt(tilt_deg);
}

void QCar::centerGimbal() {
  setGimbal(90, 90);
}

void QCar::updateMotors(unsigned long now) {
  if (_mode == ModeHardStop || _mode == ModeFault) {
    _left.brake();
    _right.brake();
    _leftPwm = 0;
    _rightPwm = 0;
    return;
  }

  if (_mode == ModeIdle) {
    _left.coast();
    _right.coast();
    _leftPwm = 0;
    _rightPwm = 0;
    return;
  }

  if (_mode == ModeSoftStop) {
    _targetLeft = 0;
    _targetRight = 0;
    if (_leftPwm == 0 && _rightPwm == 0) {
      _left.brake();
      _right.brake();
      return;
    }

    _leftPwm = rampToward(_leftPwm, 0, MAX_RAMP_STEP);
    _rightPwm = rampToward(_rightPwm, 0, MAX_RAMP_STEP);
    _left.setPwm(_leftPwm);
    _right.setPwm(_rightPwm);
    return;
  }

  if (_battery.lowBattery()) {
    softStop();
    return;
  }

  int targetLeft = _targetLeft;
  int targetRight = _targetRight;

  const unsigned long age = now - _lastCmdMs;
  if (age > WATCHDOG_MS) {
    targetLeft = 0;
    targetRight = 0;
  }
  if (age > WATCHDOG_STOP_MS) {
    softStop();
    return;
  }

  if (now < _brakeUntilMs) {
    _left.brake();
    _right.brake();
    return;
  }

  if ((targetLeft * _leftPwm < 0) || (targetRight * _rightPwm < 0)) {
    _left.brake();
    _right.brake();
    _leftPwm = 0;
    _rightPwm = 0;
    _brakeUntilMs = now + REVERSE_BRAKE_MS;
    return;
  }

  _leftPwm = rampToward(_leftPwm, targetLeft, MAX_RAMP_STEP);
  _rightPwm = rampToward(_rightPwm, targetRight, MAX_RAMP_STEP);

  _left.setPwm(_leftPwm);
  _right.setPwm(_rightPwm);
}

uint16_t QCar::statusFlags() const {
  uint16_t value = 0;
  if (_mode == ModeHardStop || _mode == ModeFault) value |= (1u << 0);
  if (isLowBattery()) value |= (1u << 1);
  if (_sonar.hasEcho()) value |= (1u << 4);
  if (_lineLost) value |= (1u << 5);
  if (isCharging()) value |= (1u << 7);
  if (!hasBattery()) value |= (1u << 8);
  return value;
}
