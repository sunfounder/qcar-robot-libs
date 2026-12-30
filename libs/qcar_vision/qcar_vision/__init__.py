"""qcar_vision: camera and vision helpers for the Arduino UNO Q.

The first release provides colour camera capture. Detection/model integration
will be added on top of :class:`Vision` without changing the public API.
"""

__version__ = "0.1.0"

from .vision import Vision, VisionError

__all__ = ["Vision", "VisionError", "__version__"]
