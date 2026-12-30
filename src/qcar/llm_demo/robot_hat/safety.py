"""MCU E-STOP and forward-guard control for Qcar."""

from __future__ import annotations

from .bridge import BridgeError
from .device import MODE_MANUAL


class SafetyGuard:
    def __init__(self, device, motors):
        self.device = device
        self.motors = motors

    def estop(self, enabled: bool = True) -> bool:
        enabled = bool(enabled)
        try:
            self.device._call("estop", 1 if enabled else 0)

            if enabled:
                self.device.estopped = True
                self.motors.reset_targets()
            else:
                self.device.estopped = False
                self.motors.clear_direct_pwm()
                self.device._write_mode(MODE_MANUAL)

            return True
        except BridgeError as exc:
            self.device.record_error(exc)
            return False

    def clear_estop(self) -> bool:
        return self.estop(False)

    def set_auto_guard(self, stop_mm: int = 300, enabled: bool = True) -> bool:
        """Enable/disable the MCU-side forward obstacle guard (auto mode)."""
        try:
            return int(
                self.device._call(
                    "set_auto_guard", int(stop_mm), 1 if enabled else 0
                )
            ) == 0
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
