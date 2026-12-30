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
            reply = self.device._call("estop", 1 if enabled else 0)
            code = int(reply)
        except BridgeError as exc:
            self.device.record_error(exc)
            self.device.estopped = True
            return False
        except (TypeError, ValueError) as exc:
            self.device.last_error = f"estop({int(enabled)}) invalid reply: {exc}"
            self.device.estopped = True
            return False

        if code != 0:
            self.device.last_error = f"estop({int(enabled)}) returned {code}"
            self.device.estopped = True
            return False

        if enabled:
            self.device.estopped = True
            self.motors.reset_targets()
            return True

        # The MCU has left E-STOP; only report cleared after MANUAL mode is
        # accepted.  Until then keep the software latch conservative.
        self.device.estopped = True
        if not self.device._write_mode(MODE_MANUAL):
            return False
        self.motors.clear_direct_pwm()
        self.device.estopped = False
        return True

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
        except (TypeError, ValueError) as exc:
            self.device.last_error = f"set_auto_guard invalid reply: {exc}"
            return False
