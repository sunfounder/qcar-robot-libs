"""Execute parsed voice intents against the local RobotBody.

Only deterministic, locally safe actions reach hardware. Anything that needs a
separate demo app or a camera is refused with a clear reply. Keeping this
dispatch separate from the speech session makes the action table unit-testable.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

from .qcar_body import GIMBAL_PAN_STEP_DEG, GIMBAL_TILT_STEP_DEG
from .voice_intents import COLORS, SUPPORTED_HELP_TEXT, UNSUPPORTED_REPLIES


@dataclass
class ActionResult:
    text: str
    ok: bool = True
    end: bool = False
    speak: bool = True
    mute: bool | None = None
    force_speak: bool = False
    wait_event: threading.Event | None = None
    wait_timeout: float | None = None


def _fmt_number(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(number - round(number)) < 0.05:
        return str(int(round(number)))
    return f"{number:.1f}".rstrip("0").rstrip(".")


def requires_confirmation(intent: str, slots: dict, *, default_speed: float | None = None) -> bool:
    if intent == "motion.clear_estop":
        return True
    if intent == "motion.front_guard" and slots.get("enabled") is False:
        return True
    if intent == "cliff.toggle" and slots.get("enabled") is False:
        return True
    if intent in ("motion.forward", "motion.backward", "motion.arc_left", "motion.arc_right"):
        speed = slots.get("power")
        if speed is None:
            speed = 50.0 if default_speed is None else default_speed
        try:
            fast = float(speed) > 70.0
        except (TypeError, ValueError):
            fast = False
        duration = slots.get("duration_s")
        distance = slots.get("distance_cm")
        continuous = duration is None and distance is None
        long_duration = duration is not None and float(duration) > 5.0
        long_distance = distance is not None and float(distance) > 300.0
        return fast or continuous or long_duration or long_distance
    return False


def confirmation_prompt(intent: str, slots: dict) -> str:
    if intent == "motion.clear_estop":
        return "Clearing the emergency stop can allow movement. Say confirm to clear it."
    if intent == "motion.front_guard":
        return "Turning off the front guard is safety-critical. Say confirm to disable it."
    if intent == "cliff.toggle":
        return "Turning off cliff protection is safety-critical. Say confirm to disable it."
    if intent in ("motion.forward", "motion.backward", "motion.arc_left", "motion.arc_right"):
        return "That is a fast, long, or continuous move. Say confirm to start moving."
    return "This is safety-critical. Say confirm to continue."


class VoiceActions:
    def __init__(self, body, *, log=print) -> None:
        self._body = body
        self._log = log
        self._handlers = {
            "motion.forward": self._forward,
            "motion.backward": self._backward,
            "motion.turn_left": self._turn_left,
            "motion.turn_right": self._turn_right,
            "motion.arc_left": self._arc_left,
            "motion.arc_right": self._arc_right,
            "motion.stop": self._stop,
            "motion.estop": self._estop,
            "motion.clear_estop": self._clear_estop,
            "motion.set_speed": self._set_speed,
            "motion.front_guard": self._front_guard,
            "led.on": self._led_on,
            "led.off": self._led_off,
            "led.color": self._led_color,
            "led.blink": self._led_blink,
            "led.brightness": self._led_brightness,
            "led.test": self._led_test,
            "gimbal.pan_left": self._pan_left,
            "gimbal.pan_right": self._pan_right,
            "gimbal.tilt_up": self._tilt_up,
            "gimbal.tilt_down": self._tilt_down,
            "gimbal.center": self._center_gimbal,
            "gimbal.set_pose": self._set_gimbal_pose,
            "gimbal.scan": self._scan_gimbal,
            "sonar.read": self._sonar_read,
            "sonar.alarm_set": self._alarm_set,
            "gray.read": self._gray_read,
            "cliff.toggle": self._cliff_toggle,
            "cliff.threshold": self._cliff_threshold,
            "system.status": self._status,
            "battery.report": self._battery,
            "system.help": self._help,
            "system.stop_all": self._stop_all,
            "voice.end": self._end,
            "voice.wake": self._wake,
            "audio.speak": self._speak,
            "audio.mute": self._mute,
            "audio.unmute": self._unmute,
        }

    def execute(self, intent: str, slots: dict | None = None) -> ActionResult:
        slots = dict(slots or {})
        handler = self._handlers.get(intent)
        if handler is None:
            return ActionResult(UNSUPPORTED_REPLIES.get(intent, "I can't do that in this app."))
        try:
            return handler(slots)
        except Exception as exc:  # noqa: BLE001
            self._log(f"[VOICE] action {intent} failed: {type(exc).__name__}: {exc}")
            return ActionResult(f"I couldn't do that: {type(exc).__name__}.", ok=False)

    # ----------------------------------------------------------------- helpers
    def _refusal(self, action: str, reason: str) -> ActionResult:
        explanations = {
            "offline": "my motor controller is offline",
            "estop": "emergency stop is active",
            "cliff": "I am too close to an edge",
            "busy": "I am already moving",
            "no_battery": "the battery sensor reports no battery",
            "zero_speed": "my speed is set to zero",
        }
        detail = explanations.get(reason)
        if detail:
            text = f"I can't {action}: {detail}."
        else:
            text = f"I can't {action} right now. Check that I'm online and not blocked."
        return ActionResult(text)

    @staticmethod
    def _duration_text(seconds) -> str:
        value = float(seconds)
        unit = "second" if abs(value - 1.0) < 0.05 else "seconds"
        return f"{_fmt_number(value)} {unit}"

    def _move(self, direction: str, slots: dict) -> ActionResult:
        event = self._body.request_move(
            direction,
            power=slots.get("power"),
            duration=slots.get("duration_s"),
            distance_cm=slots.get("distance_cm"),
        )
        if event is None:
            return self._refusal("move", getattr(self._body, "last_refusal_reason", ""))
        if slots.get("duration_s") is not None:
            text = f"Moving {direction} for {self._duration_text(slots['duration_s'])}."
        elif slots.get("distance_cm") is not None:
            text = f"Moving {direction} about {_fmt_number(slots['distance_cm'])} centimeters."
        else:
            text = f"Moving {direction}."
        return ActionResult(text)

    def _forward(self, slots: dict) -> ActionResult:
        return self._move("forward", slots)

    def _backward(self, slots: dict) -> ActionResult:
        return self._move("backward", slots)

    def _turn(self, direction: str, slots: dict) -> ActionResult:
        event = self._body.request_turn(
            direction,
            angle_deg=slots.get("angle_deg"),
            power=slots.get("power"),
            duration=slots.get("duration_s"),
        )
        if event is None:
            return self._refusal("turn", getattr(self._body, "last_refusal_reason", ""))
        if slots.get("angle_deg") is not None:
            text = f"Turning {direction} about {_fmt_number(slots['angle_deg'])} degrees."
        else:
            text = f"Turning {direction}."
        duration = getattr(self._body, "last_command_duration", None)
        timeout = None if duration is None else max(2.0, float(duration) + 1.5)
        return ActionResult(text, wait_event=event, wait_timeout=timeout)

    def _turn_left(self, slots: dict) -> ActionResult:
        return self._turn("left", slots)

    def _turn_right(self, slots: dict) -> ActionResult:
        return self._turn("right", slots)

    def _arc(self, direction: str, slots: dict) -> ActionResult:
        event = self._body.request_arc(
            direction,
            power=slots.get("power"),
            duration=slots.get("duration_s"),
            distance_cm=slots.get("distance_cm"),
        )
        if event is None:
            return self._refusal("drive an arc", getattr(self._body, "last_refusal_reason", ""))
        if slots.get("duration_s") is not None:
            text = f"Curving {direction} for {self._duration_text(slots['duration_s'])}."
        elif slots.get("distance_cm") is not None:
            text = f"Curving {direction} for about {_fmt_number(slots['distance_cm'])} centimeters."
        else:
            text = f"Curving {direction}."
        return ActionResult(text)

    def _arc_left(self, slots: dict) -> ActionResult:
        return self._arc("left", slots)

    def _arc_right(self, slots: dict) -> ActionResult:
        return self._arc("right", slots)

    def _stop(self, slots: dict) -> ActionResult:
        self._body.stop_motion()
        return ActionResult("Stopped.", end=True)

    def _estop(self, slots: dict) -> ActionResult:
        ok = bool(self._body.emergency_stop())
        return ActionResult(
            "Emergency stop engaged. Say clear emergency stop to release it."
            if ok
            else "I couldn't engage the emergency stop.",
            ok=ok,
        )

    def _clear_estop(self, slots: dict) -> ActionResult:
        ok = self._body.clear_emergency_stop()
        return ActionResult(
            "Emergency stop cleared." if ok else "I couldn't clear the emergency stop.",
            ok=bool(ok),
        )

    def _set_speed(self, slots: dict) -> ActionResult:
        if "power" in slots:
            value = self._body.set_speed(slots["power"])
        else:
            value = self._body.adjust_speed(slots.get("delta", 0))
        return ActionResult(f"Speed is now {_fmt_number(value)} percent.")

    def _front_guard(self, slots: dict) -> ActionResult:
        enabled = slots.get("enabled")
        distance_cm = slots.get("distance_cm")
        if enabled is None:
            self._body.set_guard_distance(distance_cm)
            return ActionResult(
                f"Front guard distance set to {_fmt_number(distance_cm)} centimeters."
            )
        self._body.set_front_guard(enabled, distance_cm)
        if enabled:
            if distance_cm is not None:
                return ActionResult(
                    f"Front guard on at {_fmt_number(distance_cm)} centimeters."
                )
            return ActionResult("Front guard on.")
        return ActionResult("Front guard off.")

    def _alarm_set(self, slots: dict) -> ActionResult:
        self._body.set_guard_distance(slots.get("distance_cm"))
        return ActionResult(
            f"Alarm distance set to {_fmt_number(slots.get('distance_cm'))} centimeters."
        )

    # -------------------------------------------------------------------- LEDs
    def _led_on(self, slots: dict) -> ActionResult:
        self._body.leds_on()
        return ActionResult("LEDs on.")

    def _led_off(self, slots: dict) -> ActionResult:
        self._body.leds_off()
        return ActionResult("LEDs off.")

    def _led_color(self, slots: dict) -> ActionResult:
        name = str(slots.get("color", "")).lower()
        rgb = COLORS.get(name)
        if rgb is None:
            return ActionResult(f"I don't know the color {name!r}.", ok=False)
        self._body.set_led_color(*rgb)
        return ActionResult(f"LEDs are now {name}.")

    def _led_blink(self, slots: dict) -> ActionResult:
        name = slots.get("color")
        rgb = COLORS.get(str(name).lower()) if name else None
        period = int(slots.get("period_ms", 500))
        if rgb is None:
            self._body.set_led_blink(period_ms=period)
        else:
            self._body.set_led_blink(*rgb, period_ms=period)
        speed = "quickly" if period <= 300 else "slowly" if period >= 900 else ""
        suffix = f" {speed}" if speed else ""
        if name:
            return ActionResult(f"Blinking {name}{suffix}.")
        return ActionResult(f"Blinking{suffix}.")

    def _led_brightness(self, slots: dict) -> ActionResult:
        value = self._body.adjust_led_brightness(
            delta=slots.get("delta"),
            brightness=slots.get("brightness"),
        )
        if value <= 0:
            return ActionResult("LEDs off.")
        return ActionResult(f"LED brightness is now {_fmt_number(value)} percent.")

    def _led_test(self, slots: dict) -> ActionResult:
        ok = self._body.led_test()
        return ActionResult(
            "LED self-test complete." if ok else "The LED self-test failed.",
            ok=bool(ok),
        )

    # ------------------------------------------------------------------ gimbal
    def _pan_left(self, slots: dict) -> ActionResult:
        delta = slots.get("delta_deg", GIMBAL_PAN_STEP_DEG)
        pan, _tilt = self._body.pan_gimbal(abs(float(delta)))
        return ActionResult(f"Panning left. Pan is {_fmt_number(pan)} degrees.")

    def _pan_right(self, slots: dict) -> ActionResult:
        delta = slots.get("delta_deg", GIMBAL_PAN_STEP_DEG)
        pan, _tilt = self._body.pan_gimbal(-abs(float(delta)))
        return ActionResult(f"Panning right. Pan is {_fmt_number(pan)} degrees.")

    def _tilt_up(self, slots: dict) -> ActionResult:
        delta = slots.get("delta_deg", GIMBAL_TILT_STEP_DEG)
        _pan, tilt = self._body.tilt_gimbal(abs(float(delta)))
        return ActionResult(f"Tilting up. Tilt is {_fmt_number(tilt)} degrees.")

    def _tilt_down(self, slots: dict) -> ActionResult:
        delta = slots.get("delta_deg", GIMBAL_TILT_STEP_DEG)
        _pan, tilt = self._body.tilt_gimbal(-abs(float(delta)))
        return ActionResult(f"Tilting down. Tilt is {_fmt_number(tilt)} degrees.")

    def _center_gimbal(self, slots: dict) -> ActionResult:
        self._body.center_gimbal()
        return ActionResult("Camera centered.")

    def _set_gimbal_pose(self, slots: dict) -> ActionResult:
        pan, tilt = self._body.set_gimbal_pose(slots.get("pan", 0), slots.get("tilt", 0))
        return ActionResult(
            f"Gimbal set to pan {_fmt_number(pan)}, tilt {_fmt_number(tilt)}."
        )

    def _scan_gimbal(self, slots: dict) -> ActionResult:
        self._body.scan_gimbal(
            pan_amp_deg=slots.get("pan_amp_deg"),
            period_s=slots.get("period_s"),
        )
        return ActionResult("Scanning left and right.")

    # ----------------------------------------------------------------- sensors
    def _sonar_read(self, slots: dict) -> ActionResult:
        status = self._body.voice_status()
        distance = status.get("distance_cm")
        if distance is None or int(distance) < 0:
            return ActionResult("I don't have a sonar reading right now.")
        return ActionResult(f"The nearest object is about {_fmt_number(distance)} centimeters ahead.")

    def _gray_read(self, slots: dict) -> ActionResult:
        status = self._body.voice_status()
        gray = status.get("gray")
        if not gray:
            return ActionResult("I don't have a grayscale reading right now.")
        return ActionResult(
            f"Grayscale left {gray[0]}, center {gray[1]}, right {gray[2]}."
        )

    def _cliff_toggle(self, slots: dict) -> ActionResult:
        enabled = bool(slots.get("enabled"))
        self._body.set_cliff_protection(enabled)
        return ActionResult("Cliff protection on." if enabled else "Cliff protection off.")

    def _cliff_threshold(self, slots: dict) -> ActionResult:
        value = self._body.set_cliff_threshold(slots.get("threshold"))
        return ActionResult(f"Cliff threshold set to {_fmt_number(value)}.")

    # ------------------------------------------------------------------ system
    def _status(self, slots: dict) -> ActionResult:
        status = self._body.voice_status()
        if not status.get("online"):
            return ActionResult("I am offline right now.")
        parts = ["I am online."]
        if status.get("mode"):
            parts.append(f"Mode {status['mode']}.")
        if status.get("estop"):
            parts.append("Emergency stop is active.")
        else:
            parts.append("Emergency stop is off.")
        battery = status.get("battery_mv")
        if battery:
            parts.append(f"Battery {float(battery) / 1000.0:.1f} volts.")
        else:
            parts.append("No battery reading.")
        guard = status.get("front_guard_enabled")
        guard_cm = status.get("front_guard_cm")
        parts.append(
            f"Front guard {'on' if guard else 'off'} at {_fmt_number(guard_cm)} centimeters."
        )
        parts.append(
            "Cliff protection on." if status.get("cliff_protection_enabled") else "Cliff protection off."
        )
        return ActionResult(" ".join(parts))

    def _battery(self, slots: dict) -> ActionResult:
        status = self._body.voice_status()
        if status.get("no_battery"):
            return ActionResult("No battery is detected; I'm running on USB power.")
        battery = status.get("battery_mv")
        if not battery:
            return ActionResult("I don't have a battery reading right now.")
        volts = float(battery) / 1000.0
        if status.get("low_battery"):
            return ActionResult(f"The battery is low, at {volts:.1f} volts.")
        return ActionResult(f"The battery is at {volts:.1f} volts.")

    def _help(self, slots: dict) -> ActionResult:
        return ActionResult(SUPPORTED_HELP_TEXT)

    def _stop_all(self, slots: dict) -> ActionResult:
        self._body.stop_all()
        return ActionResult("All actions stopped.")

    def _end(self, slots: dict) -> ActionResult:
        return ActionResult("Goodbye.", end=True)

    def _wake(self, slots: dict) -> ActionResult:
        return ActionResult("I'm listening.")

    # ------------------------------------------------------------------- audio
    def _speak(self, slots: dict) -> ActionResult:
        text = str(slots.get("text", "")).strip()
        if not text:
            return ActionResult("What would you like me to say?")
        return ActionResult(text, force_speak=True)

    def _mute(self, slots: dict) -> ActionResult:
        return ActionResult("Voice replies muted.", speak=False, mute=True)

    def _unmute(self, slots: dict) -> ActionResult:
        return ActionResult("Voice replies restored.", mute=False)
