"""Open-loop motion settings and conversions for the Qcar body."""

from __future__ import annotations

# Nominal pivot rate and duration: about 90 degrees at 50% power.
TURN_YAW_MRAD_S = 1700
TURN_DURATION_S = 1.0

DEFAULT_MOTION_POWER = 50
MOVE_MAX_MM_S = 600.0
YAW_MAX_MRAD_S = 2500.0
MAX_TURN_ANGLE_DEG = 360.0
MAX_MOTION_S = 30.0


def clamp_seconds(seconds: float) -> float:
    return max(0.05, min(MAX_MOTION_S, float(seconds)))


def yaw_for_power(power: float, cfg=None) -> float:
    yaw = TURN_YAW_MRAD_S * (power / 50.0)
    max_yaw = float(getattr(cfg, "max_yaw_mrad_s", YAW_MAX_MRAD_S))
    return max(0.0, min(YAW_MAX_MRAD_S, max_yaw, yaw))


def forward_speed(power: float, cfg=None) -> float:
    max_speed = float(getattr(cfg, "max_speed_mm_s", MOVE_MAX_MM_S))
    return max(0.0, max_speed * (power / 100.0))


__all__ = [
    "DEFAULT_MOTION_POWER",
    "MAX_MOTION_S",
    "MAX_TURN_ANGLE_DEG",
    "MOVE_MAX_MM_S",
    "TURN_DURATION_S",
    "TURN_YAW_MRAD_S",
    "YAW_MAX_MRAD_S",
    "clamp_seconds",
    "forward_speed",
    "yaw_for_power",
]
