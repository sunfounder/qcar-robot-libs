"""Wheel motor, PWM and differential-drive primitives for Qcar.

The component owns the motion target state and sends motor commands through the
shared :class:`qcar_hardware.device.QCarDevice`. Call :meth:`Motors.update` from the
20 Hz App loop so the MCU watchdog stays fed.
"""

from __future__ import annotations

import math
import threading
import time

from .bridge import BridgeError


class Motors:
    def __init__(self, device):
        self.device = device
        self._lock = threading.RLock()
        self._target_v = 0.0
        self._target_w = 0.0
        self._last_target_time = 0.0
        self._last_tx = 0.0
        self._direct_pwm = False
        self._direct_left = 0
        self._direct_right = 0

    # ------------------------------------------------------------------
    # Differential drive / wheel PWM
    # ------------------------------------------------------------------
    def drive(self, v_mm_s: float, w_mrad_s: float) -> bool:
        with self._lock:
            self._direct_pwm = False
            self._target_v = self.device._clamp(
                v_mm_s, -self.device.cfg.max_speed_mm_s, self.device.cfg.max_speed_mm_s
            )
            self._target_w = self.device._clamp(
                w_mrad_s, -self.device.cfg.max_yaw_mrad_s, self.device.cfg.max_yaw_mrad_s
            )
            self._last_target_time = time.monotonic()
            target_v, target_w = self._target_v, self._target_w

        if self.device.estopped:
            return False

        if self.device.online:
            return self._send_twist(target_v, target_w)
        return True

    def move(self, angle: float, power: float, rotate: float = 0) -> bool:
        """Neo-compatible move() for a differential chassis.

        angle=0 forward, 180 backward. Other angles map the lateral component
        to a turn; the car still cannot strafe.
        """
        power = self.device._clamp(power, -100, 100)
        rotate = self.device._clamp(rotate, -100, 100)
        rad = math.radians(angle)

        v = (power / 100.0) * self.device.cfg.max_speed_mm_s * math.cos(rad)
        w = (rotate / 100.0) * self.device.cfg.max_yaw_mrad_s
        w -= (power / 100.0) * self.device.cfg.max_yaw_mrad_s * 0.8 * math.sin(rad)
        return self.drive(v, w)

    def forward(self, power: int = 50) -> bool:
        return self.move(0, power, 0)

    def backward(self, power: int = 50) -> bool:
        return self.move(180, power, 0)

    def turn_left(self, power: int = 50) -> bool:
        return self.drive(0, (power / 100.0) * self.device.cfg.max_yaw_mrad_s)

    def turn_right(self, power: int = 50) -> bool:
        return self.drive(0, -(power / 100.0) * self.device.cfg.max_yaw_mrad_s)

    def set_wheel_pwm(self, left: int, right: int) -> bool:
        """Calibration helper: bypass the differential mixer.

        The values are re-sent by update() at the heartbeat rate so the MCU
        watchdog stays fed. Call drive()/stop() to leave direct-PWM mode.
        """
        with self._lock:
            self._direct_pwm = True
            self._direct_left = int(self.device._clamp(left, -255, 255))
            self._direct_right = int(self.device._clamp(right, -255, 255))
            left_pwm, right_pwm = self._direct_left, self._direct_right

        return self._send_wheel_pwm(left_pwm, right_pwm)

    def stop(self) -> bool:
        with self._lock:
            self._direct_pwm = False
            self._target_v = 0.0
            self._target_w = 0.0
            self._last_target_time = time.monotonic()

        try:
            if self.device.online:
                reply = self.device._call("stop", "")
                code = int(reply)
                if code != 0:
                    self.device.last_error = f"stop returned {code}"
                    return False
            return True
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
        except (TypeError, ValueError) as exc:
            self.device.last_error = f"stop invalid reply: {exc}"
            return False

    def reset_targets(self) -> None:
        """Clear targets when an E-STOP is engaged."""
        with self._lock:
            self._direct_pwm = False
            self._target_v = 0.0
            self._target_w = 0.0

    def clear_direct_pwm(self) -> None:
        """Leave direct-PWM mode when an E-STOP is released."""
        with self._lock:
            self._direct_pwm = False

    # ------------------------------------------------------------------
    # Heartbeat
    # ------------------------------------------------------------------
    def update(self) -> None:
        """Send the current motion target at the configured heartbeat rate."""
        now = time.monotonic()
        with self._lock:
            if (now - self._last_target_time) > 0.5:
                self._target_v = 0.0
                self._target_w = 0.0
            v, w = self._target_v, self._target_w
            direct = self._direct_pwm
            direct_left, direct_right = self._direct_left, self._direct_right

        if self.device.online and (now - self._last_tx) >= 1.0 / max(1, self.device.cfg.command_hz):
            if direct:
                self._send_wheel_pwm(direct_left, direct_right)
            else:
                self._send_twist(v, w)

    def _send_twist(self, v: float, w: float) -> bool:
        try:
            reply = self.device._call("set_twist", int(round(v)), int(round(w)))
            code = int(reply)
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
        except (TypeError, ValueError) as exc:
            self.device.last_error = f"set_twist invalid reply: {exc}"
            return False
        if code != 0:
            self.device.last_error = f"set_twist returned {code}"
            if code == -2:
                self.device.estopped = True
            return False
        self._last_tx = time.monotonic()
        return True

    def _send_wheel_pwm(self, left: int, right: int) -> bool:
        try:
            reply = self.device._call("set_wheel_pwm", int(left), int(right))
            code = int(reply)
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
        except (TypeError, ValueError) as exc:
            self.device.last_error = f"set_wheel_pwm invalid reply: {exc}"
            return False
        if code != 0:
            self.device.last_error = f"set_wheel_pwm returned {code}"
            if code == -2:
                self.device.estopped = True
            return False
        self._last_tx = time.monotonic()
        return True
