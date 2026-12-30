"""Local motion-safety defaults and gating for the Qcar body."""

from __future__ import annotations

FRONT_GUARD_ENABLED = True
FRONT_GUARD_MM = 300
CLIFF_PROTECTION_ENABLED = True
CLIFF_GRAY_LOW = 5

# The lab Qcar often reports vbat_mv=0 / no_battery over USB. Allow motion so
# bench tests work; set True for a deployment that must refuse without a battery.
REQUIRE_BATTERY = False


def motion_block_reason(
    *,
    online: bool,
    estopped: bool,
    telemetry,
    cliff_enabled: bool,
    cliff_gray_low: float,
    require_battery: bool,
) -> str:
    """Return the first reason motion must be blocked, or an empty string."""
    if telemetry is None or not online:
        return "offline"
    if estopped or getattr(telemetry, "estop", False):
        return "estop"
    if require_battery and getattr(telemetry, "no_battery", False):
        return "no_battery"

    gray = getattr(telemetry, "gray", None)
    if cliff_enabled and gray is not None:
        try:
            if any(int(value) < cliff_gray_low for value in gray[:3]):
                return "cliff"
        except (TypeError, ValueError):
            pass
    return ""


__all__ = [
    "CLIFF_GRAY_LOW",
    "CLIFF_PROTECTION_ENABLED",
    "FRONT_GUARD_ENABLED",
    "FRONT_GUARD_MM",
    "REQUIRE_BATTERY",
    "motion_block_reason",
]
