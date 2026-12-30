"""Bridge transport for the Qcar MCU sketch.

The Arduino App Lab runtime is imported lazily so this package can be imported
and unit-tested on a normal Python installation. On a board, the sketch has to
implement the commands used by :class:`qcar_hardware.QCar`.
"""

from __future__ import annotations


class BridgeError(RuntimeError):
    """Raised when a Bridge call fails."""


class BridgeClient:
    """Thin wrapper around ``arduino.app_utils.Bridge``."""

    def __init__(self) -> None:
        self.last_error = ""

    def call(self, name: str, *args):
        try:
            from arduino.app_utils import Bridge
        except Exception as exc:  # noqa: BLE001 - give a useful error instead of an ImportError
            self.last_error = f"{name}: App Lab Bridge unavailable ({exc})"
            raise BridgeError(self.last_error) from exc

        try:
            return Bridge.call(name, *args)
        except Exception as exc:  # noqa: BLE001 - surface the original message
            self.last_error = f"{name}: {exc}"
            raise BridgeError(self.last_error) from exc

    def provide(self, name: str, handler) -> None:
        try:
            from arduino.app_utils import Bridge
        except Exception as exc:  # noqa: BLE001
            raise BridgeError(f"{name}: App Lab Bridge unavailable ({exc})") from exc
        Bridge.provide(name, handler)
