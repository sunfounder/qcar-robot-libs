"""Qcar configuration defaults.

Keep the tuning values in one place so the Web UI / behaviours can read them.
"""

from dataclasses import dataclass


@dataclass
class QCarConfig:
    # Motion
    max_speed_mm_s: int = 600
    max_yaw_mrad_s: int = 2500
    track_width_mm: int = 150
    command_hz: int = 20
    telemetry_timeout_s: float = 1.0
    default_scale: float = 0.6

    # Pan-tilt, in the same convention as Neo (-90..90 / -55..90)
    pan_min: int = -90
    pan_max: int = 90
    tilt_min: int = -55
    tilt_max: int = 90
    pan_offset: int = 0
    tilt_offset: int = 0

    # Camera
    camera_interval_s: float = 0.25
    camera_quality: int = 65
    camera_flip_vertical: bool = False

    # Status strip (D7, 16x WS2812): one static colour per robot state.
    led_status_enabled: bool = True
