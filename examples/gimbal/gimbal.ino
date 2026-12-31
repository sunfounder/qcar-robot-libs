/*
 * Qcar gimbal example.
 *
 * Moves the pan/tilt servos only. Angles are 0..180 degrees.
 */

#include <QCarBridge.h>

void setup() {
  QCarBridge::begin();

  bridgeSetPan(45);
  delay(700);
  bridgeSetPan(135);
  delay(700);
  bridgeSetTilt(45);
  delay(700);
  bridgeSetTilt(135);
  delay(700);
  bridgeSetGimbal(60, 120);
  delay(700);
  bridgeCenterGimbal();
}

void loop() {
  QCarBridge::update();
  delay(10);
}
