"""Expression presets for the Qcar body.

These settings are generic expressive states (LED colours, head motion and
wheel liveliness), not voice- or LLM-specific logic.
"""

from __future__ import annotations

IDLE = "idle"
LISTENING = "listening"
THINKING = "thinking"
SPEAKING = "speaking"
ERROR = "error"

# (r, g, b, brightness %) for the 16-LED strip.
LED_COLORS = {
    IDLE: (0, 40, 110, 12),          # dim blue
    LISTENING: (120, 45, 255, 40),   # violet
    THINKING: (255, 150, 0, 32),     # gold
    SPEAKING: (0, 190, 140, 32),     # teal
    ERROR: (255, 0, 0, 55),          # red
}

# Head motion (degrees, Neo convention: pan + = left, tilt + = up).
SERVO_UPDATE_S = 0.08
LISTEN_PAN_AMP_DEG = 22.0
LISTEN_PAN_PERIOD_S = 4.2
LISTEN_TILT_AMP_DEG = 6.0
LISTEN_TILT_PERIOD_S = 2.6
SPEAK_PAN_AMP_DEG = 7.0
SPEAK_PAN_PERIOD_S = 3.6
SPEAK_TILT_AMP_DEG = 8.0
SPEAK_TILT_PERIOD_S = 1.25
THINK_PAN_DEG = 10.0
THINK_TILT_DEG = 8.0

# Voice LED overrides (until "lights on" / stop all).
LED_VOICE_BRIGHTNESS = 60
LED_BRIGHTNESS_STEP = 10

# Gimbal overrides hold their pose briefly, then liveliness resumes.
GIMBAL_HOLD_S = 8.0
GIMBAL_PAN_STEP_DEG = 15.0
GIMBAL_TILT_STEP_DEG = 10.0
GIMBAL_SCAN_AMPLITUDE_DEG = 30.0
GIMBAL_SCAN_PERIOD_S = 3.6
GIMBAL_SCAN_DURATION_S = 6.0

# Small in-place "alive" wheel wiggle: left/right yaw alternating, net zero.
ALIVE_WHEELS_ENABLED = True
ALIVE_SWAY_PWM = 120
ALIVE_SWAY_STEP_S = 0.18
ALIVE_LISTEN_PERIOD_S = 5.0
ALIVE_SPEAK_PERIOD_S = 3.5
ALIVE_FIRST_DELAY_S = 1.2

__all__ = [
    "ERROR",
    "GIMBAL_HOLD_S",
    "GIMBAL_PAN_STEP_DEG",
    "GIMBAL_SCAN_AMPLITUDE_DEG",
    "GIMBAL_SCAN_DURATION_S",
    "GIMBAL_SCAN_PERIOD_S",
    "GIMBAL_TILT_STEP_DEG",
    "IDLE",
    "LED_BRIGHTNESS_STEP",
    "LED_COLORS",
    "LED_VOICE_BRIGHTNESS",
    "LISTENING",
    "LISTEN_PAN_AMP_DEG",
    "LISTEN_PAN_PERIOD_S",
    "LISTEN_TILT_AMP_DEG",
    "LISTEN_TILT_PERIOD_S",
    "SERVO_UPDATE_S",
    "SPEAKING",
    "SPEAK_PAN_AMP_DEG",
    "SPEAK_PAN_PERIOD_S",
    "SPEAK_TILT_AMP_DEG",
    "SPEAK_TILT_PERIOD_S",
    "THINKING",
    "THINK_PAN_DEG",
    "THINK_TILT_DEG",
    "ALIVE_FIRST_DELAY_S",
    "ALIVE_LISTEN_PERIOD_S",
    "ALIVE_SPEAK_PERIOD_S",
    "ALIVE_SWAY_PWM",
    "ALIVE_SWAY_STEP_S",
    "ALIVE_WHEELS_ENABLED",
]
