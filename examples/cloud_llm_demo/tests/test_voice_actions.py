"""Tests for the deterministic voice-action dispatcher and RobotBody extensions."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bricks"))

from llm_demo.unoq_car import (  # noqa: E402
    GIMBAL_SCAN_AMPLITUDE_DEG,
    LED_COLORS,
    LISTENING,
    SPEAKING,
    RobotBody,
)
from llm_demo.voice_actions import VoiceActions, requires_confirmation  # noqa: E402


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class RecordingCar:
    def __init__(self) -> None:
        self.online = True
        self.estopped = False
        self.telemetry = types.SimpleNamespace(
            estop=False,
            no_battery=False,
            low_battery=False,
            gray=(60, 60, 60),
            distance_cm=42,
            battery_mv=7100,
            mode_name="MANUAL",
        )
        self.cfg = types.SimpleNamespace(
            pan_min=-90, pan_max=90, tilt_min=-55, tilt_max=90,
            max_speed_mm_s=600, max_yaw_mrad_s=2500,
        )
        self.leds = []
        self.blinks = []
        self.leds_off_calls = 0
        self.led_test_calls = 0
        self.cams = []
        self.drives = []
        self.pwms = []
        self.stops = 0
        self.auto_guard_calls = []
        self.estop_values = []

    def connect(self, timeout=1.0):
        return True

    def estop(self, value):
        self.estopped = bool(value)
        self.estop_values.append(bool(value))

    def update(self):
        return None

    def set_leds(self, *values):
        self.leds.append(tuple(values))
        return True

    def set_led_blink(self, *values):
        self.blinks.append(tuple(values))
        return True

    def leds_off(self):
        self.leds_off_calls += 1
        return True

    def led_test(self):
        self.led_test_calls += 1
        return True

    def set_cam(self, pan, tilt):
        self.cams.append((pan, tilt))
        return True

    def drive(self, speed, yaw):
        self.drives.append((speed, yaw))
        return True

    def set_wheel_pwm(self, left, right):
        self.pwms.append((left, right))
        return True

    def stop(self):
        self.stops += 1
        return True

    def set_auto_guard(self, stop_mm, enabled=True):
        self.auto_guard_calls.append((stop_mm, bool(enabled)))
        return True

    def read_grayscale(self):
        return self.telemetry.gray


class VoiceActionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = FakeClock()
        self.car = RecordingCar()
        self.body = RobotBody(self.car, now=self.clock, log=lambda _m: None)
        self.assertTrue(self.body.start())
        self.actions = VoiceActions(self.body, log=lambda _m: None)
        self.body.tick()

    def test_led_color_test_blink_brightness_and_restore(self) -> None:
        result = self.actions.execute("led.color", {"color": "red"})
        self.assertTrue(result.ok)
        self.assertEqual(self.car.leds[-1], (255, 0, 0, 60))
        self.body.set_state(LISTENING)
        self.assertEqual(self.car.leds[-1], (255, 0, 0, 60))

        result = self.actions.execute("led.test", {})
        self.assertTrue(result.ok)
        self.assertEqual(self.car.led_test_calls, 1)
        self.assertEqual(self.car.leds[-1], (255, 0, 0, 60))

        result = self.actions.execute("led.blink", {"color": "blue", "period_ms": 250})
        self.assertTrue(result.ok)
        self.assertEqual(self.car.blinks[-1], (0, 0, 255, 60, 250))

        result = self.actions.execute("led.brightness", {"delta": 10})
        self.assertEqual(result.text, "LED brightness is now 70 percent.")
        self.assertEqual(self.car.blinks[-1][3], 70)

        self.actions.execute("led.off", {})
        self.assertEqual(self.car.leds_off_calls, 1)
        self.body.set_state(SPEAKING)
        self.assertEqual(self.car.leds_off_calls, 2)  # override remains active

        self.actions.execute("led.on", {})
        self.assertEqual(self.car.leds[-1], LED_COLORS[SPEAKING])

    def test_forward_duration_distance_and_continuous_commands(self) -> None:
        result = self.actions.execute("motion.forward", {"duration_s": 1.0, "power": 50})
        self.assertEqual(result.text, "Moving forward for 1 second.")
        self.clock.advance(0.1)
        self.body.tick()
        self.assertEqual(self.car.drives[-1], (300.0, 0.0))
        self.clock.advance(1.0)
        self.body.tick()
        self.assertIsNone(self.body._command)

        result = self.actions.execute("motion.forward", {"distance_cm": 100.0})
        self.assertIn("100 centimeters", result.text)
        self.assertAlmostEqual(self.body.last_command_duration, 1000.0 / 300.0, places=2)
        self.actions.execute("motion.stop", {})
        self.assertIsNone(self.body._command)

        result = self.actions.execute("motion.forward", {})
        self.assertEqual(result.text, "Moving forward.")
        self.clock.advance(0.1)
        self.body.tick()
        self.assertEqual(self.car.drives[-1], (300.0, 0.0))
        busy = self.actions.execute("motion.turn_left", {})
        self.assertIn("already moving", busy.text)

    def test_turn_angle_and_speed_change(self) -> None:
        change = self.actions.execute("motion.set_speed", {"power": 100})
        self.assertEqual(change.text, "Speed is now 100 percent.")
        result = self.actions.execute("motion.turn_left", {"angle_deg": 90})
        self.assertEqual(result.text, "Turning left about 90 degrees.")
        self.clock.advance(0.1)
        self.body.tick()
        self.assertEqual(self.car.drives[-1], (0.0, 2500.0))
        self.assertIsNotNone(result.wait_event)
        self.clock.advance(2.0)
        self.body.tick()
        self.assertTrue(result.wait_event.is_set())

    def test_gimbal_overrides_and_scan(self) -> None:
        self.actions.execute("gimbal.pan_left", {})
        self.assertEqual(self.car.cams[-1], (15.0, 0.0))
        self.body.set_state(LISTENING)
        self.clock.advance(1.0)
        self.body.tick()
        self.assertEqual(self.car.cams[-1], (15.0, 0.0))

        self.actions.execute("gimbal.set_pose", {"pan": 25, "tilt": 10})
        self.assertEqual(self.car.cams[-1], (25.0, 10.0))
        self.actions.execute("gimbal.center", {})
        self.assertEqual(self.car.cams[-1], (0.0, 0.0))

        self.actions.execute("gimbal.scan", {})
        self.clock.advance(1.0)
        self.body.tick()
        pan, _tilt = self.car.cams[-1]
        self.assertNotEqual(pan, 0.0)
        self.assertLessEqual(abs(pan), GIMBAL_SCAN_AMPLITUDE_DEG)

    def test_guard_cliff_sensors_and_status(self) -> None:
        self.assertEqual(self.car.auto_guard_calls[-1], (300, True))
        self.actions.execute("motion.front_guard", {"enabled": True, "distance_cm": 20})
        self.assertEqual(self.car.auto_guard_calls[-1], (200, True))
        self.actions.execute("sonar.alarm_set", {"distance_cm": 40})
        self.assertEqual(self.car.auto_guard_calls[-1], (400, True))

        self.actions.execute("cliff.toggle", {"enabled": False})
        self.assertFalse(self.body.voice_status()["cliff_protection_enabled"])
        self.car.telemetry.gray = (1, 60, 60)
        self.actions.execute("cliff.toggle", {"enabled": True})
        self.actions.execute("cliff.threshold", {"threshold": 5})
        status = self.body.voice_status()
        self.assertEqual(status["cliff_gray_low"], 5)
        self.assertEqual(status["distance_cm"], 42)
        sonar = self.actions.execute("sonar.read", {})
        self.assertIn("42 centimeters", sonar.text)
        gray = self.actions.execute("gray.read", {})
        self.assertIn("left 1, center 60, right 60", gray.text)
        guard_cm = self.actions.execute("motion.front_guard", {"distance_cm": 25})
        self.assertIn("25 centimeters", guard_cm.text)

    def test_confirmation_and_unsupported(self) -> None:
        self.assertTrue(requires_confirmation("motion.clear_estop", {}))
        self.assertTrue(requires_confirmation("motion.front_guard", {"enabled": False}))
        self.assertTrue(requires_confirmation("cliff.toggle", {"enabled": False}))
        self.assertFalse(requires_confirmation("motion.front_guard", {"enabled": True}))
        self.assertFalse(requires_confirmation("led.test", {}))
        self.assertTrue(requires_confirmation("motion.forward", {}))  # continuous
        self.assertFalse(requires_confirmation("motion.forward", {"duration_s": 1.0}))
        self.assertTrue(requires_confirmation("motion.forward", {"duration_s": 1.0, "power": 80}))
        self.assertTrue(requires_confirmation("motion.forward", {"duration_s": 1.0}, default_speed=80))
        self.assertTrue(requires_confirmation("motion.backward", {"distance_cm": 400.0}))
        self.assertTrue(requires_confirmation("motion.arc_left", {}))
        self.assertFalse(requires_confirmation("motion.arc_left", {"duration_s": 1.0}))
        self.assertTrue(requires_confirmation("motion.arc_right", {"duration_s": 1.0, "power": 80}))

        unsupported = self.actions.execute("vision.report", {})
        self.assertIn("Vision isn't available", unsupported.text)
        dance = self.actions.execute("mode.dance", {})
        self.assertIn("Dancing isn't available", dance.text)

    def test_audio_mute_and_speak(self) -> None:
        mute = self.actions.execute("audio.mute", {})
        self.assertTrue(mute.mute)
        self.assertFalse(mute.speak)
        unmute = self.actions.execute("audio.unmute", {})
        self.assertFalse(unmute.mute)
        spoken = self.actions.execute("audio.speak", {"text": "hello"})
        self.assertEqual(spoken.text, "hello")
        self.assertTrue(spoken.force_speak)


if __name__ == "__main__":
    unittest.main()
