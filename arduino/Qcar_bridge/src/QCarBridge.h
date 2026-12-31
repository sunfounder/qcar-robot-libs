/**
 * @file QCarBridge.h
 * @brief App Lab Bridge adapter for QCar.
 *
 * The bridgeXxx functions are declared here and exposed to the sketch as
 * ordinary global functions. A sketch can call them directly, for example:
 *
 *   bridgeTurnLeft(50);
 *   bridgeForward(50);
 *   bridgeStop("");
 *
 * Timed convenience (blocks until the action finishes):
 *
 *   bridgeMoveFor(QCar::ActionTurnLeft, 50, 1000);
 *
 * State control:
 *
 *   bridgeSoftStop("");
 *   bridgeHardStop("");
 *   bridgeClearHardStop("");
 *   bridgeStartLineFollow(25);
 *   bridgeStopLineFollow("");
 *
 * Minimum movement (deadband):
 *
 *   bridgeForwardMin();
 *   bridgeBackwardMin();
 *   bridgeSetMinMovePwm(70);
 *   int pwm = bridgeMinMovePwm();
 *
 * Grayscale line calibration:
 *
 *   bridgeCalibrateLineSensor(whiteValue, blackValue);
 *   int level = bridgeLineDetectLevel();
 *
 * Their implementations, Bridge registration and telemetry stay hidden in
 * QCarBridge.cpp.
 */

#ifndef QCAR_BRIDGE_H
#define QCAR_BRIDGE_H

#include <Arduino.h>
#include <Arduino_RouterBridge.h>
#include <QCar.h>

class QCarBridge {
public:
  static void begin();
  static void update();
};

// Public Bridge interface exposed to sketch.ino.
int bridgePing(int seq);
int bridgeGetMode();
int bridgeSetDriveMode(int mode);
int bridgeForward(int power);
int bridgeBackward(int power);
int bridgeTurnLeft(int power);
int bridgeTurnRight(int power);
int bridgeForwardMin();
int bridgeBackwardMin();
int bridgeSetMinMovePwm(int pwm);
int bridgeMinMovePwm();
int bridgeReleaseMotors();
int bridgeStatusFlags();
int bridgeReadDistanceCm();
int bridgeBatteryMillivolts();
bool bridgeIsCharging();
bool bridgeIsLowBattery();
bool bridgeHasBattery();
int bridgeReadGrayscaleLeft();
int bridgeReadGrayscaleMiddle();
int bridgeReadGrayscaleRight();
bool bridgeIsLineLost();
bool bridgeIsLineFollowing();
int bridgeLineDetectLevel();
bool bridgeDetectsDarkLine();
int bridgePanAngle();
int bridgeTiltAngle();
int bridgeLeftPower();
int bridgeRightPower();
int bridgeLeftMotorOutput();
int bridgeRightMotorOutput();
int bridgeStop(String dummy);
int bridgeSoftStop(String dummy);
int bridgeHardStop(String dummy);
int bridgeClearHardStop(String dummy);
int bridgeClearFault(String dummy);
bool bridgeMoveFor(QCar::Action action, int power, unsigned long duration_ms);
int bridgeStartLineFollow(int power);
int bridgeStopLineFollow(String dummy);
int bridgeCalibrateLineSensor(int white_value, int black_value);

int bridgeSetPan(int angle_deg);
int bridgeSetTilt(int angle_deg);
int bridgeSetGimbal(int pan_deg, int tilt_deg);
int bridgeCenterGimbal();

#endif // QCAR_BRIDGE_H
