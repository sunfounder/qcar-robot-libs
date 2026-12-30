"""Force the UNO Q CSI camera to stream colour instead of luma-only.

App Lab 0.15.0's CSICamera opens libcamerasrc with size-only caps; on this
board libcamera then negotiates R8 (luma only) and the preview turns gray.
Pinning ``format=NV12`` together with the size and frame rate in the same caps
filter makes the OPE ISP path run and keeps colour.

The simple IPA's AE/AWB flags have no visible effect on this board, so the
pipeline also applies a small native videobalance lift (brightness/contrast/
saturation) to compensate for the dark output. The patch is applied to the CSI
camera class before the camera is started; it is a no-op for non-CSI cameras
and falls back to the stock app pipeline if NV12 cannot be opened.
"""

from __future__ import annotations

COLOR_FORMAT = "NV12"   # format that keeps the colour ISP path alive
BRIGHTNESS = 0.15       # videobalance brightness lift (-1..1)
CONTRAST = 1.05         # videobalance contrast
SATURATION = 1.3        # videobalance saturation (>1 restores colour)


def _open_color_pipeline(
    self,
    brightness: float = BRIGHTNESS,
    contrast: float = CONTRAST,
    saturation: float = SATURATION,
) -> None:
    """Open the CSI camera with an NV12 colour pipeline and a brightness lift."""
    import cv2

    self._close_camera()
    width, height = 1280, 720
    if self.resolution and self.resolution[0] and self.resolution[1]:
        width, height = self.resolution

    source = self._backend.gstreamer_source(self._camera_id)
    gstreamer_pipeline = (
        f"{source} ae-enable=true awb-enable=true ! "
        f"video/x-raw,format={COLOR_FORMAT},width={width},height={height},"
        f"framerate={self.fps}/1 ! "
        "videoconvert ! "
        "video/x-raw,format=BGR ! "
        f"videobalance brightness={brightness} contrast={contrast} "
        f"saturation={saturation} ! "
        "appsink drop=true max-buffers=1"
    )

    try:
        previous_log_level = cv2.utils.logging.getLogLevel()
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
        try:
            self._cap = cv2.VideoCapture(gstreamer_pipeline, cv2.CAP_GSTREAMER)
        finally:
            cv2.utils.logging.setLogLevel(previous_log_level)

        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open camera {self.name}")

        ret, frame = self._cap.read()
        if not ret or frame is None:
            raise RuntimeError(f"Read test failed for camera {self.name}")

        if self.resolution and self.resolution[0] and self.resolution[1]:
            actual_height, actual_width = frame.shape[:2]
            if actual_width != self.resolution[0] or actual_height != self.resolution[1]:
                self.logger.warning(
                    f"Camera {self.name} resolution set to {actual_width}x{actual_height} "
                    f"instead of requested {self.resolution[0]}x{self.resolution[1]}"
                )
                self.resolution = (actual_width, actual_height)

        self._set_status("connected", {"camera_name": self.name, "camera_path": self.csi_path})
    except Exception as e:
        self.logger.error(f"Unexpected error opening camera {self.name}: {e}")
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        raise


def enable_color_output(
    camera,
    brightness: float = BRIGHTNESS,
    contrast: float = CONTRAST,
    saturation: float = SATURATION,
) -> bool:
    """Open the CSI camera in colour; return True when the class was patched.

    Returns False when the peripheral is not a CSI camera or its module is
    unavailable.
    """
    try:
        from arduino.app_peripherals.camera.csi_camera import CSICamera
    except Exception:
        return False

    if not isinstance(camera, CSICamera):
        return False

    cls = type(camera)
    if getattr(cls, "_qcar_color_patch", False):
        return True

    original_open = cls._open_camera

    def open_color(self):
        try:
            return _open_color_pipeline(self, brightness, contrast, saturation)
        except Exception as exc:
            # Keep the camera usable by retrying with the stock pipeline.
            self.logger.warning(f"colour pipeline failed ({exc}); falling back")
            return original_open(self)

    cls._open_camera = open_color
    cls._qcar_color_patch = True
    return True
