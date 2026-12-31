/**
 * @file QCarBridge.cpp
 * @brief Bridge adapter implementation for QCar.
 */

#include "QCarBridge.h"
#include <stdio.h>

namespace {
QCar g_car;
unsigned long g_lastTelemetryMs = 0;
unsigned long g_sequence = 0;

// Bridge callbacks need an argument; expose no-argument sketch helpers below.
int bridgeForwardMinCommand(String dummy) {
  (void)dummy;
  return g_car.forwardMin();
}

int bridgeBackwardMinCommand(String dummy) {
  (void)dummy;
  return g_car.backwardMin();
}

int bridgeMinMovePwmCommand(String dummy) {
  (void)dummy;
  return g_car.minMovePwm();
}

int bridgeReleaseMotorsCommand(String dummy) {
  (void)dummy;
  g_car.releaseMotors();
  return 0;
}
} // namespace

// Public command wrappers. Keep these signatures stable: other code calls
// them directly, and Bridge.provide() registers them as MCU callbacks.
int bridgePing(int seq) {
  return seq;
}

int bridgeGetMode() {
  return (int)g_car.currentMode();
}

int bridgeSetDriveMode(int mode) {
  return g_car.setDriveMode(mode);
}

int bridgeForward(int power) {
  return g_car.forward(power);
}

int bridgeBackward(int power) {
  return g_car.backward(power);
}

int bridgeTurnLeft(int power) {
  return g_car.turnLeft(power);
}

int bridgeTurnRight(int power) {
  return g_car.turnRight(power);
}

int bridgeForwardMin() {
  return g_car.forwardMin();
}

int bridgeBackwardMin() {
  return g_car.backwardMin();
}

int bridgeSetMinMovePwm(int pwm) {
  g_car.setMinMovePwm(pwm);
  return 0;
}

int bridgeMinMovePwm() {
  return g_car.minMovePwm();
}

int bridgeReleaseMotors() {
  g_car.releaseMotors();
  return 0;
}

int bridgeStatusFlags() {
  return (int)g_car.statusFlags();
}

int bridgeReadDistanceCm() {
  return g_car.readDistanceCm();
}

int bridgeBatteryMillivolts() {
  return g_car.batteryMillivolts();
}

bool bridgeIsCharging() {
  return g_car.isCharging();
}

bool bridgeIsLowBattery() {
  return g_car.isLowBattery();
}

bool bridgeHasBattery() {
  return g_car.hasBattery();
}

int bridgeReadGrayscaleLeft() {
  return g_car.readGrayscaleLeft();
}

int bridgeReadGrayscaleMiddle() {
  return g_car.readGrayscaleMiddle();
}

int bridgeReadGrayscaleRight() {
  return g_car.readGrayscaleRight();
}

bool bridgeIsLineLost() {
  return g_car.isLineLost();
}

bool bridgeIsLineFollowing() {
  return g_car.isLineFollowing();
}

int bridgeLineDetectLevel() {
  return g_car.lineDetectLevel();
}

bool bridgeDetectsDarkLine() {
  return g_car.detectsDarkLine();
}

int bridgePanAngle() {
  return g_car.panAngle();
}

int bridgeTiltAngle() {
  return g_car.tiltAngle();
}

int bridgeLeftPower() {
  return g_car.leftPower();
}

int bridgeRightPower() {
  return g_car.rightPower();
}

int bridgeLeftMotorOutput() {
  return g_car.leftMotorOutput();
}

int bridgeRightMotorOutput() {
  return g_car.rightMotorOutput();
}

int bridgeStop(String dummy) {
  (void)dummy;
  g_car.softStop();
  return 0;
}

int bridgeSoftStop(String dummy) {
  (void)dummy;
  g_car.softStop();
  return 0;
}

int bridgeHardStop(String dummy) {
  (void)dummy;
  g_car.hardStop();
  return 0;
}

int bridgeClearHardStop(String dummy) {
  (void)dummy;
  g_car.clearHardStop();
  return 0;
}

int bridgeClearFault(String dummy) {
  (void)dummy;
  g_car.clearFault();
  return 0;
}

bool bridgeMoveFor(QCar::Action action, int power, unsigned long duration_ms) {
  return g_car.moveFor(action, power, duration_ms);
}

int bridgeStartLineFollow(int power) {
  return g_car.startLineFollow(power) ? 0 : -2;
}

int bridgeStopLineFollow(String dummy) {
  (void)dummy;
  g_car.stopLineFollow();
  return 0;
}

int bridgeCalibrateLineSensor(int white_value, int black_value) {
  g_car.calibrateLineSensor(white_value, black_value);
  return 0;
}

int bridgeSetPan(int angle_deg) {
  g_car.setPan(angle_deg);
  return 0;
}

int bridgeSetTilt(int angle_deg) {
  g_car.setTilt(angle_deg);
  return 0;
}

int bridgeSetGimbal(int pan_deg, int tilt_deg) {
  g_car.setGimbal(pan_deg, tilt_deg);
  return 0;
}

int bridgeCenterGimbal() {
  g_car.centerGimbal();
  return 0;
}

// seq,uptime_ms,left_pwm,right_pwm,dist_cm,g0,g1,g2,
// yaw_ddeg,roll_ddeg,pitch_ddeg,vbat_mv,mode,flags
static void sendTelemetry() {
  char buf[160];
  snprintf(
      buf, sizeof(buf),
      "%lu,%lu,%d,%d,%d,%d,%d,%d,0,0,0,%d,%u,%u",
      g_sequence++,
      (unsigned long)millis(),
      g_car.leftMotorOutput(),
      g_car.rightMotorOutput(),
      g_car.readDistanceCm(),
      g_car.readGrayscaleLeft(),
      g_car.readGrayscaleMiddle(),
      g_car.readGrayscaleRight(),
      g_car.batteryMillivolts(),
      (unsigned)g_car.currentMode(),
      (unsigned)g_car.statusFlags());

  Bridge.notify("qcar_telemetry", String(buf));
}

void QCarBridge::begin() {
  g_car.begin();

  Bridge.begin();
  Bridge.provide("ping", bridgePing);
  Bridge.provide("set_mode", bridgeSetDriveMode);
  Bridge.provide("forward", bridgeForward);
  Bridge.provide("backward", bridgeBackward);
  Bridge.provide("turn_left", bridgeTurnLeft);
  Bridge.provide("turn_right", bridgeTurnRight);
  Bridge.provide("forward_min", bridgeForwardMinCommand);
  Bridge.provide("backward_min", bridgeBackwardMinCommand);
  Bridge.provide("set_min_move_pwm", bridgeSetMinMovePwm);
  Bridge.provide("min_move_pwm", bridgeMinMovePwmCommand);
  Bridge.provide("release_motors", bridgeReleaseMotorsCommand);
  Bridge.provide("stop", bridgeStop);
  Bridge.provide("soft_stop", bridgeSoftStop);
  Bridge.provide("hard_stop", bridgeHardStop);
  Bridge.provide("clear_hard_stop", bridgeClearHardStop);
  Bridge.provide("clear_fault", bridgeClearFault);
  Bridge.provide("start_line_follow", bridgeStartLineFollow);
  Bridge.provide("stop_line_follow", bridgeStopLineFollow);
  Bridge.provide("calibrate_line_sensor", bridgeCalibrateLineSensor);
  Bridge.provide("set_pan", bridgeSetPan);
  Bridge.provide("set_tilt", bridgeSetTilt);
  Bridge.provide("set_gimbal", bridgeSetGimbal);

  g_lastTelemetryMs = millis();
}

void QCarBridge::update() {
  g_car.update();

  const unsigned long now = millis();
  if (now - g_lastTelemetryMs >= 100) {
    g_lastTelemetryMs = now;
    sendTelemetry();
  }
}
