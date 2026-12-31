/*
 * Qcar simple movement example.
 *
 * Lift the wheels for the first run. The blocking bridgeMoveFor() helper runs
 * each action, keeps the watchdog fed and stops afterwards.
 */

#include <QCarBridge.h>

void setup() {
  QCarBridge::begin();

  bridgeMoveFor(QCar::ActionForward, 30, 800);
  bridgeMoveFor(QCar::ActionBackward, 30, 800);
  bridgeMoveFor(QCar::ActionTurnLeft, 30, 500);
  bridgeMoveFor(QCar::ActionTurnRight, 30, 500);

  bridgeSoftStop("");
}

void loop() {
  QCarBridge::update();
  delay(10);
}
