/*
 * Qcar - 4WD differential drive on Arduino UNO Q + Robot Shield
 *
 * Hardware
 *   MOTOR0 (left pair)  : D2 / D3
 *   MOTOR1 (right pair) : D5 / D6
 *   Pan servo           : D9
 *   Tilt servo          : D10
 *   Ultrasonic TRIG     : D11
 *   Ultrasonic ECHO     : D12   (HC-SR04 echo is 5 V; never use D3)
 *   Grayscale L / M / R : A0 / A2 / A3
 *   Battery voltage     : A4    (Robot Shield: Vbat / 3)
 *   Charge status       : A5    (HIGH = charging)
 *   WS2812 LED data     : D7    (PB2, 8 LEDs, 5V)
 *
 * The Linux side talks to this sketch through the App Lab Bridge.
 * Real-time work (ramp, watchdog, sensor sampling) stays here.
 */

#include <Arduino_RouterBridge.h>
#include <Arduino_HardwareServo.h>
#include <zephyr/drivers/gpio.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

// ---------------------------------------------------------------------------
// Pins
// ---------------------------------------------------------------------------
static const int PIN_M0_IN1 = 2;
static const int PIN_M0_IN2 = 3;
static const int PIN_M1_IN1 = 5;
static const int PIN_M1_IN2 = 6;

static const int PIN_PAN_SERVO = 9;
static const int PIN_TILT_SERVO = 10;

static const int PIN_SONAR_TRIG = 11;
static const int PIN_SONAR_ECHO = 12;

static const int PIN_GRAY_L = A0;
static const int PIN_GRAY_M = A2;
static const int PIN_GRAY_R = A3;

static const int PIN_BATTERY = A4;
static const int PIN_CHARGE = A5;

// WS2812B / SK6812 strip: 16 LEDs, 5 V, data on D7 (PB2).
static const int PIN_LED_DATA = 7;
static const int LED_COUNT = 16;
static const int LED_GPIO_PIN = 2;  // D7 = PB2
// Constant colour shown as soon as the sketch boots.
static const int LED_BOOT_R = 255;
static const int LED_BOOT_G = 0;
static const int LED_BOOT_B = 0;
static const int LED_BOOT_BRIGHTNESS = 30;
#define LED_GPIO_NODE DT_NODELABEL(gpiob)
#define LED_GPIO_BASE DT_REG_ADDR(LED_GPIO_NODE)
#define LED_BSRR (*(volatile uint32_t *)(LED_GPIO_BASE + 0x18))
#define LED_HIGH() (LED_BSRR = (1u << LED_GPIO_PIN))
#define LED_LOW() (LED_BSRR = (1u << (LED_GPIO_PIN + 16)))

static const struct device *g_ledDev = DEVICE_DT_GET(LED_GPIO_NODE);
static uint8_t g_ledBuf[LED_COUNT][3];  // GRB order
static volatile bool g_ledBlink = false;
static bool g_ledBlinkOn = false;
static unsigned long g_ledLastBlinkMs = 0;
static unsigned long g_ledBlinkPeriodMs = 250;
static int g_ledR = 0;
static int g_ledG = 0;
static int g_ledB = 0;
static int g_ledBrightness = 0;

// Link liveness for the strip. Python sends set_twist at 20 Hz, so a stale
// command means the app is gone. App Lab's Stop kills the container and the
// Python side never reaches its shutdown path, so without this the strip keeps
// the last colour forever after `app stop`.
static const unsigned long LED_LINK_LOST_MS = 1500;  // app was here, now gone
static const unsigned long LED_BOOT_OFF_MS = 5000;   // MCU boot, no app yet
static bool g_ledLit = false;

// ---------------------------------------------------------------------------
// Tuning
// ---------------------------------------------------------------------------
static const int PWM_MAX = 255;
static const int PWM_DEADBAND = 70;       // TT motor needs ~27 % to start
static const int MAX_RAMP_STEP = 8;       // per 10 ms tick
static const int MAX_WHEEL_MM_S = 600;
static const int MAX_YAW_MRAD_S = 2500;
static const int TRACK_WIDTH_MM = 150;
static const int REVERSE_BRAKE_MS = 60;

static const unsigned long WATCHDOG_MS = 300;
static const unsigned long HARD_STOP_MS = 1000;

static const int ADC_MAX = 1023;
static const int NO_BATTERY_MV = 5500;    // USB-only reads about 5000 mV
static const int LOW_BATTERY_MV = 6800;

static const bool LEFT_INVERT = false;
static const bool RIGHT_INVERT = true;   // right-side motor leads are reversed on this build

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
enum Mode : uint8_t {
  MODE_IDLE = 0,
  MODE_MANUAL = 1,
  MODE_ESTOP = 2,
  MODE_FAULT = 3,
};

static volatile uint8_t g_mode = MODE_IDLE;
static volatile int g_targetV = 0;        // mm/s, forward positive
static volatile int g_targetW = 0;        // mrad/s, CCW / left positive
static volatile bool g_directPwm = false;
static volatile int g_directLeft = 0;
static volatile int g_directRight = 0;
static volatile unsigned long g_lastCmdMs = 0;

static int g_leftPwm = 0;
static int g_rightPwm = 0;
static unsigned long g_brakeUntilMs = 0;
static volatile bool g_holdBrake = false;
static volatile bool g_autoGuard = false;
static volatile int g_autoGuardMm = 300;
static volatile bool g_autoBlocked = false;
static int g_autoGuardHits = 0;

static unsigned long g_lastControlMs = 0;
static unsigned long g_lastTelemetryMs = 0;
static unsigned long g_lastServoMs = 0;
static unsigned long g_seq = 0;

static HardwareServo g_panServo;
static HardwareServo g_tiltServo;
static int g_panAngle = 90;
static int g_tiltAngle = 90;
static volatile int g_panTarget = 90;
static volatile int g_tiltTarget = 90;

static int g_sonarCm = -1;
static int g_gray[3] = {0, 0, 0};
static int g_vbatMv = 0;
static bool g_charging = false;
static bool g_noBattery = false;
static bool g_lowBattery = false;

enum SonarState : uint8_t {
  SONAR_IDLE = 0,
  SONAR_WAIT,
};

static SonarState g_sonarState = SONAR_IDLE;
static unsigned long g_sonarTriggerMs = 0;
static unsigned long g_sonarStartUs = 0;
static volatile unsigned long g_sonarRiseUs = 0;
static volatile unsigned long g_sonarFallUs = 0;
static volatile bool g_sonarDone = false;
static volatile bool g_sonarRiseSeen = false;

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------
static int clampInt(int value, int lo, int hi) {
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

static float clampFloat(float value, float lo, float hi) {
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

static int rampToward(int current, int target, int step) {
  if (target > current) {
    int next = current + step;
    return (next > target) ? target : next;
  }
  if (target < current) {
    int next = current - step;
    return (next < target) ? target : next;
  }
  return current;
}

// ---------------------------------------------------------------------------
// WS2812B / SK6812 strip (D7 / PB2)
// ---------------------------------------------------------------------------
// Zephyr has no WS2812 driver on the UNO Q core yet. This is a small
// cycle-counted bit-bang driver; interrupts are masked only for the ~240 us
// needed to shift out eight RGB LEDs.
static inline void ledDelayCycles(uint32_t cycles) __attribute__((always_inline));
static inline void ledDelayCycles(uint32_t cycles) {
  while (cycles--) {
    __asm__ __volatile__("nop");
  }
}

static void ledInit() {
  // Make sure D7 is muxed as a plain GPIO before touching the BSRR register.
  // gpio_pin_configure() alone does not always undo a PWM pinmux on this core.
  pinMode(PIN_LED_DATA, OUTPUT);
  gpio_pin_configure(g_ledDev, LED_GPIO_PIN, GPIO_OUTPUT_INACTIVE);
  LED_LOW();
  memset(g_ledBuf, 0, sizeof(g_ledBuf));
}

static void ledShow() {
  noInterrupts();
  for (int led = 0; led < LED_COUNT; led++) {
    for (int channel = 0; channel < 3; channel++) {
      uint8_t value = g_ledBuf[led][channel];
      for (int bit = 7; bit >= 0; bit--) {
        bool one = (value & (1u << bit)) != 0;
        LED_HIGH();
        ledDelayCycles(one ? 30 : 12);
        LED_LOW();
        ledDelayCycles(one ? 15 : 33);
      }
    }
  }
  interrupts();
  LED_LOW();
  delayMicroseconds(80);
}

static void ledFill(int r, int g, int b, int brightness) {
  brightness = clampInt(brightness, 0, 100);
  r = clampInt(r, 0, 255);
  g = clampInt(g, 0, 255);
  b = clampInt(b, 0, 255);
  uint8_t rr = (uint8_t)((r * brightness) / 100);
  uint8_t gg = (uint8_t)((g * brightness) / 100);
  uint8_t bb = (uint8_t)((b * brightness) / 100);
  for (int i = 0; i < LED_COUNT; i++) {
    g_ledBuf[i][0] = gg;
    g_ledBuf[i][1] = rr;
    g_ledBuf[i][2] = bb;
  }
  ledShow();
}

int setLeds(int r, int g, int b, int brightness) {
  g_ledBlink = false;
  ledFill(r, g, b, brightness);
  g_ledLit = (r || g || b) && brightness > 0;
  return 0;
}

int setLedBlink(int r, int g, int b, int brightness, int periodMs) {
  g_ledR = clampInt(r, 0, 255);
  g_ledG = clampInt(g, 0, 255);
  g_ledB = clampInt(b, 0, 255);
  g_ledBrightness = clampInt(brightness, 0, 100);
  g_ledBlinkPeriodMs = (unsigned long)clampInt(periodMs, 100, 5000);
  g_ledBlinkOn = true;
  g_ledLastBlinkMs = millis();
  g_ledBlink = true;
  ledFill(g_ledR, g_ledG, g_ledB, g_ledBrightness);
  g_ledLit = (g_ledR || g_ledG || g_ledB) && g_ledBrightness > 0;
  return 0;
}

int ledsOff() {
  g_ledBlink = false;
  ledFill(0, 0, 0, 0);
  g_ledLit = false;
  return 0;
}

static void updateLeds(unsigned long now) {
  // Blank the strip when the 20 Hz heartbeat stops: the app was killed, or the
  // MCU booted without one. Python's shutdown hook only covers a clean exit.
  if (g_ledLit) {
    unsigned long limit = g_lastCmdMs ? LED_LINK_LOST_MS : LED_BOOT_OFF_MS;
    if (now - g_lastCmdMs > limit) {
      g_ledBlink = false;
      ledFill(0, 0, 0, 0);
      g_ledLit = false;
      return;
    }
  }

  if (!g_ledBlink) return;
  if (now - g_ledLastBlinkMs < g_ledBlinkPeriodMs) return;
  g_ledLastBlinkMs = now;
  g_ledBlinkOn = !g_ledBlinkOn;
  if (g_ledBlinkOn) {
    ledFill(g_ledR, g_ledG, g_ledB, g_ledBrightness);
  } else {
    ledFill(0, 0, 0, 0);
  }
}

int ledTest() {
  g_ledBlink = false;
  g_ledLit = true;
  ledFill(255, 0, 0, 40);
  delay(350);
  ledFill(0, 255, 0, 40);
  delay(350);
  ledFill(0, 0, 255, 40);
  delay(350);
  ledFill(255, 255, 255, 60);
  delay(500);
  ledFill(0, 0, 0, 0);
  g_ledLit = false;
  return 0;
}

// ---------------------------------------------------------------------------
// Motor output
// ---------------------------------------------------------------------------
// On the Zephyr core, digitalWrite() only changes the GPIO output value. It
// does not detach a pin that is still driven by the PWM peripheral. Always
// call pinMode(OUTPUT) before using a motor pin as a plain GPIO, otherwise a
// previous analogWrite() duty keeps driving the H-bridge after "stop".
static void motorPinLow(int pin) {
  pinMode(pin, OUTPUT);   // detach the pin from the PWM peripheral
  digitalWrite(pin, LOW);
}

static void motorPinHigh(int pin) {
  pinMode(pin, OUTPUT);   // detach the pin from the PWM peripheral
  digitalWrite(pin, HIGH);
}

static void applyMotor(int in1, int in2, int pwm) {
  if (pwm > 0) {
    analogWrite(in1, pwm);
    motorPinLow(in2);
  } else if (pwm < 0) {
    motorPinLow(in1);
    analogWrite(in2, -pwm);
  } else {
    motorPinLow(in1);
    motorPinLow(in2);      // coast, with PWM detached
  }
}

static void applyLeft(int pwm) {
  applyMotor(PIN_M0_IN1, PIN_M0_IN2, LEFT_INVERT ? -pwm : pwm);
}

static void applyRight(int pwm) {
  applyMotor(PIN_M1_IN1, PIN_M1_IN2, RIGHT_INVERT ? -pwm : pwm);
}

static void coastMotors() {
  motorPinLow(PIN_M0_IN1);
  motorPinLow(PIN_M0_IN2);
  motorPinLow(PIN_M1_IN1);
  motorPinLow(PIN_M1_IN2);
}

static void brakeMotors() {
  motorPinHigh(PIN_M0_IN1);
  motorPinHigh(PIN_M0_IN2);
  motorPinHigh(PIN_M1_IN1);
  motorPinHigh(PIN_M1_IN2);
}

// ---------------------------------------------------------------------------
// Differential drive
// ---------------------------------------------------------------------------
static int speedToPwm(float v) {
  float u = clampFloat(v / (float)MAX_WHEEL_MM_S, -1.0f, 1.0f);
  if (fabsf(u) < 0.01f) return 0;

  float magnitude = (float)PWM_DEADBAND +
                    (float)(PWM_MAX - PWM_DEADBAND) * fabsf(u);
  int pwm = (int)(magnitude + 0.5f);
  return (u > 0.0f) ? pwm : -pwm;
}

static void computeWheelTargets(int v, int w, int &left, int &right) {
  float wRad = (float)w / 1000.0f;
  float halfTrack = (float)TRACK_WIDTH_MM * 0.5f;

  float vLeft = (float)v - wRad * halfTrack;
  float vRight = (float)v + wRad * halfTrack;

  float maxAbs = fmaxf(fabsf(vLeft), fabsf(vRight));
  if (maxAbs > (float)MAX_WHEEL_MM_S) {
    float scale = (float)MAX_WHEEL_MM_S / maxAbs;
    vLeft *= scale;
    vRight *= scale;
  }

  left = speedToPwm(vLeft);
  right = speedToPwm(vRight);
}

static void updateMotors(unsigned long now) {
  if (g_mode == MODE_ESTOP || g_mode == MODE_FAULT) {
    brakeMotors();
    g_leftPwm = 0;
    g_rightPwm = 0;
    return;
  }

  // Auto-mode safety guard. It lives on the MCU so a stalled Linux side
  // cannot drive into an obstacle. Only forward motion is guarded: an
  // in-place left/right turn must still be allowed even when the car is
  // stopped close to the obstacle.
  // g_sonarCm is centimetres, g_autoGuardMm is millimetres.
  int sonarMm = (g_sonarCm >= 0) ? g_sonarCm * 10 : -1;
  if (g_autoGuard) {
    if (g_targetV > 0) {
      if (sonarMm >= 0 && sonarMm <= g_autoGuardMm) {
        // The HC-SR04 occasionally reports a false short echo. Require a few
        // consecutive frames (3 x 10ms) before applying the brake.
        if (g_autoGuardHits < 3) g_autoGuardHits++;
        if (g_autoGuardHits >= 3) g_autoBlocked = true;
      } else {
        g_autoGuardHits = 0;
        if (sonarMm < 0 || sonarMm > g_autoGuardMm + 100) {
          g_autoBlocked = false;
        }
      }

      if (g_autoBlocked) {
        brakeMotors();
        g_leftPwm = 0;
        g_rightPwm = 0;
        return;
      }
    } else {
      g_autoGuardHits = 0;
      if (sonarMm < 0 || sonarMm > g_autoGuardMm + 100) {
        // Turning/reversing is allowed, but clear the stale warning once the
        // obstacle is gone.
        g_autoBlocked = false;
      }
    }
  } else {
    g_autoGuardHits = 0;
    g_autoBlocked = false;
  }

  if (g_holdBrake) {
    brakeMotors();
    g_leftPwm = 0;
    g_rightPwm = 0;
    return;
  }

  if (now < g_brakeUntilMs) {
    brakeMotors();
    return;
  }

  int targetLeft = 0;
  int targetRight = 0;

  if (g_directPwm) {
    targetLeft = clampInt(g_directLeft, -PWM_MAX, PWM_MAX);
    targetRight = clampInt(g_directRight, -PWM_MAX, PWM_MAX);
  } else {
    computeWheelTargets(g_targetV, g_targetW, targetLeft, targetRight);
  }

  if (g_mode != MODE_MANUAL) {
    targetLeft = 0;
    targetRight = 0;
  }

  unsigned long age = now - g_lastCmdMs;
  if (age > WATCHDOG_MS) {
    targetLeft = 0;
    targetRight = 0;
  }
  if (g_lowBattery) {
    // Protect the 2S pack; keep the mode/telemetry alive so the UI can warn.
    targetLeft = 0;
    targetRight = 0;
  }
  if (g_mode == MODE_MANUAL && age > HARD_STOP_MS) {
    brakeMotors();
    g_leftPwm = 0;
    g_rightPwm = 0;
    return;
  }

  // Brake briefly before reversing direction.
  if ((targetLeft * g_leftPwm < 0) || (targetRight * g_rightPwm < 0)) {
    brakeMotors();
    g_leftPwm = 0;
    g_rightPwm = 0;
    g_brakeUntilMs = now + REVERSE_BRAKE_MS;
    return;
  }

  g_leftPwm = rampToward(g_leftPwm, targetLeft, MAX_RAMP_STEP);
  g_rightPwm = rampToward(g_rightPwm, targetRight, MAX_RAMP_STEP);

  applyLeft(g_leftPwm);
  applyRight(g_rightPwm);
}

// ---------------------------------------------------------------------------
// Servos
// ---------------------------------------------------------------------------
static void updateServos() {
  int pan = clampInt(g_panTarget, 0, 180);
  int tilt = clampInt(g_tiltTarget, 0, 180);

  if (pan != g_panAngle) {
    g_panServo.write(pan);
    g_panAngle = pan;
  }
  if (tilt != g_tiltAngle) {
    g_tiltServo.write(tilt);
    g_tiltAngle = tilt;
  }
}

// ---------------------------------------------------------------------------
// Sensors
// ---------------------------------------------------------------------------
// HC-SR04: capture the echo in an interrupt. The loop runs at 100 Hz while an
// echo pulse for a 20 cm obstacle is only about 1.2 ms, so polling in the
// 10 ms control loop loses almost every close-range echo.
// ---------------------------------------------------------------------------
static void onSonarEcho() {
  unsigned long nowUs = micros();
  if (digitalRead(PIN_SONAR_ECHO) == HIGH) {
    g_sonarRiseUs = nowUs;
    g_sonarRiseSeen = true;
  } else if (g_sonarRiseSeen) {
    g_sonarFallUs = nowUs;
    g_sonarDone = true;
  }
}

static void updateSonar(unsigned long nowMs) {
  switch (g_sonarState) {
    case SONAR_IDLE:
      if (nowMs - g_sonarTriggerMs >= 50) {
        g_sonarTriggerMs = nowMs;

        noInterrupts();
        g_sonarDone = false;
        g_sonarRiseSeen = false;
        g_sonarRiseUs = 0;
        g_sonarFallUs = 0;
        interrupts();

        digitalWrite(PIN_SONAR_TRIG, LOW);
        delayMicroseconds(2);
        digitalWrite(PIN_SONAR_TRIG, HIGH);
        delayMicroseconds(10);
        digitalWrite(PIN_SONAR_TRIG, LOW);
        g_sonarStartUs = micros();
        g_sonarState = SONAR_WAIT;
      }
      break;

    case SONAR_WAIT:
      if (g_sonarDone) {
        unsigned long riseUs;
        unsigned long fallUs;
        noInterrupts();
        riseUs = g_sonarRiseUs;
        fallUs = g_sonarFallUs;
        g_sonarDone = false;
        interrupts();

        unsigned long duration = fallUs - riseUs;
        g_sonarCm = (duration > 0 && duration < 30000UL)
                        ? (int)(duration / 58.0f)
                        : -1;
        g_sonarState = SONAR_IDLE;
      } else if (micros() - g_sonarStartUs > 30000UL) {
        g_sonarCm = -1;
        g_sonarState = SONAR_IDLE;
      }
      break;
  }
}

static void updateSensors() {
  g_gray[0] = analogRead(PIN_GRAY_L);
  g_gray[1] = analogRead(PIN_GRAY_M);
  g_gray[2] = analogRead(PIN_GRAY_R);

  long raw = analogRead(PIN_BATTERY);
  g_vbatMv = (int)(raw * 3300L * 3L / ADC_MAX);
  g_vbatMv = clampInt(g_vbatMv, 0, 12000);

  g_charging = (digitalRead(PIN_CHARGE) == HIGH);
  g_noBattery = (g_vbatMv < NO_BATTERY_MV);
  g_lowBattery = (!g_noBattery && g_vbatMv < LOW_BATTERY_MV);
}

// ---------------------------------------------------------------------------
// Telemetry
// ---------------------------------------------------------------------------
// seq,uptime_ms,left_pwm,right_pwm,dist_cm,g0,g1,g2,
// yaw_ddeg,roll_ddeg,pitch_ddeg,vbat_mv,mode,flags
static int buildTelemetry(char *buf, size_t len, bool advanceSeq) {
  uint16_t flags = 0;
  if (g_mode == MODE_ESTOP || g_mode == MODE_FAULT) flags |= (1u << 0);
  if (g_lowBattery) flags |= (1u << 1);
  // bit 2 stall: not implemented on v1
  // bit 3 imu_ok: no IMU on v1
  if (g_sonarCm >= 0) flags |= (1u << 4);
  // bit 5 line_lost / bit 6 cliff: not implemented on v1
  if (g_charging) flags |= (1u << 7);
  if (g_noBattery) flags |= (1u << 8);
  if (g_autoBlocked) flags |= (1u << 9);
  if (g_autoGuard) flags |= (1u << 10);

  unsigned long seq = advanceSeq ? g_seq++ : g_seq;

  return snprintf(
      buf, len,
      "%lu,%lu,%d,%d,%d,%d,%d,%d,0,0,0,%d,%u,%u",
      seq,
      (unsigned long)millis(),
      g_leftPwm,
      g_rightPwm,
      g_sonarCm,
      g_gray[0],
      g_gray[1],
      g_gray[2],
      g_vbatMv,
      (unsigned)g_mode,
      (unsigned)flags);
}

static void sendTelemetry() {
  char buf[160];
  buildTelemetry(buf, sizeof(buf), true);
  Bridge.notify("qcar_telemetry", String(buf));
}

// ---------------------------------------------------------------------------
// Bridge commands (called from the Linux side)
// ---------------------------------------------------------------------------
int ping(int seq) {
  return seq;
}

int setTwist(int v, int w) {
  if (g_mode == MODE_ESTOP || g_mode == MODE_FAULT) return -2;

  g_targetV = clampInt(v, -MAX_WHEEL_MM_S, MAX_WHEEL_MM_S);
  g_targetW = clampInt(w, -MAX_YAW_MRAD_S, MAX_YAW_MRAD_S);
  g_directPwm = false;
  if (g_targetV != 0 || g_targetW != 0) g_holdBrake = false;
  g_lastCmdMs = millis();
  return 0;
}

int setWheelPwm(int left, int right) {
  if (g_mode == MODE_ESTOP || g_mode == MODE_FAULT) return -2;

  g_directLeft = clampInt(left, -PWM_MAX, PWM_MAX);
  g_directRight = clampInt(right, -PWM_MAX, PWM_MAX);
  g_directPwm = true;
  if (g_directLeft != 0 || g_directRight != 0) g_holdBrake = false;
  g_lastCmdMs = millis();
  return 0;
}

int setServo(int pan, int tilt) {
  g_panTarget = clampInt(pan, 0, 180);
  g_tiltTarget = clampInt(tilt, 0, 180);
  return 0;
}

int emergencyStop(int on) {
  // Only touch the shared targets here. The 100 Hz loop owns the GPIO writes,
  // so a Bridge callback can never race the motor update.
  if (on) {
    g_mode = MODE_ESTOP;
    g_targetV = 0;
    g_targetW = 0;
    g_directPwm = false;
    g_holdBrake = true;
  } else {
    g_mode = MODE_IDLE;
    g_targetV = 0;
    g_targetW = 0;
    g_directPwm = false;
    g_holdBrake = false;
    g_lastCmdMs = millis();
  }
  return 0;
}

int setMode(int mode) {
  if (mode == MODE_ESTOP) return emergencyStop(1);
  if (mode == MODE_FAULT) {
    g_mode = MODE_FAULT;
    return 0;
  }
  if (mode == MODE_IDLE || mode == MODE_MANUAL) {
    if (g_mode == MODE_ESTOP) return -2;  // clear E-STOP first
    g_mode = (uint8_t)mode;
    g_holdBrake = false;
    g_lastCmdMs = millis();
    if (mode == MODE_IDLE) {
      g_targetV = 0;
      g_targetW = 0;
    }
    return 0;
  }
  return -1;
}

int stopMotors(String dummy) {
  (void)dummy;
  g_targetV = 0;
  g_targetW = 0;
  g_directPwm = false;
  g_holdBrake = true;   // active brake until the next non-zero drive command
  g_lastCmdMs = millis();
  return 0;
}

int setAutoGuard(int stopMm, int on) {
  if (on) {
    g_autoGuard = true;
    g_autoGuardMm = clampInt(stopMm, 100, 1000);
    g_autoBlocked = false;
    g_autoGuardHits = 0;
  } else {
    g_autoGuard = false;
    g_autoBlocked = false;
    g_autoGuardHits = 0;
  }
  return 0;
}

String getTelemetry(String dummy) {
  (void)dummy;
  char buf[160];
  buildTelemetry(buf, sizeof(buf), false);
  return String(buf);
}

// ---------------------------------------------------------------------------
// Arduino entry points
// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);

  pinMode(PIN_M0_IN1, OUTPUT);
  pinMode(PIN_M0_IN2, OUTPUT);
  pinMode(PIN_M1_IN1, OUTPUT);
  pinMode(PIN_M1_IN2, OUTPUT);
  coastMotors();

  pinMode(PIN_SONAR_TRIG, OUTPUT);
  pinMode(PIN_SONAR_ECHO, INPUT);
  digitalWrite(PIN_SONAR_TRIG, LOW);
  attachInterrupt(digitalPinToInterrupt(PIN_SONAR_ECHO), onSonarEcho, CHANGE);

  pinMode(PIN_GRAY_L, INPUT);
  pinMode(PIN_GRAY_M, INPUT);
  pinMode(PIN_GRAY_R, INPUT);
  pinMode(PIN_BATTERY, INPUT);
  pinMode(PIN_CHARGE, INPUT);

  ledInit();
  ledFill(LED_BOOT_R, LED_BOOT_G, LED_BOOT_B, LED_BOOT_BRIGHTNESS);
  g_ledLit = true;  // cleared after LED_BOOT_OFF_MS if no app connects

  g_panServo.attach(PIN_PAN_SERVO);
  g_tiltServo.attach(PIN_TILT_SERVO);
  g_panServo.write(90);
  g_tiltServo.write(90);

  g_mode = MODE_IDLE;
  g_lastCmdMs = millis();
  g_lastControlMs = millis();
  g_lastServoMs = millis();

  Bridge.begin();

  Bridge.provide("ping", ping);
  Bridge.provide("set_twist", setTwist);
  Bridge.provide("set_wheel_pwm", setWheelPwm);
  Bridge.provide("set_servo", setServo);
  Bridge.provide("set_mode", setMode);
  Bridge.provide("estop", emergencyStop);
  Bridge.provide("stop", stopMotors);
  Bridge.provide("set_auto_guard", setAutoGuard);
  Bridge.provide("set_leds", setLeds);
  Bridge.provide("set_led_blink", setLedBlink);
  Bridge.provide("leds_off", ledsOff);
  Bridge.provide("led_test", ledTest);
  Bridge.provide("get_telemetry", getTelemetry);

  Serial.println("=== Qcar ready ===");
  Serial.println("MOTOR0 D2/D3, MOTOR1 D5/D6, servos D9/D10");
  Serial.println("Sonar D11/D12, gray A0/A2/A3");
  Serial.println("Waiting for the Linux side to set mode MANUAL...");
}

void loop() {
  unsigned long now = millis();

  updateLeds(now);
  updateSonar(now);

  if (now - g_lastServoMs >= 20) {
    g_lastServoMs = now;
    updateServos();
  }

  if (now - g_lastControlMs >= 10) {
    g_lastControlMs = now;
    updateSensors();
    updateMotors(now);
  }

  if (now - g_lastTelemetryMs >= 100) {
    g_lastTelemetryMs = now;
    sendTelemetry();
  }

  delay(1);
}
