"""Tests for the Qcar body state machine with a fake car (no hardware)."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for package_dir in ("qcar_hardware", "qcar_body"):
    sys.path.insert(0, str(ROOT / package_dir))

from qcar_body import (  # noqa: E402
    ALIVE_FIRST_DELAY_S,
    ALIVE_SWAY_PWM,
    ERROR,
    IDLE,
    LED_COLORS,
    LISTENING,
    SPEAKING,
    THINKING,
    TURN_DURATION_S,
    TURN_YAW_MRAD_S,
    UnoQCar,
)


class FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeCar:
    def __init__(self) -> None:
        self.online = True
        self.estopped = False
        self.telemetry = types.SimpleNamespace(estop=False, no_battery=False, gray=(60, 60, 60))
        self.connect_calls = 0
        self.leds = []
        self.cams = []
        self.drives = []
        self.pwms = []
        self.stops = 0
        self.leds_off_calls = 0
        self.estop_values = []
        self.estop_result = True
        self.guard_calls = []

    def connect(self, timeout=1.0):
        self.connect_calls += 1
        return True

    def estop(self, value):
        self.estop_values.append(bool(value))
        if not self.estop_result:
            return False
        self.estopped = bool(value)
        return True

    def set_auto_guard(self, stop_mm, enabled):
        self.guard_calls.append((stop_mm, bool(enabled)))
        return True

    def update(self):
        return None

    def set_leds(self, *values):
        self.leds.append(tuple(values))
        return True

    def leds_off(self):
        self.leds_off_calls += 1

    def set_cam(self, pan, tilt):
        self.cams.append((pan, tilt))

    def drive(self, speed, yaw):
        self.drives.append((speed, yaw))

    def set_wheel_pwm(self, left, right):
        self.pwms.append((left, right))

    def stop(self):
        self.stops += 1
        return True


class UnoQCarTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = FakeClock()
        self.car = FakeCar()
        self.logs = []
        self.body = UnoQCar(self.car, now=self.clock, log=self.logs.append)
        self.assertTrue(self.body.start())

    def tick_at(self, seconds: float) -> None:
        self.clock.now = seconds
        self.body.tick()

    def test_start_sets_idle_led_without_clearing_estop(self) -> None:
        self.assertEqual(self.body.state, IDLE)
        self.assertEqual(self.car.leds[-1], LED_COLORS[IDLE])
        self.assertGreaterEqual(self.car.connect_calls, 1)
        self.assertEqual(self.car.estop_values, [])
        self.assertTrue(self.car.guard_calls)

    def test_emergency_stop_failure_is_reported(self) -> None:
        self.car.estop_result = False
        self.assertFalse(self.body.emergency_stop())
        self.assertEqual(self.body.last_refusal_reason, "estop failed")
        self.assertTrue(any("emergency stop failed" in line for line in self.logs))
        self.assertFalse(self.body.clear_emergency_stop())

    def test_offline_link_loss_cancels_command_and_does_not_resume(self) -> None:
        self.tick_at(0.0)
        event = self.body.request_turn("left")
        self.assertIsNotNone(event)
        self.tick_at(0.1)
        self.assertTrue(self.car.drives)
        drives_before = len(self.car.drives)
        self.car.online = False
        self.tick_at(0.2)
        self.assertTrue(event.is_set())
        self.car.online = True
        guard_before = len(self.car.guard_calls)
        self.tick_at(0.3)
        self.assertGreater(len(self.car.guard_calls), guard_before)
        self.assertEqual(len(self.car.drives), drives_before)

    def test_state_colours(self) -> None:
        for state in (LISTENING, THINKING, SPEAKING, ERROR):
            with self.subTest(state=state):
                self.body.set_state(state)
                self.assertEqual(self.body.state, state)
                self.assertEqual(self.car.leds[-1], LED_COLORS[state])
        self.body.set_state(IDLE)
        self.assertEqual(self.car.leds[-1], LED_COLORS[IDLE])

    def test_listening_scans_the_head(self) -> None:
        self.tick_at(0.0)                      # online, head centered
        self.body.set_state(LISTENING)
        self.tick_at(0.25)
        self.assertTrue(self.car.cams)
        pan, tilt = self.car.cams[-1]
        self.assertGreater(abs(pan) + abs(tilt), 1.0)

    def test_listening_does_small_alternating_wheel_wiggles(self) -> None:
        self.tick_at(0.0)
        self.body.set_state(LISTENING)
        self.tick_at(1.3)
        self.assertEqual(self.car.pwms[0], (-ALIVE_SWAY_PWM, ALIVE_SWAY_PWM))
        self.tick_at(1.50)
        self.assertEqual(self.car.pwms[-1], (ALIVE_SWAY_PWM, -ALIVE_SWAY_PWM))
        self.tick_at(1.90)
        self.assertEqual(self.car.pwms[-1], (-ALIVE_SWAY_PWM, ALIVE_SWAY_PWM))
        stops_before = self.car.stops
        self.tick_at(2.10)
        self.assertGreater(self.car.stops, stops_before)

    def test_wheel_wiggles_pause_while_speech_is_recorded(self) -> None:
        self.tick_at(0.0)
        self.body.set_state(LISTENING)
        self.body.pause_liveliness_wheels()
        self.tick_at(3.0)
        self.assertEqual(self.car.pwms, [])
        self.body.resume_liveliness_wheels()
        self.tick_at(3.0 + ALIVE_FIRST_DELAY_S + 0.1)
        self.assertTrue(self.car.pwms)

    def test_no_wheel_motion_over_a_cliff(self) -> None:
        car = FakeCar()
        car.telemetry.gray = (2, 60, 60)
        body = UnoQCar(car, now=FakeClock(), log=lambda _m: None)
        body.start()
        body.set_state(LISTENING)
        body.tick()
        self.assertEqual(car.pwms, [])

    def test_no_battery_does_not_block_motion_for_bench_testing(self) -> None:
        car = FakeCar()
        car.telemetry.no_battery = True
        body = UnoQCar(car, now=FakeClock(), log=lambda _m: None)
        self.assertTrue(body.start())
        event = body.request_turn("left")
        self.assertIsNotNone(event)
        self.assertEqual(body.last_refusal_reason, "")
        # No-battery liveliness is also allowed.
        clock = FakeClock()
        car2 = FakeCar()
        car2.telemetry.no_battery = True
        body2 = UnoQCar(car2, now=clock, log=lambda _m: None)
        body2.start()
        body2.tick()
        body2.set_state(LISTENING)
        clock.now = 1.5
        body2.tick()
        self.assertTrue(car2.pwms)

    def test_turn_left_and_right_are_bounded(self) -> None:
        self.tick_at(0.0)
        event = self.body.request_turn("left")
        self.assertIsNotNone(event)
        self.assertIsNone(self.body.request_turn("left"))  # one command at a time
        self.tick_at(0.1)
        self.assertEqual(self.car.drives[-1], (0.0, float(TURN_YAW_MRAD_S)))
        self.clock.now = 0.1 + TURN_DURATION_S + 0.05
        self.body.tick()
        self.assertTrue(event.is_set())
        stops_before = self.car.stops
        self.body.tick()
        self.assertGreaterEqual(self.car.stops, stops_before)

        event = self.body.request_turn("right")
        self.assertIsNotNone(event)
        self.clock.now += 0.1
        self.body.tick()
        self.assertEqual(self.car.drives[-1], (0.0, -float(TURN_YAW_MRAD_S)))
        self.clock.now += TURN_DURATION_S + 0.1
        self.body.tick()
        self.assertTrue(event.is_set())

    def test_turn_is_refused_while_unsafe(self) -> None:
        cases = [
            ("gray", "cliff", lambda car: setattr(car.telemetry, "gray", (1, 60, 60))),
            ("offline", "offline", lambda car: setattr(car, "online", False)),
            ("estop", "estop", lambda car: setattr(car.telemetry, "estop", True)),
        ]
        for name, reason, breaker in cases:
            with self.subTest(name=name):
                car = FakeCar()
                breaker(car)
                body = UnoQCar(car, now=FakeClock(), log=lambda _m: None)
                self.assertIsNone(body.request_turn("left"))
                self.assertEqual(body.last_refusal_reason, reason)

    def test_stop_motion_cancels_the_turn(self) -> None:
        event = self.body.request_turn("left")
        self.assertIsNotNone(event)
        self.body.stop_motion()
        self.assertTrue(event.is_set())
        self.assertGreaterEqual(self.car.stops, 1)

    def test_idle_stops_wheels_and_centers_the_head(self) -> None:
        self.tick_at(0.0)
        self.body.set_state(LISTENING)
        self.tick_at(0.4)
        self.body.set_state(IDLE)
        self.assertEqual(self.car.leds[-1], LED_COLORS[IDLE])
        self.assertEqual(self.car.cams[-1], (0.0, 0.0))
        self.assertGreaterEqual(self.car.stops, 1)

    def test_offline_tick_does_not_crash(self) -> None:
        self.car.online = False
        self.tick_at(1.0)
        self.body.set_state(LISTENING)
        self.tick_at(2.0)
        self.body.shutdown()
        self.assertEqual(self.car.leds_off_calls, 1)


if __name__ == "__main__":
    unittest.main()
