"""Tests for the minimal qcar_vision camera wrapper (no hardware, no OpenCV)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "qcar_vision"))

import qcar_vision.vision as vision_module  # noqa: E402
from qcar_vision import Vision  # noqa: E402


class FakeCamera:
    def __init__(self, frame=b"frame"):
        self.frame = frame
        self.started = False
        self.stopped = False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def capture(self):
        return self.frame if self.started else None


class FakeCv2:
    IMWRITE_JPEG_QUALITY = 1

    @staticmethod
    def imencode(ext, frame, params):
        return True, type("Encoded", (), {"tobytes": staticmethod(lambda: b"jpeg")})()


class VisionTests(unittest.TestCase):
    def test_start_capture_stop_with_injected_camera(self):
        camera = FakeCamera()
        vision = Vision(camera)
        self.assertIs(vision.start(), vision)
        self.assertTrue(camera.started)
        self.assertEqual(vision.capture(), b"frame")
        vision.stop()
        self.assertTrue(camera.stopped)
        self.assertIsNone(vision.capture())

    def test_latest_jpeg_uses_injected_camera_and_cv2(self):
        camera = FakeCamera()
        vision = Vision(camera, jpeg_quality=55)
        vision.start()
        old = vision_module.cv2
        vision_module.cv2 = FakeCv2
        try:
            self.assertEqual(vision.latest_jpeg(), b"jpeg")
        finally:
            vision_module.cv2 = old
            vision.stop()

    def test_context_manager(self):
        camera = FakeCamera()
        with Vision(camera) as vision:
            self.assertTrue(camera.started)
            self.assertEqual(vision.capture(), b"frame")
        self.assertTrue(camera.stopped)

    def test_requires_opencv_for_jpeg(self):
        camera = FakeCamera()
        vision = Vision(camera)
        vision.start()
        old = vision_module.cv2
        vision_module.cv2 = None
        try:
            with self.assertRaises(vision_module.VisionError):
                vision.latest_jpeg()
        finally:
            vision_module.cv2 = old
            vision.stop()


if __name__ == "__main__":
    unittest.main()
