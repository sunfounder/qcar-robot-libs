/*
 * Qcar grayscale line-follow example.
 *
 * Replace 900 and 80 with measured white and black averages. Put the car on
 * the line before starting the app. It follows at 25% and soft-stops when the
 * line is lost or an obstacle is within 150 mm.
 */

#include <QCarBridge.h>

static bool g_reported_lost = false;

void setup() {
  Serial.begin(115200);
  QCarBridge::begin();

  // Replace with measured white and black readings.
  bridgeCalibrateLineSensor(900, 80);

  bridgeSetDriveMode(QCar::ModeManual);
  bridgeStartLineFollow(25);
}

void loop() {
  QCarBridge::update();

  if (!g_reported_lost && bridgeIsLineLost()) {
    g_reported_lost = true;
    Serial.println("line_lost");
  }

  delay(10);
}
