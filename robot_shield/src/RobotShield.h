/**
 * @file RobotShield.h
 * @brief Low-level direct-IO drivers for the Robot Shield V1.0.
 *
 * These classes only know about hardware: an H-bridge motor channel, a servo
 * output, grayscale probes, the battery/charging inputs and an HC-SR04
 * ultrasonic sensor. They do not know about Qcar motion, line-follow logic,
 * differential mixing, ramps or Bridge RPC.
 */

#ifndef ROBOT_SHIELD_H
#define ROBOT_SHIELD_H

#include <Arduino.h>
#include <Arduino_HardwareServo.h>

namespace RobotShield {

namespace Board {
// Fixed motor and battery pins from Robot Shield V1.0 section 5.4 / 5.3.
constexpr uint8_t MOTOR0_IN1 = 2;
constexpr uint8_t MOTOR0_IN2 = 3;
constexpr uint8_t MOTOR1_IN1 = 5;
constexpr uint8_t MOTOR1_IN2 = 6;
constexpr uint8_t BATTERY_ADC = A4;
constexpr uint8_t CHARGE_STATUS = A5;
} // namespace Board

class Motor {
public:
  static constexpr int16_t PWM_MAX = 255;

  Motor(uint8_t pin_a, uint8_t pin_b);

  void begin();

  /** Raw PWM command, -255..255. Zero is coast. */
  void setPwm(int16_t pwm);

  /** Percentage command, -100..100. Zero is coast. */
  void setPower(int16_t power);

  /** Active brake: both H-bridge inputs HIGH. */
  void brake();

  /** High-impedance stop: both H-bridge inputs LOW. */
  void coast();

  /** Invert the direction in software for mirrored wiring. */
  void setInverted(bool inverted);
  bool inverted() const { return _inverted; }

  int16_t pwm() const { return _pwm; }
  const char* id() const { return _id; }
  Motor& id(const char* value) { _id = value; return *this; }

private:
  const char* _id = "";
  uint8_t _pin_a;
  uint8_t _pin_b;
  bool _inverted = false;
  int16_t _pwm = 0;

  void writePwm(int16_t pwm);
};

class Servo {
public:
  explicit Servo(uint8_t signal_pin);

  /** Attach hardware PWM and move to the 90-degree centre. */
  void begin();

  /** Set the servo angle in degrees, 0..180. */
  void setAngle(int angle_deg);

  int angle() const { return _angle; }
  bool attached() const { return _attached; }
  void detach();

private:
  HardwareServo _servo;
  uint8_t _signal_pin;
  int _angle = 90;
  bool _attached = false;
};

class Battery {
public:
  static constexpr int NO_BATTERY_MV = 5500;
  static constexpr int LOW_BATTERY_MV = 6800;

  Battery(uint8_t adc_pin = Board::BATTERY_ADC,
          uint8_t charge_pin = Board::CHARGE_STATUS);

  void begin();
  void update();

  int millivolts() const { return _millivolts; }
  bool charging() const { return _charging; }
  bool hasBattery() const { return !_no_battery; }
  bool lowBattery() const { return _low_battery; }

private:
  uint8_t _adc_pin;
  uint8_t _charge_pin;
  int _millivolts = 0;
  bool _charging = false;
  bool _no_battery = true;
  bool _low_battery = false;
};

class Grayscale {
public:
  Grayscale(uint8_t left_pin = A0,
            uint8_t middle_pin = A2,
            uint8_t right_pin = A3);

  void begin();
  void update();

  /** Raw analog readings, 0..1023. Low usually means a dark line. */
  int left() const { return _left; }
  int middle() const { return _middle; }
  int right() const { return _right; }

private:
  uint8_t _left_pin;
  uint8_t _middle_pin;
  uint8_t _right_pin;
  int _left = 0;
  int _middle = 0;
  int _right = 0;
};

class Ultrasonic {
public:
  Ultrasonic(uint8_t trig_pin, uint8_t echo_pin);
  Ultrasonic(const Ultrasonic&) = delete;
  Ultrasonic& operator=(const Ultrasonic&) = delete;

  void begin();
  void update();

  /** Last measured distance in cm, or -1 when no echo was received. */
  int centimeters() const { return _centimeters; }
  bool hasEcho() const { return _has_echo; }

private:
  enum State : uint8_t { StateIdle = 0, StateWaiting = 1 };

  static void onEchoIsr();
  static Ultrasonic* _instance;

  uint8_t _trig_pin;
  uint8_t _echo_pin;

  State _state = StateIdle;
  int _centimeters = -1;
  bool _has_echo = false;
  unsigned long _last_trigger_ms = 0;
  unsigned long _start_us = 0;

  volatile unsigned long _rise_us = 0;
  volatile unsigned long _fall_us = 0;
  volatile bool _rise_seen = false;
  volatile bool _done = false;
};

} // namespace RobotShield

#endif // ROBOT_SHIELD_H
