# qcar_vision

Minimal camera library for the Arduino UNO Q. The current release provides a colour CSI
camera wrapper; detection and model integration are future extensions.

## Install

```bash
python -m pip install -e ./libs/qcar_vision
# optional, for Vision.latest_jpeg() outside App Lab:
python -m pip install -e "./libs/qcar_vision[opencv]"
```

Distribution name: `qcar-vision`; import name: `qcar_vision`.

## Quick start

```python
from qcar_vision import Vision

vision = Vision(resolution=(640, 480), fps=10, jpeg_quality=80)
vision.start()
frame = vision.capture()       # BGR numpy array
jpeg = vision.latest_jpeg()    # bytes, or None when no frame is available
vision.stop()
```

`Vision` can also be used as a context manager:

```python
with Vision() as vision:
    jpeg = vision.latest_jpeg()
```

## Colour pipeline

`qcar_vision.camera_color` contains the App Lab 0.15.x colour fix: the CSI pipeline pins NV12
(so libcamera does not negotiate grayscale R8) and applies a small native brightness
correction. `Vision.start()` applies it before opening the camera.

## Notes

- The package uses `arduino.app_peripherals.camera.Camera` from the Arduino App Lab
  Python runtime. The supplied `camera` argument can be a fake camera for tests.
- OpenCV is optional at import time; `capture()` works without it, while `latest_jpeg()`
  needs OpenCV.
- The import name `qcar_vision` overlaps with SunFounder's Raspberry Pi vision package; avoid
  installing both in the same Python environment unless intentional.
- Face, colour, object, QR and other detectors are not implemented in this first release.

## Tests

```bash
python -m unittest discover -s libs/qcar_vision/tests
```
