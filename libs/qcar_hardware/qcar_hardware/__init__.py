"""qcar_hardware: Python hardware API for the Arduino UNO Q Qcar.

The low-level components can be used directly. :class:`QCar` is the
backward-compatible facade that composes them and keeps the original API.
"""

__version__ = "0.1.0"

from .bridge import BridgeClient, BridgeError
from .config import QCarConfig
from .device import (
    MODE_ESTOP,
    MODE_FAULT,
    MODE_IDLE,
    MODE_MANUAL,
    QCarDevice,
)
from .led import LEDStrip
from .motor import Motors
from .robot import QCar
from .safety import SafetyGuard
from .sensors import Battery, Grayscale, Sensors, Ultrasonic
from .servo import PanTilt
from .telemetry import Telemetry

__all__ = [
    "Battery",
    "BridgeClient",
    "BridgeError",
    "Grayscale",
    "LEDStrip",
    "MODE_ESTOP",
    "MODE_FAULT",
    "MODE_IDLE",
    "MODE_MANUAL",
    "Motors",
    "PanTilt",
    "QCar",
    "QCarConfig",
    "QCarDevice",
    "SafetyGuard",
    "Sensors",
    "Telemetry",
    "Ultrasonic",
    "__version__",
]
