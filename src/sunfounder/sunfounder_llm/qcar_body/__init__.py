"""qcar_body: high-level body controller for the Arduino UNO Q Qcar.

The library builds on :mod:`qcar_hardware` and provides bounded motion, LED,
gimbal, sensor and safety helpers. It is independent of the voice/LLM app.

Modules:
    car.py         - UnoQCar high-level controller
    motion.py      - open-loop motion limits and conversions
    safety.py      - local motion-safety defaults and gating
    expressive.py  - LED/head/wheel expression presets
"""

__version__ = "0.1.0"

from . import expressive as _expressive
from . import motion as _motion
from . import safety as _safety
from .car import RobotBody, UnoQCar
from .expressive import *
from .motion import *
from .safety import *

__all__ = [
    "UnoQCar",
    "RobotBody",
    *_expressive.__all__,
    *_motion.__all__,
    *_safety.__all__,
]
