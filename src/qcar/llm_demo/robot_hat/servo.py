"""Pan/tilt camera servo control for Qcar."""

from __future__ import annotations

import threading

from .bridge import BridgeError


class PanTilt:
    def __init__(self, device):
        self.device = device
        self._lock = threading.RLock()
        self._pan_deg = 0.0
        self._tilt_deg = 0.0

    @property
    def pan_deg(self) -> float:
        with self._lock:
            return self._pan_deg

    @property
    def tilt_deg(self) -> float:
        with self._lock:
            return self._tilt_deg

    def set(self, pan_deg: float, tilt_deg: float) -> bool:
        with self._lock:
            self._pan_deg = self.device._clamp(
                pan_deg, self.device.cfg.pan_min, self.device.cfg.pan_max
            )
            self._tilt_deg = self.device._clamp(
                tilt_deg, self.device.cfg.tilt_min, self.device.cfg.tilt_max
            )
            pan, tilt = self._pan_deg, self._tilt_deg
        return self._apply_servos(pan, tilt)

    def set_pan(self, angle: float) -> bool:
        with self._lock:
            tilt = self._tilt_deg
        return self.set(angle, tilt)

    def set_tilt(self, angle: float) -> bool:
        with self._lock:
            pan = self._pan_deg
        return self.set(pan, angle)

    def center(self) -> bool:
        return self.set(0, 0)

    def set_offsets(self, offset) -> None:
        self.device.cfg.pan_offset = int(offset[0])
        self.device.cfg.tilt_offset = int(offset[1])
        with self._lock:
            pan, tilt = self._pan_deg, self._tilt_deg
        self.set(pan, tilt)

    def _apply_servos(self, pan: float, tilt: float) -> bool:
        pan_servo = int(round(90 + pan + self.device.cfg.pan_offset))
        tilt_servo = int(round(90 + tilt + self.device.cfg.tilt_offset))
        pan_servo = max(0, min(180, pan_servo))
        tilt_servo = max(0, min(180, tilt_servo))

        try:
            self.device._call("set_servo", pan_servo, tilt_servo)
            return True
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
