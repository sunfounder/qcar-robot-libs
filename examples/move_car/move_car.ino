/*
 * Qcar simple movement example.
 *
 * Lift the wheels for the first run. The blocking bridgeMoveFor() helper runs
 * each action, keeps the watchdog fed and stops afterwards.
 */

#include <QCarBridge.h>

void setup() {
  Serial.begin(115200);
  QCarBridge::begin();

  // bridgeMoveFor() accepts ActionForward/Backward/TurnLeft/TurnRight.
  Serial.println("move_car: forward");
  bridgeMoveFor(QCar::ActionForward, 30, 800);

  Serial.println("move_car: backward");
  bridgeMoveFor(QCar::ActionBackward, 30, 800);

  Serial.println("move_car: turn left");
  bridgeMoveFor(QCar::ActionTurnLeft, 30, 500);

  Serial.println("move_car: turn right");
  bridgeMoveFor(QCar::ActionTurnRight, 30, 500);

  bridgeSoftStop("");
  Serial.println("move_car: done");
}

void loop() {
  QCarBridge::update();
  delay(10);
}
