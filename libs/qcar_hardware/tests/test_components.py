"""Command-mapping tests for the modular qcar_hardware components."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "qcar_hardware"))

from qcar_hardware import QCar, Telemetry  # noqa: E402


class FakeBridge:
    def __init__(self):
        self.calls = []
        self.responses = {}

    def call(self, name, *args):
        self.calls.append((name, args))
        response = self.responses.get(name, 0)
        return response(*args) if callable(response) else response

    def provide(self, name, handler):
        self.calls.append(("provide", (name, handler)))

    def names(self):
        return [name for name, _args in self.calls]


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.bridge = FakeBridge()
        self.car = QCar(bridge=self.bridge)
        self.car.online = True

    def test_connect_pings_and_sets_manual_mode(self):
        self.assertEqual(self.car.connect(timeout=0.2), True)
        self.assertEqual(self.bridge.names()[:2], ["ping", "set_mode"])
        self.assertTrue(self.car.online)

    def test_motor_commands_map_to_bridge(self):
        self.assertTrue(self.car.forward(50))
        self.assertEqual(self.bridge.calls[-1], ("set_twist", (300, 0)))

        self.assertTrue(self.car.backward(50))
        self.assertEqual(self.bridge.calls[-1], ("set_twist", (-300, 0)))

        self.assertTrue(self.car.turn_left(50))
        self.assertEqual(self.bridge.calls[-1], ("set_twist", (0, 1250)))

        self.assertTrue(self.car.turn_right(50))
        self.assertEqual(self.bridge.calls[-1], ("set_twist", (0, -1250)))

        self.assertTrue(self.car.set_wheel_pwm(10, -10))
        self.assertEqual(self.bridge.calls[-1][0], "set_wheel_pwm")
        self.assertEqual(self.bridge.calls[-1][1], (10, -10))

    def test_led_commands_map_to_bridge(self):
        self.assertTrue(self.car.set_leds(255, 0, 0, 50))
        self.assertEqual(self.bridge.calls[-1], ("set_leds", (255, 0, 0, 50)))

        self.assertTrue(self.car.set_led_blink(1, 2, 3, 4, 250))
        self.assertEqual(
            self.bridge.calls[-1], ("set_led_blink", (1, 2, 3, 4, 250))
        )

        self.assertTrue(self.car.leds.off())
        self.assertEqual(self.bridge.calls[-1][0], "leds_off")
        self.assertTrue(self.car.leds.test())
        self.assertEqual(self.bridge.calls[-1][0], "led_test")

    def test_servo_commands_use_neo_angle_convention(self):
        self.assertTrue(self.car.set_cam(10, 20))
        self.assertEqual(self.bridge.calls[-1], ("set_servo", (100, 110)))

        self.assertTrue(self.car.set_cam_pan(30))
        self.assertEqual(self.bridge.calls[-1], ("set_servo", (120, 110)))

        self.assertTrue(self.car.center_cam())
        self.assertEqual(self.bridge.calls[-1], ("set_servo", (90, 90)))

        self.car.set_cam(999, -999)
        self.assertEqual(self.bridge.calls[-1], ("set_servo", (180, 35)))

    def test_telemetry_backed_sensors(self):
        self.car.telemetry = Telemetry.parse(
            "1,2,0,0,30,10,20,30,0,0,0,7000,1,16"
        )
        self.assertEqual(self.car.distance_cm, 30)
        self.assertEqual(self.car.read_grayscale(), (10, 20, 30))
        self.assertEqual(self.car.read_battery_mv(), 7000)
        self.assertEqual(self.car.sensors.ultrasonic.read(), 30)

    def test_emergency_stop_blocks_motion_and_can_be_cleared(self):
        self.assertTrue(self.car.estop(True))
        self.assertEqual(self.bridge.calls[-1], ("estop", (1,)))
        self.assertTrue(self.car.estopped)
        self.assertFalse(self.car.forward(50))

        before = len(self.bridge.calls)
        self.assertTrue(self.car.estop(False))
        self.assertGreater(len(self.bridge.calls), before)
        self.assertFalse(self.car.estopped)
        self.assertIn(("set_mode", (1,)), self.bridge.calls)

    def test_auto_guard_and_components_are_accessible(self):
        self.assertTrue(self.car.set_auto_guard(300, True))
        self.assertEqual(self.bridge.calls[-1], ("set_auto_guard", (300, 1)))
        self.assertIs(self.car.motors.device, self.car.device)
        self.assertIs(self.car.leds.device, self.car.device)
        self.assertIs(self.car.pan_tilt.device, self.car.device)
        self.assertIs(self.car.safety.device, self.car.device)

    def test_connect_does_not_clear_a_latched_estop(self):
        self.bridge.responses["set_mode"] = -2
        self.assertFalse(self.car.connect(timeout=0.2))
        self.assertTrue(self.car.online)
        self.assertTrue(self.car.estopped)

    def test_estop_failure_is_reported(self):
        self.bridge.responses["estop"] = 1
        self.assertFalse(self.car.estop(True))
        self.assertTrue(self.car.estopped)
        self.assertIn("estop(1)", self.car.last_error)

    def test_motion_rejected_by_firmware_estop(self):
        self.bridge.responses["set_twist"] = -2
        self.assertFalse(self.car.forward(50))
        self.assertTrue(self.car.estopped)
        self.assertIn("-2", self.car.last_error)


if __name__ == "__main__":
    unittest.main()
