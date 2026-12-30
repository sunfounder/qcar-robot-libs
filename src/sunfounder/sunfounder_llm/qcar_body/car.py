"""High-level body controller for the Arduino UNO Q Qcar robot.

The class composes the low-level :class:`qcar_hardware.QCar` API into reusable
robot behaviour:

* LED colour for a conversation or expression state (idle / listening /
  thinking / speaking / error);
* a gentle pan-tilt scan while listening and small nods while speaking;
* occasional low-power wheel wiggles (in place, net zero) so the robot feels
  alive without travelling;
* short, bounded turns and moves (open loop: no IMU/encoder feedback).

All motion is bounded here and the MCU watchdog / E-STOP remain in charge.
No App Lab imports and no real Qcar import at module load, so the class can be
unit tested with a fake car.
"""

from __future__ import annotations

import math
import threading
import time

from .expressive import (
    ALIVE_FIRST_DELAY_S,
    ALIVE_LISTEN_PERIOD_S,
    ALIVE_SPEAK_PERIOD_S,
    ALIVE_SWAY_PWM,
    ALIVE_SWAY_STEP_S,
    ALIVE_WHEELS_ENABLED,
    ERROR,
    GIMBAL_HOLD_S,
    GIMBAL_PAN_STEP_DEG,
    GIMBAL_SCAN_AMPLITUDE_DEG,
    GIMBAL_SCAN_DURATION_S,
    GIMBAL_SCAN_PERIOD_S,
    GIMBAL_TILT_STEP_DEG,
    IDLE,
    LED_BRIGHTNESS_STEP,
    LED_COLORS,
    LED_VOICE_BRIGHTNESS,
    LISTENING,
    LISTEN_PAN_AMP_DEG,
    LISTEN_PAN_PERIOD_S,
    LISTEN_TILT_AMP_DEG,
    LISTEN_TILT_PERIOD_S,
    SERVO_UPDATE_S,
    SPEAKING,
    SPEAK_PAN_AMP_DEG,
    SPEAK_PAN_PERIOD_S,
    SPEAK_TILT_AMP_DEG,
    SPEAK_TILT_PERIOD_S,
    THINKING,
    THINK_PAN_DEG,
    THINK_TILT_DEG,
)
from .motion import (
    DEFAULT_MOTION_POWER,
    MAX_MOTION_S,
    MAX_TURN_ANGLE_DEG,
    MOVE_MAX_MM_S,
    TURN_DURATION_S,
    TURN_YAW_MRAD_S,
    YAW_MAX_MRAD_S,
    clamp_seconds,
    forward_speed,
    yaw_for_power,
)
from .safety import (
    CLIFF_GRAY_LOW,
    CLIFF_PROTECTION_ENABLED,
    FRONT_GUARD_ENABLED,
    FRONT_GUARD_MM,
    REQUIRE_BATTERY,
    motion_block_reason,
)


class UnoQCar:
    """State-coloured, mildly animated Qcar body with bounded motions."""

    def __init__(self, car=None, *, now=time.monotonic, log=print):
        if car is None:
            from ..qcar_hardware import QCar

            car = QCar()
        self.car = car
        self._now = now
        self._log = log
        self._lock = threading.RLock()
        self._state = IDLE
        self._state_t0 = now()
        self._was_online = False
        self._closed = False
        self._command = None          # explicit voice motion (turn)
        self._sway = None             # living wheel wiggle in progress
        self._next_sway_at = 0.0
        self._last_servo_at = -1.0
        self._last_servo = (None, None)
        self._wheels_paused = False
        self._last_refusal_reason = ""

        self._default_power = DEFAULT_MOTION_POWER
        self._front_guard_enabled = FRONT_GUARD_ENABLED
        self._front_guard_mm = FRONT_GUARD_MM
        self._cliff_enabled = CLIFF_PROTECTION_ENABLED
        self._cliff_gray_low = CLIFF_GRAY_LOW

        # Explicit voice overrides persist across conversation-state changes.
        self._led_override = None       # {"mode": solid|blink|off, ...}
        self._head_override = None      # (pan, tilt, hold_until)
        self._scan = None               # {"start", "until", "pan_amp", "period"}
        self.last_command_duration = None

    # --------------------------------------------------------------- lifecycle
    def start(self) -> bool:
        with self._lock:
            try:
                self.car.connect(timeout=0.6)
                online = bool(getattr(self.car, "online", False))
                if online and getattr(self.car, "estopped", False):
                    self._log("[BODY] MCU E-STOP is latched; clear it explicitly")
                self._apply_front_guard_locked()
                self._apply_active_led_locked()
                self._log(f"[BODY] Qcar MCU online: {online}")
                return online
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] start failed: {type(exc).__name__}: {exc}")
                return False

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def last_refusal_reason(self) -> str:
        with self._lock:
            return self._last_refusal_reason

    def set_state(self, state: str) -> None:
        if state not in LED_COLORS:
            state = IDLE
        with self._lock:
            if state == self._state:
                return
            self._state = state
            self._state_t0 = self._now()
            self._sway = None
            self._next_sway_at = self._now() + ALIVE_FIRST_DELAY_S
            self._apply_active_led_locked()
            if self._command is None:
                self._safe_stop_locked()
                if state == IDLE and self._head_override is None and self._scan is None:
                    self._center_head_locked()

    def stop_motion(self) -> None:
        """Stop wheels and any explicit command; LED state is left unchanged."""
        with self._lock:
            self._cancel_command_locked()
            self._sway = None
            self._next_sway_at = self._now() + ALIVE_FIRST_DELAY_S
            self._safe_stop_locked()

    def pause_liveliness_wheels(self) -> None:
        """Stop wheel wiggles while the microphone is hearing speech.

        The gimbal scan continues; this only keeps motor noise out of the
        utterance and keeps the car from twitching while it is being spoken to.
        """
        with self._lock:
            self._wheels_paused = True
            if self._sway is not None:
                self._sway = None
                if self._command is None:
                    self._safe_stop_locked()

    def resume_liveliness_wheels(self) -> None:
        with self._lock:
            self._wheels_paused = False
            self._next_sway_at = self._now() + ALIVE_FIRST_DELAY_S

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            self._cancel_command_locked()
            self._sway = None
            self._safe_stop_locked()
            try:
                self.car.leds_off()
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] leds_off failed: {exc}")

    # ------------------------------------------------------------------ actions
    @property
    def speed_percent(self) -> float:
        with self._lock:
            return self._default_power

    def set_speed(self, power: float) -> float:
        """Set the default voice motion power (0-100)."""
        value = max(0.0, min(100.0, float(power)))
        with self._lock:
            self._default_power = value
        return value

    def adjust_speed(self, delta: float) -> float:
        with self._lock:
            current = self._default_power
        return self.set_speed(current + float(delta))

    def _power_value(self, power) -> float:
        value = self._default_power if power is None else power
        try:
            return max(0.0, min(100.0, float(value)))
        except (TypeError, ValueError):
            return self._default_power

    def _yaw_for_power(self, power: float) -> float:
        return yaw_for_power(power, getattr(self.car, "cfg", None))

    def _forward_speed(self, power: float) -> float:
        return forward_speed(power, getattr(self.car, "cfg", None))

    @staticmethod
    def _clamp_seconds(seconds: float) -> float:
        return clamp_seconds(seconds)

    def _start_motion_locked(self, v: float, w: float, seconds, label: str):
        if self._command is not None:
            self._last_refusal_reason = "busy"
            self._log(f"[BODY] {label} refused (busy)")
            return None
        reason = self._motion_block_reason_locked()
        if reason:
            self._last_refusal_reason = reason
            self._log(f"[BODY] {label} refused ({reason}); {self._telemetry_summary_locked()}")
            return None
        self._last_refusal_reason = ""
        self._sway = None
        now = self._now()
        end = None if seconds is None else now + self._clamp_seconds(seconds)
        event = threading.Event()
        self._command = {
            "v": float(v),
            "w": float(w),
            "end": end,
            "event": event,
            "label": label,
        }
        self.last_command_duration = None if seconds is None else self._clamp_seconds(seconds)
        if end is None:
            self._log(f"[BODY] {label} started continuously: v={v:+.0f} w={w:+.0f}")
        else:
            self._log(
                f"[BODY] {label} started: {self._clamp_seconds(seconds):.2f}s "
                f"v={v:+.0f} w={w:+.0f}"
            )
        return event

    def request_turn(self, direction: str, *, duration=None, speed=None, angle_deg=None, power=None):
        """Start an in-place turn; return an Event set when it ends.

        Defaults to the legacy behaviour: 50% power for 1 second (about 90
        degrees open-loop). ``angle_deg`` estimates the duration from the yaw
        rate. Returns None if busy or if local motion safety blocks the move.
        """
        if direction not in ("left", "right"):
            return None
        with self._lock:
            pct = self._power_value(power)
            if speed is not None:
                yaw = max(0.0, float(speed))
            else:
                yaw = self._yaw_for_power(pct)
            if yaw <= 0:
                self._last_refusal_reason = "zero_speed"
                self._log("[BODY] turn refused (speed is zero)")
                return None
            if angle_deg is not None:
                angle = max(1.0, min(MAX_TURN_ANGLE_DEG, abs(float(angle_deg))))
                # ``yaw`` is in mrad/s, so convert the requested radians by 1000.
                seconds = math.radians(angle) * 1000.0 / yaw
            elif duration is not None:
                seconds = float(duration)
            else:
                seconds = TURN_DURATION_S
            w = yaw if direction == "left" else -yaw
            return self._start_motion_locked(0.0, w, seconds, f"turn {direction}")

    def request_move(self, direction: str, *, power=None, duration=None, distance_cm=None):
        """Start a linear forward/backward move.

        If neither duration nor distance is given the move continues until
        motion.stop / motion.estop, as in the voice action convention.
        """
        if direction not in ("forward", "backward"):
            return None
        with self._lock:
            pct = self._power_value(power)
            if pct <= 0:
                self._last_refusal_reason = "zero_speed"
                self._log(f"[BODY] move {direction} refused (speed is zero)")
                return None
            speed = self._forward_speed(pct)
            v = speed if direction == "forward" else -speed
            if duration is not None:
                seconds = float(duration)
            elif distance_cm is not None:
                seconds = max(0.05, abs(float(distance_cm)) * 10.0 / speed)
            else:
                seconds = None
            return self._start_motion_locked(v, 0.0, seconds, f"move {direction}")

    def request_arc(self, direction: str, *, power=None, duration=None, distance_cm=None):
        """Drive while turning (curve left / curve right)."""
        if direction not in ("left", "right"):
            return None
        with self._lock:
            pct = self._power_value(power)
            if pct <= 0:
                self._last_refusal_reason = "zero_speed"
                self._log(f"[BODY] curve {direction} refused (speed is zero)")
                return None
            speed = self._forward_speed(pct)
            yaw = self._yaw_for_power(pct) * 0.5
            w = yaw if direction == "left" else -yaw
            if duration is not None:
                seconds = float(duration)
            elif distance_cm is not None:
                seconds = max(0.05, abs(float(distance_cm)) * 10.0 / speed)
            else:
                seconds = None
            return self._start_motion_locked(speed, w, seconds, f"curve {direction}")

    # --------------------------------------------------------- simple public API
    def connect(self) -> bool:
        """Connect to the Qcar MCU (alias for :meth:`start`)."""
        return self.start()

    def forward(self, power=None, duration=None, distance_cm=None):
        """Drive forward; see :meth:`request_move` for timing semantics."""
        return self.request_move(
            "forward", power=power, duration=duration, distance_cm=distance_cm
        )

    def backward(self, power=None, duration=None, distance_cm=None):
        """Drive backward; see :meth:`request_move` for timing semantics."""
        return self.request_move(
            "backward", power=power, duration=duration, distance_cm=distance_cm
        )

    def turn_left(self, power=None, duration=None, angle_deg=None):
        """Turn in place to the left; see :meth:`request_turn`."""
        return self.request_turn(
            "left", power=power, duration=duration, angle_deg=angle_deg
        )

    def turn_right(self, power=None, duration=None, angle_deg=None):
        """Turn in place to the right; see :meth:`request_turn`."""
        return self.request_turn(
            "right", power=power, duration=duration, angle_deg=angle_deg
        )

    def arc_left(self, power=None, duration=None, distance_cm=None):
        """Drive while turning left; see :meth:`request_arc`."""
        return self.request_arc(
            "left", power=power, duration=duration, distance_cm=distance_cm
        )

    def arc_right(self, power=None, duration=None, distance_cm=None):
        """Drive while turning right; see :meth:`request_arc`."""
        return self.request_arc(
            "right", power=power, duration=duration, distance_cm=distance_cm
        )

    def status(self) -> dict:
        """Return the body/telemetry snapshot (alias for :meth:`voice_status`)."""
        return self.voice_status()

    def stop_all(self) -> None:
        """Stop every local motion/scan/gimbal action (E-STOP stays latched)."""
        with self._lock:
            self.stop_motion()
            self._scan = None
            self._head_override = None
            self._center_head_locked()

    def emergency_stop(self) -> bool:
        with self._lock:
            self._cancel_command_locked()
            self._sway = None
            self._safe_stop_locked()
            try:
                ok = bool(self.car.estop(True))
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] estop failed: {type(exc).__name__}: {exc}")
                ok = False
            if not ok:
                self._last_refusal_reason = "estop failed"
                self._log("[BODY] emergency stop failed")
                return False
            self._last_refusal_reason = "estop"
            self._log("[BODY] emergency stop engaged")
            return True

    def clear_emergency_stop(self) -> bool:
        with self._lock:
            try:
                ok = bool(self.car.estop(False))
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] clear estop failed: {type(exc).__name__}: {exc}")
                return False
            if not ok:
                self._log("[BODY] clear emergency stop failed")
                return False
            self._last_refusal_reason = ""
            self._log("[BODY] emergency stop cleared")
            return True

    # -------------------------------------------------------------- motion safety
    def set_front_guard(self, enabled: bool, distance_cm=None) -> bool:
        with self._lock:
            self._front_guard_enabled = bool(enabled)
            if distance_cm is not None:
                self._front_guard_mm = max(100, min(1000, int(round(float(distance_cm) * 10))))
            return self._apply_front_guard_locked()

    def set_guard_distance(self, distance_cm: float) -> bool:
        with self._lock:
            self._front_guard_mm = max(100, min(1000, int(round(float(distance_cm) * 10))))
            return self._apply_front_guard_locked()

    def _apply_front_guard_locked(self) -> bool:
        method = getattr(self.car, "set_auto_guard", None)
        if not callable(method):
            return False
        try:
            result = method(self._front_guard_mm, self._front_guard_enabled)
            return bool(result) if result is not None else True
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] set_auto_guard failed: {type(exc).__name__}: {exc}")
            return False

    def set_cliff_protection(self, enabled: bool) -> None:
        with self._lock:
            self._cliff_enabled = bool(enabled)

    def set_cliff_threshold(self, threshold: float) -> int:
        with self._lock:
            self._cliff_gray_low = max(0, min(1023, int(round(float(threshold)))))
            return self._cliff_gray_low

    # ------------------------------------------------------------------- LEDs
    def _apply_active_led_locked(self) -> None:
        override = self._led_override
        if override is None:
            self._apply_led_locked(self._state)
            return
        mode = override.get("mode")
        try:
            if mode == "off":
                self.car.leds_off()
            elif mode == "blink":
                self.car.set_led_blink(
                    override["r"],
                    override["g"],
                    override["b"],
                    override["brightness"],
                    override["period_ms"],
                )
            else:
                self.car.set_leds(
                    override["r"],
                    override["g"],
                    override["b"],
                    override["brightness"],
                )
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] voice LED failed: {type(exc).__name__}: {exc}")

    def _current_led_locked(self) -> tuple[int, int, int, int]:
        override = self._led_override
        if override and override.get("mode") in ("solid", "blink"):
            return (
                int(override.get("r", 0)),
                int(override.get("g", 0)),
                int(override.get("b", 0)),
                int(override.get("brightness", LED_VOICE_BRIGHTNESS)),
            )
        return tuple(int(v) for v in LED_COLORS.get(self._state, LED_COLORS[IDLE]))

    def set_led_color(self, r: int, g: int, b: int, brightness=None) -> tuple[int, int, int, int]:
        bright = LED_VOICE_BRIGHTNESS if brightness is None else max(0, min(100, int(round(float(brightness)))))
        with self._lock:
            self._led_override = {
                "mode": "solid",
                "r": max(0, min(255, int(r))),
                "g": max(0, min(255, int(g))),
                "b": max(0, min(255, int(b))),
                "brightness": bright,
            }
            self._apply_active_led_locked()
            return self._current_led_locked()

    def set_led_blink(
        self,
        r=None,
        g=None,
        b=None,
        brightness=None,
        period_ms: int = 500,
    ) -> int:
        with self._lock:
            base_r, base_g, base_b, base_brightness = self._current_led_locked()
            rr = base_r if r is None else max(0, min(255, int(r)))
            gg = base_g if g is None else max(0, min(255, int(g)))
            bb = base_b if b is None else max(0, min(255, int(b)))
            bright = base_brightness if brightness is None else max(0, min(100, int(round(float(brightness)))))
            period = max(100, min(5000, int(period_ms)))
            self._led_override = {
                "mode": "blink",
                "r": rr,
                "g": gg,
                "b": bb,
                "brightness": bright,
                "period_ms": period,
            }
            self._apply_active_led_locked()
            return period

    def adjust_led_brightness(self, *, delta=None, brightness=None) -> int:
        with self._lock:
            base_r, base_g, base_b, current = self._current_led_locked()
            if brightness is not None:
                value = int(round(float(brightness)))
            elif delta is not None:
                value = current + int(round(float(delta)))
            else:
                value = current
            value = max(0, min(100, value))
            if value == 0:
                self.leds_off()
                return 0
            mode = self._led_override.get("mode") if self._led_override else "solid"
            if mode == "blink":
                self._led_override = {
                    "mode": "blink",
                    "r": base_r,
                    "g": base_g,
                    "b": base_b,
                    "brightness": value,
                    "period_ms": self._led_override.get("period_ms", 500),
                }
            else:
                self._led_override = {
                    "mode": "solid",
                    "r": base_r,
                    "g": base_g,
                    "b": base_b,
                    "brightness": value,
                }
            self._apply_active_led_locked()
            return value

    def leds_off(self) -> None:
        with self._lock:
            self._led_override = {"mode": "off"}
            self._apply_active_led_locked()

    def leds_on(self) -> None:
        with self._lock:
            self._led_override = None
            self._apply_active_led_locked()

    def led_test(self) -> bool:
        with self._lock:
            # The MCU self-test blocks the control loop for ~1.5 s; stop motion
            # first instead of letting the watchdog decide where to coast.
            self._cancel_command_locked()
            self._sway = None
            self._safe_stop_locked()
            try:
                self.car.led_test()
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] LED test failed: {type(exc).__name__}: {exc}")
                return False
            self._apply_active_led_locked()
            self._log("[BODY] LED self-test complete")
            return True

    # ------------------------------------------------------------------ gimbal
    def _gimbal_limits_locked(self) -> tuple[float, float, float, float]:
        cfg = getattr(self.car, "cfg", None)
        return (
            float(getattr(cfg, "pan_min", -90)),
            float(getattr(cfg, "pan_max", 90)),
            float(getattr(cfg, "tilt_min", -55)),
            float(getattr(cfg, "tilt_max", 90)),
        )

    def _send_head_locked(self, pan: float, tilt: float, now: float) -> bool:
        if now - self._last_servo_at < SERVO_UPDATE_S:
            return False
        last_pan, last_tilt = self._last_servo
        if last_pan is not None and abs(pan - last_pan) < 0.3 and abs(tilt - last_tilt) < 0.3:
            return False
        try:
            self.car.set_cam(pan, tilt)
            self._last_servo = (pan, tilt)
            self._last_servo_at = now
            return True
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] set_cam failed: {type(exc).__name__}: {exc}")
            return False

    def _current_head_locked(self) -> tuple[float, float]:
        override = self._head_override
        if override is not None:
            return float(override[0]), float(override[1])
        last_pan, last_tilt = self._last_servo
        if last_pan is not None and last_tilt is not None:
            return float(last_pan), float(last_tilt)
        return 0.0, 0.0

    def set_gimbal_pose(self, pan: float, tilt: float) -> tuple[float, float]:
        pan_min, pan_max, tilt_min, tilt_max = self._gimbal_limits_locked()
        pan = max(pan_min, min(pan_max, float(pan)))
        tilt = max(tilt_min, min(tilt_max, float(tilt)))
        with self._lock:
            self._scan = None
            now = self._now()
            self._head_override = (pan, tilt, now + GIMBAL_HOLD_S)
            self.car.set_cam(pan, tilt)
            self._last_servo = (pan, tilt)
            self._last_servo_at = now
        return pan, tilt

    def pan_gimbal(self, delta_deg: float = GIMBAL_PAN_STEP_DEG) -> tuple[float, float]:
        with self._lock:
            pan, tilt = self._current_head_locked()
        return self.set_gimbal_pose(pan + float(delta_deg), tilt)

    def tilt_gimbal(self, delta_deg: float = GIMBAL_TILT_STEP_DEG) -> tuple[float, float]:
        with self._lock:
            pan, tilt = self._current_head_locked()
        return self.set_gimbal_pose(pan, tilt + float(delta_deg))

    def center_gimbal(self) -> tuple[float, float]:
        return self.set_gimbal_pose(0.0, 0.0)

    def scan_gimbal(self, pan_amp_deg=None, period_s=None) -> dict:
        with self._lock:
            now = self._now()
            amp = GIMBAL_SCAN_AMPLITUDE_DEG if pan_amp_deg is None else abs(float(pan_amp_deg))
            period = GIMBAL_SCAN_PERIOD_S if period_s is None else max(0.5, float(period_s))
            self._head_override = None
            self._scan = {
                "start": now,
                "until": now + GIMBAL_SCAN_DURATION_S,
                "pan_amp": amp,
                "period": period,
            }
            self._log(f"[BODY] gimbal scan started: +/-{amp:.0f} deg, {period:.1f}s period")
            return dict(self._scan)

    # --------------------------------------------------------------- telemetry
    def voice_status(self) -> dict:
        with self._lock:
            telemetry = getattr(self.car, "telemetry", None)
            gray = getattr(telemetry, "gray", None)
            if gray is None:
                try:
                    gray = self.car.read_grayscale()
                except Exception:  # noqa: BLE001
                    gray = None
            distance = getattr(telemetry, "distance_cm", None)
            if distance is None:
                distance = getattr(self.car, "distance_cm", None)
            mode = getattr(telemetry, "mode_name", getattr(telemetry, "mode", None))
            pan, tilt = self._current_head_locked()
            return {
                "state": self._state,
                "online": bool(getattr(self.car, "online", False)),
                "mode": mode,
                "estop": bool(getattr(self.car, "estopped", False) or getattr(telemetry, "estop", False)),
                "battery_mv": getattr(telemetry, "battery_mv", None),
                "no_battery": bool(getattr(telemetry, "no_battery", False)),
                "low_battery": bool(getattr(telemetry, "low_battery", False)),
                "distance_cm": distance,
                "gray": tuple(gray) if gray is not None else None,
                "speed_percent": self._default_power,
                "front_guard_enabled": self._front_guard_enabled,
                "front_guard_cm": round(self._front_guard_mm / 10.0, 1),
                "cliff_protection_enabled": self._cliff_enabled,
                "cliff_gray_low": self._cliff_gray_low,
                "head": (round(pan, 1), round(tilt, 1)),
            }

    # --------------------------------------------------------------------- tick
    def tick(self) -> None:
        with self._lock:
            if self._closed:
                return
            now = self._now()
            try:
                self.car.update()
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] update failed: {type(exc).__name__}: {exc}")
                return

            online = bool(getattr(self.car, "online", False))
            if not online:
                if self._was_online:
                    self._log("[BODY] link lost; cancelling active motion")
                self._was_online = False
                self._last_refusal_reason = "offline"
                self._sway = None
                if self._command is not None:
                    self._cancel_command_locked()
                return

            if not self._was_online:
                self._was_online = True
                # The MCU may have rebooted while the link was down.  Do not
                # resume an old command; put the outputs in a known safe state
                # and re-apply the obstacle guard before normal control.
                self._safe_stop_locked()
                if not self._apply_front_guard_locked():
                    self._log("[BODY] front guard could not be re-applied")
                self._apply_active_led_locked()
                self._restore_head_locked(now)
                self._log(f"[BODY] telemetry {self._telemetry_summary_locked()}")

            command = self._command
            if command is not None:
                block = self._motion_block_reason_locked()
                if block:
                    self._command = None
                    self._last_refusal_reason = block
                    self._safe_stop_locked()
                    command["event"].set()
                    self._log(f"[BODY] {command['label']} cancelled ({block})")
                    return
                end = command["end"]
                if end is None or now < end:
                    try:
                        self.car.drive(command["v"], command["w"])
                    except Exception as exc:  # noqa: BLE001
                        self._log(f"[BODY] drive failed: {type(exc).__name__}: {exc}")
                else:
                    self._command = None
                    self._safe_stop_locked()
                    command["event"].set()
                    self._log(f"[BODY] {command['label']} finished")
                return

            self._animate_head_locked(now)
            self._animate_wheels_locked(now)

    # ------------------------------------------------------------------ helpers
    def _apply_led_locked(self, state: str) -> None:
        colors = LED_COLORS.get(state, LED_COLORS[IDLE])
        try:
            self.car.set_leds(*colors)
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] set_leds failed: {type(exc).__name__}: {exc}")

    def _safe_stop_locked(self) -> None:
        try:
            self.car.stop()
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] stop failed: {type(exc).__name__}: {exc}")

    def _cancel_command_locked(self) -> None:
        command = self._command
        if command is not None:
            self._command = None
            command["event"].set()

    def _center_head_locked(self) -> None:
        try:
            self.car.set_cam(0.0, 0.0)
            self._last_servo = (0.0, 0.0)
            self._last_servo_at = self._now()
        except Exception as exc:  # noqa: BLE001
            self._log(f"[BODY] center head failed: {type(exc).__name__}: {exc}")

    def _restore_head_locked(self, now: float) -> None:
        """Restore the head pose after an MCU reconnect without killing an override."""
        if self._head_override is not None:
            pan, tilt, _until = self._head_override
            try:
                self.car.set_cam(pan, tilt)
                self._last_servo = (pan, tilt)
                self._last_servo_at = now
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] restore head failed: {type(exc).__name__}: {exc}")
        elif self._scan is None:
            self._center_head_locked()

    def _motion_block_reason_locked(self) -> str:
        return motion_block_reason(
            online=getattr(self.car, "online", False),
            estopped=getattr(self.car, "estopped", False),
            telemetry=getattr(self.car, "telemetry", None),
            cliff_enabled=self._cliff_enabled,
            cliff_gray_low=self._cliff_gray_low,
            require_battery=REQUIRE_BATTERY,
        )

    def _can_move_locked(self) -> bool:
        return not self._motion_block_reason_locked()

    def _telemetry_summary_locked(self) -> str:
        telemetry = getattr(self.car, "telemetry", None)
        if telemetry is None:
            return "no telemetry"
        mode = getattr(telemetry, "mode_name", getattr(telemetry, "mode", "?"))
        return (
            f"online={getattr(self.car, 'online', False)} mode={mode} "
            f"battery_mv={getattr(telemetry, 'battery_mv', '?')} "
            f"no_battery={getattr(telemetry, 'no_battery', '?')} "
            f"gray={getattr(telemetry, 'gray', None)} "
            f"estop={getattr(telemetry, 'estop', None)}"
        )

    def _animate_head_locked(self, now: float) -> None:
        if self._head_override is not None:
            pan, tilt, until = self._head_override
            if now < until:
                self._send_head_locked(pan, tilt, now)
                return
            self._head_override = None
        if self._scan is not None:
            scan = self._scan
            if now < scan["until"]:
                elapsed = now - scan["start"]
                pan = scan["pan_amp"] * math.sin(2.0 * math.pi * elapsed / scan["period"])
                self._send_head_locked(pan, 0.0, now)
                return
            self._scan = None

        elapsed = max(0.0, now - self._state_t0)
        if self._state == LISTENING:
            pan = LISTEN_PAN_AMP_DEG * math.sin(2.0 * math.pi * elapsed / LISTEN_PAN_PERIOD_S)
            tilt = LISTEN_TILT_AMP_DEG * math.sin(2.0 * math.pi * elapsed / LISTEN_TILT_PERIOD_S)
        elif self._state == SPEAKING:
            pan = SPEAK_PAN_AMP_DEG * math.sin(2.0 * math.pi * elapsed / SPEAK_PAN_PERIOD_S)
            tilt = SPEAK_TILT_AMP_DEG * math.sin(2.0 * math.pi * elapsed / SPEAK_TILT_PERIOD_S)
        elif self._state == THINKING:
            pan, tilt = THINK_PAN_DEG, THINK_TILT_DEG
        else:
            pan, tilt = 0.0, 0.0
        self._send_head_locked(pan, tilt, now)

    def _animate_wheels_locked(self, now: float) -> None:
        if self._wheels_paused:
            if self._sway is not None:
                self._sway = None
                if self._command is None:
                    self._safe_stop_locked()
            return
        if not ALIVE_WHEELS_ENABLED or self._state not in (LISTENING, SPEAKING):
            return
        if not self._can_move_locked():
            if self._sway is not None:
                self._sway = None
                self._safe_stop_locked()
            self._next_sway_at = now + 1.0
            return

        if self._sway is None:
            if now < self._next_sway_at:
                return
            step = ALIVE_SWAY_STEP_S
            pwm = ALIVE_SWAY_PWM
            # left/right pivot, then the opposite pivot, then back; net-zero.
            steps = [
                (step, -pwm, +pwm),
                (step * 2.0, +pwm, -pwm),
                (step, -pwm, +pwm),
            ]
            period = ALIVE_LISTEN_PERIOD_S if self._state == LISTENING else ALIVE_SPEAK_PERIOD_S
            self._sway = {
                "start": now,
                "steps": steps,
                "period": period,
                "index": -1,
            }

        sway = self._sway
        elapsed = now - sway["start"]
        cursor = 0.0
        active_index = None
        for index, (duration, _left, _right) in enumerate(sway["steps"]):
            if elapsed < cursor + duration:
                active_index = index
                break
            cursor += duration

        if active_index is None:
            self._sway = None
            self._safe_stop_locked()
            self._next_sway_at = now + sway["period"]
            return

        if active_index != sway["index"]:
            _duration, left, right = sway["steps"][active_index]
            try:
                self.car.set_wheel_pwm(left, right)
                sway["index"] = active_index
            except Exception as exc:  # noqa: BLE001
                self._log(f"[BODY] set_wheel_pwm failed: {type(exc).__name__}: {exc}")
                self._sway = None
                self._safe_stop_locked()


# Backward-compatible name for code extracted from the cloud-llm-demo app.
RobotBody = UnoQCar
