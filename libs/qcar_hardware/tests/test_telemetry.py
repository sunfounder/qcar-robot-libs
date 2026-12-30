"""Pure-Python tests for qcar_hardware telemetry and configuration."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "qcar_hardware"))

from qcar_hardware import QCarConfig, Telemetry  # noqa: E402


class TelemetryTests(unittest.TestCase):
    def test_parse_full_frame(self):
        line = (
            "42,12345,10,20,120,80,90,100,5,6,7,7400,1,"
            "1040"
        )
        frame = Telemetry.parse(line)
        self.assertIsNotNone(frame)
        self.assertEqual(frame.seq, 42)
        self.assertEqual(frame.uptime_ms, 12345)
        self.assertEqual((frame.left_pwm, frame.right_pwm), (10, 20))
        self.assertEqual(frame.distance_cm, 120)
        self.assertEqual(frame.gray, (80, 90, 100))
        self.assertEqual(frame.yaw_ddeg, 5)
        self.assertEqual(frame.roll_ddeg, 6)
        self.assertEqual(frame.pitch_ddeg, 7)
        self.assertEqual(frame.battery_mv, 7400)
        self.assertEqual(frame.mode, 1)
        self.assertEqual(frame.flags, 1040)
        self.assertTrue(frame.auto_guard)
        self.assertFalse(frame.estop)

    def test_decodes_flags(self):
        frame = Telemetry.parse("1,2,0,0,-1,1,2,3,0,0,0,0,2,273")
        self.assertIsNotNone(frame)
        self.assertTrue(frame.estop)
        self.assertTrue(frame.no_battery)
        self.assertTrue(frame.sonar_ok)
        self.assertEqual(frame.mode_name, "ESTOP")

    def test_rejects_short_or_nonnumeric_lines(self):
        self.assertIsNone(Telemetry.parse("1,2,3"))
        self.assertIsNone(Telemetry.parse("a,b,c,d,e,f,g,h,i,j,k,l,m,n"))
        self.assertIsNone(Telemetry.parse(None))

    def test_frame_as_dict_contains_common_fields(self):
        frame = Telemetry.parse("1,2,0,0,30,10,20,30,0,0,0,7000,1,16")
        data = frame.as_dict()
        self.assertEqual(data["distance_cm"], 30)
        self.assertEqual(data["gray"], [10, 20, 30])
        self.assertTrue(data["sonar_ok"])
        self.assertEqual(data["mode_name"], "MANUAL")


class ConfigTests(unittest.TestCase):
    def test_default_limits(self):
        config = QCarConfig()
        self.assertEqual(config.max_speed_mm_s, 600)
        self.assertEqual(config.max_yaw_mrad_s, 2500)
        self.assertEqual(config.command_hz, 20)
        self.assertEqual((config.pan_min, config.pan_max), (-90, 90))
        self.assertEqual((config.tilt_min, config.tilt_max), (-55, 90))


if __name__ == "__main__":
    unittest.main()
