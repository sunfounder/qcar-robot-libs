/**
 * @file RobotShield.cpp
 * @brief Low-level direct-IO drivers for the Robot Shield V1.0.
 */

#include "RobotShield.h"

namespace RobotShield {

namespace {

void motorPinLow(int pin) {
  pinMode(pin, OUTPUT);
  digitalWrite(pin, LOW);
}

void motorPinHigh(int pin) {
  pinMode(pin, OUTPUT);
  digitalWrite(pin, HIGH);
}

} // namespace

// ---------------------------------------------------------------------------
// Motor
// ---------------------------------------------------------------------------
Motor::Motor(uint8_t pin_a, uint8_t pin_b)
    : _pin_a(pin_a), _pin_b(pin_b) {}

void Motor::begin() {
  pinMode(_pin_a, OUTPUT);
  pinMode(_pin_b, OUTPUT);
  setPwm(0);
}

void Motor::setPower(int16_t power) {
  if (power < -100) power = -100;
  if (power > 100) power = 100;

  const int magnitude = (abs((int)power) * PWM_MAX + 50) / 100;
  setPwm(power < 0 ? -magnitude : magnitude);
}

void Motor::setPwm(int16_t pwm) {
  if (pwm < -PWM_MAX) pwm = -PWM_MAX;
  if (pwm > PWM_MAX) pwm = PWM_MAX;

  _pwm = pwm;
  writePwm(_inverted ? -pwm : pwm);
}

void Motor::writePwm(int16_t pwm) {
  // On Zephyr, digitalWrite() does not detach a pin that analogWrite() left
  // on the PWM peripheral. Re-select GPIO mode before every LOW/HIGH write.
  if (pwm > 0) {
    pinMode(_pin_a, OUTPUT);
    analogWrite(_pin_a, (uint8_t)pwm);
    motorPinLow(_pin_b);
  } else if (pwm < 0) {
    motorPinLow(_pin_a);
    pinMode(_pin_b, OUTPUT);
    analogWrite(_pin_b, (uint8_t)(-pwm));
  } else {
    motorPinLow(_pin_a);
    motorPinLow(_pin_b);
  }
}

void Motor::brake() {
  motorPinHigh(_pin_a);
  motorPinHigh(_pin_b);
  _pwm = 0;
}

void Motor::coast() {
  setPwm(0);
}

void Motor::setInverted(bool inverted) {
  _inverted = inverted;
  writePwm(_inverted ? -_pwm : _pwm);
}

// ---------------------------------------------------------------------------
// Servo
// ---------------------------------------------------------------------------
Servo::Servo(uint8_t signal_pin) : _signal_pin(signal_pin) {}

void Servo::begin() {
  _attached = (_servo.attach(_signal_pin) != INVALID_SERVO);
  if (_attached) {
    _servo.write(_angle);
  }
}

void Servo::setAngle(int angle_deg) {
  if (angle_deg < 0) angle_deg = 0;
  if (angle_deg > 180) angle_deg = 180;

  _angle = angle_deg;
  if (_attached) {
    _servo.write(_angle);
  }
}

void Servo::detach() {
  if (!_attached) return;
  _servo.detach();
  _attached = false;
}

// ---------------------------------------------------------------------------
// Battery
// ---------------------------------------------------------------------------
Battery::Battery(uint8_t adc_pin, uint8_t charge_pin)
    : _adc_pin(adc_pin), _charge_pin(charge_pin) {}

void Battery::begin() {
  pinMode(_adc_pin, INPUT);
  pinMode(_charge_pin, INPUT);
  update();
}

void Battery::update() {
  const long raw = analogRead(_adc_pin);
  long mv = (raw * 3300L * 3L) / 1023L;
  if (mv < 0) mv = 0;
  if (mv > 12000) mv = 12000;
  _millivolts = (int)mv;

  _charging = (digitalRead(_charge_pin) == HIGH);
  _no_battery = (_millivolts < NO_BATTERY_MV);
  _low_battery = (!_no_battery && _millivolts < LOW_BATTERY_MV);
}

// ---------------------------------------------------------------------------
// Grayscale
// ---------------------------------------------------------------------------
Grayscale::Grayscale(uint8_t left_pin, uint8_t middle_pin, uint8_t right_pin)
    : _left_pin(left_pin),
      _middle_pin(middle_pin),
      _right_pin(right_pin) {}

void Grayscale::begin() {
  pinMode(_left_pin, INPUT);
  pinMode(_middle_pin, INPUT);
  pinMode(_right_pin, INPUT);
  update();
}

void Grayscale::update() {
  _left = analogRead(_left_pin);
  _middle = analogRead(_middle_pin);
  _right = analogRead(_right_pin);
}

// ---------------------------------------------------------------------------
// Ultrasonic (HC-SR04)
// ---------------------------------------------------------------------------
Ultrasonic* Ultrasonic::_instance = nullptr;

Ultrasonic::Ultrasonic(uint8_t trig_pin, uint8_t echo_pin)
    : _trig_pin(trig_pin), _echo_pin(echo_pin) {}

void Ultrasonic::begin() {
  _instance = this;

  pinMode(_trig_pin, OUTPUT);
  digitalWrite(_trig_pin, LOW);
  pinMode(_echo_pin, INPUT);
  attachInterrupt(digitalPinToInterrupt(_echo_pin), onEchoIsr, CHANGE);

  _state = StateIdle;
  _centimeters = -1;
  _has_echo = false;
  _last_trigger_ms = 0;
  _rise_seen = false;
  _done = false;
}

void Ultrasonic::onEchoIsr() {
  Ultrasonic* self = _instance;
  if (self == nullptr) return;

  const unsigned long now = micros();
  if (digitalRead(self->_echo_pin) == HIGH) {
    self->_rise_us = now;
    self->_rise_seen = true;
  } else if (self->_rise_seen) {
    self->_fall_us = now;
    self->_done = true;
  }
}

void Ultrasonic::update() {
  const unsigned long now_ms = millis();

  if (_state == StateIdle) {
    if (now_ms - _last_trigger_ms < 50) return;
    _last_trigger_ms = now_ms;

    noInterrupts();
    _done = false;
    _rise_seen = false;
    _rise_us = 0;
    _fall_us = 0;
    interrupts();

    digitalWrite(_trig_pin, LOW);
    delayMicroseconds(2);
    digitalWrite(_trig_pin, HIGH);
    delayMicroseconds(10);
    digitalWrite(_trig_pin, LOW);

    _start_us = micros();
    _state = StateWaiting;
    return;
  }

  bool done;
  unsigned long rise_us;
  unsigned long fall_us;
  noInterrupts();
  done = _done;
  rise_us = _rise_us;
  fall_us = _fall_us;
  if (done) _done = false;
  interrupts();

  if (done) {
    const unsigned long duration = fall_us - rise_us;
    if (duration > 0 && duration < 30000UL) {
      _centimeters = (int)(duration / 58.0f);
      _has_echo = true;
    } else {
      _centimeters = -1;
      _has_echo = false;
    }
    _state = StateIdle;
  } else if (micros() - _start_us > 30000UL) {
    _centimeters = -1;
    _has_echo = false;
    _state = StateIdle;
  }
}

} // namespace RobotShield
