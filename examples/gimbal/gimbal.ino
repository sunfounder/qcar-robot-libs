/*
 * Qcar gimbal example.
 *
 * Moves the pan/tilt servos only. Angles are 0..180 degrees.
 */

#include <QCarBridge.h>

void setup() {
  Serial.begin(115200);
  QCarBridge::begin();

  Serial.println("gimbal: pan left");
  bridgeSetPan(45);
  delay(700);

  Serial.println("gimbal: pan right");
  bridgeSetPan(135);
  delay(700);

  Serial.println("gimbal: tilt down");
  bridgeSetTilt(45);
  delay(700);

  Serial.println("gimbal: tilt up");
  bridgeSetTilt(135);
  delay(700);

  Serial.println("gimbal: combined position");
  bridgeSetGimbal(60, 120);
  delay(700);

  Serial.println("gimbal: center");
  bridgeCenterGimbal();
  Serial.print("pan=");
  Serial.print(bridgePanAngle());
  Serial.print(" tilt=");
  Serial.println(bridgeTiltAngle());
}

void loop() {
  QCarBridge::update();
  delay(10);
}
