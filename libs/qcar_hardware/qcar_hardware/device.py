"""Qcar device session: Bridge transport, telemetry and heartbeat state.

Higher-level components (motors, servos, LEDs, sensors, safety) receive a
:class:`QCarDevice` and use its serialized ``_call`` transport.
"""

from __future__ import annotations

import threading
import time

from .bridge import BridgeClient, BridgeError
from .config import QCarConfig
from .telemetry import Telemetry

MODE_IDLE = 0
MODE_MANUAL = 1
MODE_ESTOP = 2
MODE_FAULT = 3


class QCarDevice:
    def __init__(self, config: QCarConfig | None = None, bridge: BridgeClient | None = None):
        self.cfg = config or QCarConfig()
        self.bridge = bridge or BridgeClient()
        self.telemetry = Telemetry()
        self.online = False
        self.estopped = False
        self.last_error = ""

        self._lock = threading.RLock()
        self._bridge_lock = threading.RLock()
        self._last_rx = 0.0
        self._last_connect_attempt = 0.0

    def _call(self, name: str, *args):
        """Serialize Bridge access across the UI and App loop threads."""
        with self._bridge_lock:
            return self.bridge.call(name, *args)

    def record_error(self, exc: Exception) -> None:
        """Remember a Bridge failure and mark the device offline."""
        self.last_error = str(exc)
        self.online = False

    @staticmethod
    def _clamp(value: float, low: float, high: float) -> float:
        return max(low, min(high, float(value)))

    # ------------------------------------------------------------------
    # Connection / heartbeat
    # ------------------------------------------------------------------
    def connect(self, timeout: float = 0.6) -> bool:
        """Ping the sketch until it answers, then put it in MANUAL mode."""
        deadline = time.monotonic() + max(0.1, timeout)
        seq = 0

        while time.monotonic() < deadline:
            try:
                reply = self._call("ping", seq)
                if int(float(reply)) == seq:
                    self.online = True
                    self.last_error = ""
                    self._last_rx = time.monotonic()
                    if not self._write_mode(MODE_MANUAL):
                        # A refused mode switch normally means the MCU is still
                        # latched in E-STOP.  Do not clear the software latch here.
                        self.estopped = True
                        return False
                    self.estopped = False
                    return True
            except (BridgeError, TypeError, ValueError) as exc:
                self.last_error = str(exc)

            seq += 1
            time.sleep(0.15)

        self.online = False
        return False

    def ensure_online(self) -> bool:
        now = time.monotonic()

        if self.online and (now - self._last_rx) > self.cfg.telemetry_timeout_s:
            self.online = False
            self.last_error = "telemetry timeout"

        if not self.online and (now - self._last_connect_attempt) >= 1.0:
            self._last_connect_attempt = now
            self.connect(timeout=0.12)

        return self.online

    def _write_mode(self, mode: int) -> bool:
        try:
            reply = self._call("set_mode", int(mode))
            code = int(reply)
        except BridgeError as exc:
            self.record_error(exc)
            return False
        except (TypeError, ValueError) as exc:
            self.last_error = f"set_mode({int(mode)}) invalid reply: {exc}"
            return False
        if code != 0:
            self.last_error = f"set_mode({int(mode)}) returned {code}"
            return False
        return True

    def on_telemetry(self, csv: object) -> None:
        """Registered with Bridge.provide("qcar_telemetry", ...)."""
        frame = Telemetry.parse(csv)
        if frame is None:
            return

        frame.timestamp = time.monotonic()
        with self._lock:
            self.telemetry = frame

        self._last_rx = frame.timestamp
        self.online = True
        self.estopped = frame.estop

    # ------------------------------------------------------------------
    # Status for the Web UI
    # ------------------------------------------------------------------
    def telemetry_dict(self) -> dict:
        data = self.telemetry.as_dict()
        data["online"] = self.online
        data["estopped"] = self.estopped
        data["error"] = self.last_error
        return data

    def status(self) -> dict:
        return {
            "online": self.online,
            "estopped": self.estopped,
            "mode": self.telemetry.mode,
            "mode_name": self.telemetry.mode_name,
            "error": self.last_error,
        }
