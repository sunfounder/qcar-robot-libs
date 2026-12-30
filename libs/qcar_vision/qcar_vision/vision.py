"""Minimal colour CSI camera wrapper for the Arduino UNO Q.

This is the first building block of the planned ``qcar_vision`` package. It focuses on
reliable colour camera capture; object detection and model integration are
future extensions.
"""

from __future__ import annotations

import threading

try:
    import cv2
except Exception:  # noqa: BLE001 - capture works without OpenCV; JPEG needs it
    cv2 = None


class VisionError(RuntimeError):
    """Raised when a camera operation cannot be completed."""


class Vision:
    """Start, capture and stop the UNO Q CSI camera.

    Args:
        camera: Optional camera object to use instead of creating one. The
            object must provide ``start()``, ``stop()`` and ``capture()``.
        resolution: Captured frame resolution when creating the camera.
        fps: Camera frame rate when creating the camera.
        jpeg_quality: JPEG quality used by :meth:`latest_jpeg`.
    """

    def __init__(
        self,
        camera=None,
        *,
        resolution=(640, 480),
        fps=10,
        jpeg_quality=80,
    ) -> None:
        self.camera = camera
        self.resolution = tuple(resolution)
        self.fps = fps
        self.jpeg_quality = max(1, min(100, int(jpeg_quality)))
        self._started = False
        self._lock = threading.Lock()

    def start(self):
        """Open the camera and apply the colour pipeline; returns ``self``."""
        with self._lock:
            if self._started:
                return self
            if self.camera is None:
                from arduino.app_peripherals.camera import Camera

                self.camera = Camera(resolution=self.resolution, fps=self.fps)

            # App Lab 0.15.x otherwise negotiates a grayscale R8 stream.
            try:
                from .camera_color import enable_color_output

                enable_color_output(self.camera)
            except Exception:  # noqa: BLE001 - keep the stock pipeline as fallback
                pass

            self.camera.start()
            self._started = True
            return self

    def capture(self):
        """Return one BGR frame, or ``None`` when the camera is not ready."""
        with self._lock:
            started = self._started
            camera = self.camera
        if not started or camera is None:
            return None
        return camera.capture()

    def latest_jpeg(self):
        """Return the current frame encoded as JPEG bytes, or ``None``."""
        frame = self.capture()
        if frame is None:
            return None
        if cv2 is None:
            raise VisionError("OpenCV is required for JPEG encoding.")
        ok, encoded = cv2.imencode(
            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
        )
        if not ok:
            return None
        return encoded.tobytes()

    def stop(self) -> None:
        """Stop the camera if this object started it."""
        with self._lock:
            if self._started and self.camera is not None:
                self.camera.stop()
            self._started = False

    def close(self) -> None:
        """Alias for :meth:`stop`."""
        self.stop()

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()
