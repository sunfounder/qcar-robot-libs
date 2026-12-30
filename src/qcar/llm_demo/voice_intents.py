"""Deterministic English voice intents for the Qcar voice assistant.

The parser returns the list convention ``{"intent": <id>, "slots": {...}}``.
Only intents implemented by this app are parsed as supported; the major actions
that live in other demo apps are recognised too, so the assistant can say they
are unavailable instead of letting the cloud model pretend to perform them.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Normalisation and shared vocabulary
# ---------------------------------------------------------------------------
_PREFIXES = (
    "hey qcar",
    "hi qcar",
    "hello qcar",
    "ok qcar",
    "okay qcar",
    "qcar",
    "hey",
    "hi",
    "hello",
    "okay",
    "ok",
    "please",
    "can you",
    "could you",
    "would you",
    "will you",
)
_SUFFIXES = ("please", "now", "for me", "thank you", "qcar")
_WAKE_PHRASES = {
    "wake up",
    "wake up qcar",
    "hey qcar",
    "hi qcar",
    "hello qcar",
    "hey car",
    "hello car",
}
_END = {
    "goodbye",
    "bye",
    "bye bye",
    "goodbye qcar",
    "end conversation",
    "end the conversation",
    "end voice",
    "stop listening",
    "quit",
    "exit voice mode",
}
_STOP = {"stop", "halt", "stop moving", "stop the car", "freeze", "cancel", "cancel action", "cancel the action"}
_ESTOP = {"estop", "e stop", "emergency stop", "emergency halt", "emergency brake"}
_CLEAR_ESTOP = {
    "clear estop",
    "clear e stop",
    "clear emergency stop",
    "reset estop",
    "reset e stop",
    "clear the emergency stop",
    "release emergency stop",
    "release estop",
}
_STOP_ALL = {
    "stop everything",
    "stop all",
    "stop all actions",
    "stop all movement",
    "stop all modes",
    "cancel everything",
    "cancel all actions",
    "halt everything",
    "stop all motion",
}
_HELP = {
    "help",
    "commands",
    "list commands",
    "what can you do",
    "what commands can you do",
    "what can you do qcar",
    "what do you do",
    "list your commands",
    "show commands",
}
_STATUS = {
    "status",
    "state",
    "what is your status",
    "what's your status",
    "are you online",
    "what mode are you in",
    "what mode",
    "current status",
    "current state",
}
_BATTERY = {
    "battery",
    "battery level",
    "battery status",
    "how much battery",
    "how much battery do you have",
    "is the battery charged",
    "how is the battery",
    "battery percentage",
    "check battery",
}
_MUTE = {"mute", "be quiet", "silence", "stop talking", "quiet"}
_UNMUTE = {"unmute", "speak again", "talk again", "unmute yourself", "stop being quiet"}

_WORD_NUMBERS = {
    "zero": 0.0,
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "eleven": 11.0,
    "twelve": 12.0,
    "fifteen": 15.0,
    "twenty": 20.0,
    "thirty": 30.0,
    "forty": 40.0,
    "fifty": 50.0,
    "sixty": 60.0,
    "seventy": 70.0,
    "eighty": 80.0,
    "ninety": 90.0,
    "hundred": 100.0,
    "half": 0.5,
    "quarter": 0.25,
    "a": 1.0,
    "an": 1.0,
}
_NUM = (
    r"(?:\d+(?:\.\d+)?|an?|hundred|ninety|eighty|seventy|sixty|fifty|forty|"
    r"thirty|twenty|fifteen|twelve|eleven|ten|nine|eight|seven|six|five|four|"
    r"three|two|one|zero|half|quarter)"
)
_QTY = rf"(?P<num>{_NUM})\b(?:\s+(?:a|an))?"
_SECONDS = r"(?:seconds?|secs?|s)"
_METRES = r"(?:metres?|meters?|m)"
_CENTIMETRES = r"(?:centimet(?:er|re)s?|cm)"
_LED_NOUN = r"(?:leds?|lights?)(?:\s+strip)?"

COLORS: dict[str, tuple[int, int, int]] = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "white": (255, 255, 255),
    "yellow": (255, 200, 0),
    "purple": (160, 0, 255),
    "violet": (160, 0, 255),
    "orange": (255, 100, 0),
    "pink": (255, 60, 140),
    "cyan": (0, 255, 255),
    "warm white": (255, 200, 140),
}
_COLOR_NAMES = sorted(COLORS, key=len, reverse=True)
_COLOR_PATTERN = "|".join(re.escape(name) for name in _COLOR_NAMES)

_FORWARD = {
    "forward",
    "go forward",
    "move forward",
    "drive forward",
    "go ahead",
    "move ahead",
    "drive ahead",
    "go straight",
    "move straight",
    "drive straight",
}
_BACKWARD = {
    "back",
    "backward",
    "backwards",
    "go back",
    "go backward",
    "go backwards",
    "move back",
    "move backward",
    "move backwards",
    "drive back",
    "drive backward",
    "drive backwards",
    "reverse",
    "back up",
    "back it up",
    "go back up",
    "move back up",
}
_TURN_LEFT = {
    "turn left",
    "left turn",
    "turn to left",
    "turn to the left",
    "go left",
    "rotate left",
    "spin left",
    "turn the car left",
    "turn the robot left",
}
_TURN_RIGHT = {
    "turn right",
    "right turn",
    "turn to right",
    "turn to the right",
    "go right",
    "rotate right",
    "spin right",
    "turn the car right",
    "turn the robot right",
}
_ARC_LEFT = {
    "arc left",
    "curve left",
    "drive arc left",
    "drive left arc",
    "drive in an arc left",
    "drive in a left arc",
    "go in an arc left",
    "go in a left arc",
    "move in an arc left",
    "move in a left arc",
    "turn in an arc left",
    "swing left",
}
_ARC_RIGHT = {
    "arc right",
    "curve right",
    "drive arc right",
    "drive right arc",
    "drive in an arc right",
    "drive in a right arc",
    "go in an arc right",
    "go in a right arc",
    "move in an arc right",
    "move in a right arc",
    "turn in an arc right",
    "swing right",
}
_LEFT_FILLERS = {"by", "through", "to", "of"}
_EDGE_FILLERS = {"for", "at", "to", "by", "of", "through", "with", "in", "and"}
_TURN_NUM_WORDS = {"half": 180.0, "quarter": 90.0, "full": 360.0, "three quarters": 270.0}


def _basic_normalize(text: object) -> str:
    raw = str(text or "").lower().strip()
    for contraction, expanded in (
        ("what's", "what is"),
        ("whats", "what is"),
        ("that's", "that is"),
        ("it's", "it is"),
        ("i'm", "i am"),
        ("let's", "let us"),
    ):
        raw = raw.replace(contraction, expanded)
    raw = raw.replace("%", " percent ").replace("°", " degrees ")
    raw = re.sub(r"[^a-z0-9\s.]", " ", raw)
    raw = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", raw)
    return " ".join(raw.split())


def normalize_voice_text(text: object) -> str:
    value = _basic_normalize(text)
    changed = True
    while changed and value:
        changed = False
        for prefix in _PREFIXES:
            if value == prefix:
                return ""
            if value.startswith(prefix + " "):
                value = value[len(prefix):].strip()
                changed = True
        for suffix in _SUFFIXES:
            if value.endswith(" " + suffix):
                value = value[:-len(suffix) - 1].strip()
                changed = True
    return value


def _intent(name: str, **slots) -> dict:
    return {"intent": name, "slots": dict(slots)}


def _to_number(token: str) -> float | None:
    token = token.strip().lower()
    try:
        return float(token)
    except ValueError:
        return _WORD_NUMBERS.get(token)


def _extract(phrase: str, pattern: str, *, group: str = "num") -> tuple[float, str] | None:
    match = re.search(pattern, phrase)
    if not match:
        return None
    value = _to_number(match.group(group))
    if value is None:
        return None
    rest = " ".join((phrase[:match.start()] + " " + phrase[match.end():]).split())
    return value, rest


def _extract_duration(phrase: str) -> tuple[float, str] | None:
    return _extract(phrase, rf"(?:(?:for|in)\s+)?{_QTY}\s+{_SECONDS}\b")


def _extract_distance_cm(phrase: str) -> tuple[float, str] | None:
    metres = _extract(phrase, rf"(?:(?:for|in)\s+)?{_QTY}\s+{_METRES}\b")
    if metres is not None:
        value, rest = metres
        return round(value * 100.0, 2), rest
    return _extract(phrase, rf"(?:(?:for|in)\s+)?{_QTY}\s+{_CENTIMETRES}\b")


def _extract_power(phrase: str) -> tuple[float, str] | None:
    percent = _extract(phrase, rf"(?:(?:at|to|around)\s+)?{_QTY}\s*(?:percent|per\s*cent)\b")
    if percent is not None:
        return percent
    return _extract(
        phrase,
        rf"(?:(?:at|with|to)\s+)?(?:power|speed)\s+(?:to\s+)?{_QTY}\b\s*(?:percent|per\s*cent)?",
    )


def _extract_angle(phrase: str) -> tuple[float, str] | None:
    fraction = re.search(r"\b(half|quarter|full|three quarters?)\s+turn\b", phrase)
    if fraction:
        value = _TURN_NUM_WORDS.get(fraction.group(1).replace("  ", " "))
        if value is not None:
            rest = " ".join((phrase[:fraction.start()] + " " + phrase[fraction.end():]).split())
            return value, rest
    degrees = _extract(phrase, rf"(?:(?:by|through|of)\s+)?{_QTY}\s+(?:degrees?|deg)\b")
    if degrees is not None:
        return degrees
    return None


def _strip_edge_fillers(phrase: str) -> str:
    tokens = phrase.split()
    while tokens and tokens[0] in _EDGE_FILLERS:
        tokens.pop(0)
    while tokens and tokens[-1] in _EDGE_FILLERS:
        tokens.pop()
    return " ".join(tokens)


def _extract_motion_slots(
    phrase: str,
    *,
    allow_duration: bool = True,
    allow_distance: bool = True,
    allow_angle: bool = False,
    allow_power: bool = True,
) -> tuple[dict, str]:
    slots: dict[str, float] = {}
    if allow_duration:
        found = _extract_duration(phrase)
        if found is not None:
            slots["duration_s"], phrase = found
    if allow_distance:
        found = _extract_distance_cm(phrase)
        if found is not None:
            slots["distance_cm"], phrase = found
    if allow_angle:
        found = _extract_angle(phrase)
        if found is not None:
            slots["angle_deg"], phrase = found
    if allow_power:
        found = _extract_power(phrase)
        if found is not None:
            slots["power"], phrase = found
        elif "power" in slots:
            slots["power"] = round(slots["power"], 2)
    if "power" in slots:
        slots["power"] = round(float(slots["power"]), 2)
    cleaned = _strip_edge_fillers(" ".join(phrase.split()))
    return slots, cleaned


# ---------------------------------------------------------------------------
# Motion
# ---------------------------------------------------------------------------
_MOTION_GROUPS = (
    ("motion.forward", _FORWARD, {"duration", "distance", "power"}),
    ("motion.backward", _BACKWARD, {"duration", "distance", "power"}),
    ("motion.turn_left", _TURN_LEFT, {"duration", "angle", "power"}),
    ("motion.turn_right", _TURN_RIGHT, {"duration", "angle", "power"}),
    ("motion.arc_left", _ARC_LEFT, {"duration", "distance", "power"}),
    ("motion.arc_right", _ARC_RIGHT, {"duration", "distance", "power"}),
)


def _parse_motion(phrase: str) -> dict | None:
    for intent, bases, allowed in _MOTION_GROUPS:
        slots, cleaned = _extract_motion_slots(
            phrase,
            allow_duration="duration" in allowed,
            allow_distance="distance" in allowed,
            allow_angle="angle" in allowed,
            allow_power="power" in allowed,
        )
        if cleaned in bases:
            return _intent(intent, **slots)
    return None


def _parse_speed(phrase: str) -> dict | None:
    if phrase in {"full speed", "top speed", "maximum speed", "max speed", "full power", "full throttle"}:
        return _intent("motion.set_speed", power=100)
    if phrase in {"faster", "speed up", "go faster", "a bit faster", "a little faster", "speed up a bit"}:
        return _intent("motion.set_speed", delta=10)
    if phrase in {"slower", "slow down", "go slower", "a bit slower", "a little slower", "slow down a bit"}:
        return _intent("motion.set_speed", delta=-10)
    match = re.fullmatch(
        rf"(?:set\s+)?(?:the\s+)?(?:speed|power)\s+(?:to\s+)?{_QTY}\b\s*(?:percent|per\s*cent)?",
        phrase,
    )
    if match:
        value = _to_number(match.group("num"))
        if value is not None:
            return _intent("motion.set_speed", power=round(value, 2))
    return None


# ---------------------------------------------------------------------------
# LEDs
# ---------------------------------------------------------------------------
def _find_color(phrase: str) -> str | None:
    for name in _COLOR_NAMES:
        if re.search(r"\b" + re.escape(name) + r"\b", phrase):
            return name
    return None


def _strip_color(phrase: str) -> tuple[str | None, str]:
    name = _find_color(phrase)
    if not name:
        return None, phrase
    return name, " ".join(re.sub(r"\b" + re.escape(name) + r"\b", " ", phrase).split())


def _parse_led(phrase: str) -> dict | None:
    # Self-test (must come before colour parsing: "test the led").
    test_patterns = (
        rf"(?:run\s+|start\s+|do\s+|perform\s+)?(?:an?\s+)?(?:self\s+)?test\s+(?:of\s+)?(?:the\s+)?{_LED_NOUN}",
        rf"(?:run\s+|start\s+|do\s+|perform\s+)?(?:an?\s+)?{_LED_NOUN}\s+(?:self\s+)?test",
        rf"(?:the\s+)?{_LED_NOUN}\s+(?:self\s+)?test",
    )
    for pattern in test_patterns:
        if re.fullmatch(pattern, phrase):
            return _intent("led.test")

    on_patterns = (
        rf"(?:turn|switch|power)\s+on\s+(?:the\s+)?{_LED_NOUN}",
        rf"(?:turn|switch|power)\s+(?:the\s+)?{_LED_NOUN}\s+on",
        rf"(?:set|put)\s+(?:the\s+)?{_LED_NOUN}\s+(?:to\s+)?on",
        rf"(?:the\s+)?{_LED_NOUN}\s+on",
        rf"(?:enable|activate)\s+(?:the\s+)?{_LED_NOUN}",
    )
    off_patterns = (
        rf"(?:turn|switch|power)\s+off\s+(?:the\s+)?{_LED_NOUN}",
        rf"(?:turn|switch|power)\s+(?:the\s+)?{_LED_NOUN}\s+off",
        rf"(?:set|put)\s+(?:the\s+)?{_LED_NOUN}\s+(?:to\s+)?off",
        rf"(?:the\s+)?{_LED_NOUN}\s+off",
        rf"(?:disable|deactivate)\s+(?:the\s+)?{_LED_NOUN}",
    )
    if any(re.fullmatch(pattern, phrase) for pattern in on_patterns):
        return _intent("led.on")
    if any(re.fullmatch(pattern, phrase) for pattern in off_patterns):
        return _intent("led.off")

    # Absolute brightness.
    brightness_patterns = (
        rf"(?:set\s+)?(?:the\s+)?{_LED_NOUN}\s+brightness\s+(?:to\s+)?{_QTY}\b\s*(?:percent|per\s*cent)?",
        rf"(?:set\s+)?brightness\s+(?:to\s+)?{_QTY}\b\s*(?:percent|per\s*cent)?",
        rf"(?:set\s+)?(?:the\s+)?{_LED_NOUN}\s+(?:to\s+)?{_QTY}\b\s*(?:percent|per\s*cent)",
        rf"{_QTY}\b\s*(?:percent|per\s*cent)\s+brightness",
    )
    for pattern in brightness_patterns:
        match = re.fullmatch(pattern, phrase)
        if match:
            value = _to_number(match.group("num"))
            if value is not None:
                return _intent("led.brightness", brightness=round(value, 2))

    relative_patterns = (
        rf"(?:make\s+)?(?:the\s+)?{_LED_NOUN}\s+(?:a\s+(?:little|bit)\s+)?(brighter|dimmer)",
        rf"(?:a\s+(?:little|bit)\s+)?(brighter|dimmer)",
        rf"(?:increase|raise|turn\s+up)\s+(?:the\s+)?(?:{_LED_NOUN}\s+)?brightness",
        rf"(?:decrease|lower|turn\s+down)\s+(?:the\s+)?(?:{_LED_NOUN}\s+)?brightness",
        rf"(?:the\s+)?(?:{_LED_NOUN}\s+)?brightness\s+(?:up|down)",
    )
    for pattern in relative_patterns:
        match = re.fullmatch(pattern, phrase)
        if match:
            matched = match.group(0).lower()
            if any(word in matched for word in ("dimmer", "decrease", "lower", "turn down", "brightness down")):
                return _intent("led.brightness", delta=-10)
            return _intent("led.brightness", delta=10)

    # Blinking: "blink red", "fast blink", "make the LEDs flash blue slowly".
    if re.search(r"\b(?:blink|blinks|blinking|flash|flashes|flashing)\b", phrase):
        color, rest = _strip_color(phrase)
        period_ms: int | None = None
        match = re.search(r"\b(?:every\s+)?(\d+)\s*(?:milliseconds?|ms)\b", rest)
        if match:
            period_ms = max(100, min(5000, int(match.group(1))))
            rest = " ".join((rest[:match.start()] + " " + rest[match.end():]).split())
        elif re.search(r"\b(?:fast|quick|quickly|rapid|rapidly)\b", rest):
            period_ms = 250
        elif re.search(r"\b(?:slow|slowly)\b", rest):
            period_ms = 1000
        elif re.search(r"\b(?:normal|normally)\b", rest):
            period_ms = 500
        allowed = {
            "blink",
            "blinks",
            "blinking",
            "flash",
            "flashes",
            "flashing",
            "make",
            "set",
            "let",
            "the",
            "led",
            "leds",
            "light",
            "lights",
            "strip",
            "to",
            "in",
            "on",
            "color",
            "colour",
            "my",
            "start",
            "begin",
            "mode",
            "fast",
            "quick",
            "quickly",
            "rapid",
            "rapidly",
            "slow",
            "slowly",
            "normal",
            "normally",
            "period",
            "a",
            "an",
            "of",
        }
        tokens = rest.split()
        if all(token in allowed for token in tokens):
            slots: dict = {}
            if color:
                slots["color"] = color
            if period_ms is not None:
                slots["period_ms"] = period_ms
            return _intent("led.blink", **slots)

    # Solid colour.
    color, rest = _strip_color(phrase)
    if color:
        allowed = {
            "make",
            "set",
            "turn",
            "switch",
            "change",
            "the",
            "led",
            "leds",
            "light",
            "lights",
            "strip",
            "to",
            "into",
            "color",
            "colour",
            "all",
            "my",
            "on",
            "of",
            "please",
        }
        tokens = rest.split()
        if all(token in allowed for token in tokens):
            return _intent("led.color", color=color)
    return None


# ---------------------------------------------------------------------------
# Gimbal
# ---------------------------------------------------------------------------
_GIMBAL_LEFT = {
    "pan left",
    "pan to the left",
    "pan to left",
    "pan the camera left",
    "pan camera left",
    "look left",
    "look to the left",
    "look to left",
    "camera left",
    "gimbal left",
    "gimbal pan left",
    "turn camera left",
    "turn the camera left",
    "move camera left",
    "move the camera left",
    "point camera left",
    "point the camera left",
}
_GIMBAL_RIGHT = {
    "pan right",
    "pan to the right",
    "pan to right",
    "pan the camera right",
    "pan camera right",
    "look right",
    "look to the right",
    "look to right",
    "camera right",
    "gimbal right",
    "gimbal pan right",
    "turn camera right",
    "turn the camera right",
    "move camera right",
    "move the camera right",
    "point camera right",
    "point the camera right",
}
_GIMBAL_UP = {
    "tilt up",
    "tilt the camera up",
    "tilt camera up",
    "look up",
    "look upwards",
    "camera up",
    "gimbal up",
    "gimbal tilt up",
    "raise the camera",
    "raise camera",
    "move camera up",
    "move the camera up",
}
_GIMBAL_DOWN = {
    "tilt down",
    "tilt the camera down",
    "tilt camera down",
    "look down",
    "look downwards",
    "camera down",
    "gimbal down",
    "gimbal tilt down",
    "lower the camera",
    "lower camera",
    "move camera down",
    "move the camera down",
}
_GIMBAL_CENTER = {
    "center",
    "centre",
    "center camera",
    "center the camera",
    "centre camera",
    "centre the camera",
    "camera center",
    "camera centre",
    "gimbal center",
    "gimbal centre",
    "center gimbal",
    "center the gimbal",
    "center head",
    "center the head",
    "look straight ahead",
    "look forward",
    "look ahead",
    "reset camera",
    "reset gimbal",
}


def _parse_gimbal_pose(phrase: str) -> dict | None:
    match = re.fullmatch(
        rf"(?:set\s+)?(?:the\s+)?(?:gimbal|camera|head)?\s*"
        rf"pan\s+(?:(left|right)\s+)?(?:to\s+)?({_NUM})\b(?:\s+(?:a|an))?\s*(?:degrees?)?\s*"
        rf"(?:and\s+)?tilt\s+(?:(up|down)\s+)?(?:to\s+)?({_NUM})\b(?:\s+(?:a|an))?\s*(?:degrees?)?",
        phrase,
    )
    if not match:
        return None
    pan = _to_number(match.group(2))
    tilt = _to_number(match.group(4))
    if pan is None or tilt is None:
        return None
    pan_dir, tilt_dir = match.group(1), match.group(3)
    pan_value = -pan if pan_dir == "right" else pan
    tilt_value = -tilt if tilt_dir == "down" else tilt
    return _intent("gimbal.set_pose", pan=pan_value, tilt=tilt_value)


def _parse_gimbal(phrase: str) -> dict | None:
    if phrase in _GIMBAL_CENTER:
        return _intent("gimbal.center")
    pose = _parse_gimbal_pose(phrase)
    if pose is not None:
        return pose
    side_pose = re.fullmatch(
        rf"(?:(?:set|move|put|turn)\s+)?(?:the\s+)?(?:gimbal|camera|head)?\s*"
        rf"(left|right)\s+({_NUM})\b(?:\s+(?:a|an))?\s*(?:degrees?)?\s*"
        rf"(?:and\s+)?(up|down)\s+({_NUM})\b(?:\s+(?:a|an))?\s*(?:degrees?)?",
        phrase,
    )
    if side_pose:
        pan = _to_number(side_pose.group(2))
        tilt = _to_number(side_pose.group(4))
        if pan is not None and tilt is not None:
            pan_value = -pan if side_pose.group(1) == "right" else pan
            tilt_value = -tilt if side_pose.group(3) == "down" else tilt
            return _intent("gimbal.set_pose", pan=pan_value, tilt=tilt_value)

    if re.fullmatch(
        rf"(?:do\s+)?(?:a\s+)?(?:scan|sweep)(?:\s+(?:the\s+)?(?:camera|gimbal|head|room|area|around|left\s+and\s+right))?",
        phrase,
    ) or phrase in {"look around", "look around the room", "scan around", "scan left and right", "scan left and right side", "pan around"}:
        return _intent("gimbal.scan")

    slots, cleaned = _extract_motion_slots(phrase, allow_duration=False, allow_distance=False, allow_angle=True, allow_power=False)
    delta_key = "delta_deg" if "angle_deg" in slots else None
    if cleaned in _GIMBAL_LEFT:
        if delta_key:
            return _intent("gimbal.pan_left", **{delta_key: slots["angle_deg"]})
        return _intent("gimbal.pan_left")
    if cleaned in _GIMBAL_RIGHT:
        if delta_key:
            return _intent("gimbal.pan_right", **{delta_key: slots["angle_deg"]})
        return _intent("gimbal.pan_right")
    if cleaned in _GIMBAL_UP:
        if delta_key:
            return _intent("gimbal.tilt_up", **{delta_key: slots["angle_deg"]})
        return _intent("gimbal.tilt_up")
    if cleaned in _GIMBAL_DOWN:
        if delta_key:
            return _intent("gimbal.tilt_down", **{delta_key: slots["angle_deg"]})
        return _intent("gimbal.tilt_down")
    return None


# ---------------------------------------------------------------------------
# Sensors, safety and system
# ---------------------------------------------------------------------------
def _parse_front_guard(phrase: str) -> dict | None:
    distance = _extract_distance_cm(phrase)
    distance_cm = None
    if distance is not None:
        distance_cm, phrase = distance
    cleaned = _strip_edge_fillers(" ".join(phrase.split()))
    enabled: bool | None = None
    enable_bases = {
        "enable front guard",
        "enable the front guard",
        "turn on front guard",
        "turn on the front guard",
        "front guard on",
        "front guard protection on",
        "enable front protection",
        "enable the front protection",
        "turn on front protection",
        "front protection on",
        "activate front guard",
        "activate front protection",
    }
    disable_bases = {
        "disable front guard",
        "disable the front guard",
        "turn off front guard",
        "turn off the front guard",
        "front guard off",
        "front guard protection off",
        "disable front protection",
        "disable the front protection",
        "turn off front protection",
        "front protection off",
        "deactivate front guard",
        "deactivate front protection",
    }
    distance_bases = {
        "front guard distance",
        "set front guard distance",
        "set the front guard distance",
        "front guard distance to",
        "front guard range",
        "set front guard range",
        "set the front guard range",
        "front protection distance",
        "set front protection distance",
        "set the front protection distance",
        "front guard",
        "set front guard",
        "set the front guard",
        "front protection",
        "set front protection",
        "set the front protection",
    }
    if cleaned in enable_bases:
        enabled = True
    elif cleaned in disable_bases:
        enabled = False
    elif distance_cm is not None and cleaned in distance_bases:
        pass
    else:
        return None
    slots: dict = {}
    if distance_cm is not None:
        slots["distance_cm"] = round(distance_cm, 2)
    if enabled is not None:
        slots["enabled"] = enabled
    return _intent("motion.front_guard", **slots) if slots else None


def _parse_cliff(phrase: str) -> dict | None:
    if phrase in {"enable cliff protection", "enable the cliff protection", "cliff protection on", "cliff guard on", "turn on cliff protection", "activate cliff protection"}:
        return _intent("cliff.toggle", enabled=True)
    if phrase in {"disable cliff protection", "disable the cliff protection", "cliff protection off", "cliff guard off", "turn off cliff protection", "deactivate cliff protection"}:
        return _intent("cliff.toggle", enabled=False)
    match = re.fullmatch(
        rf"(?:set\s+)?(?:the\s+)?cliff\s+(?:threshold|gray(?:\s+low)?)\s*(?:to\s+)?(?P<num>{_NUM})\b",
        phrase,
    )
    if match:
        value = _to_number(match.group("num"))
        if value is not None:
            return _intent("cliff.threshold", threshold=round(value, 2))
    return None


def _parse_sonar(phrase: str) -> dict | None:
    alarm_bases = {
        "alarm distance",
        "the alarm distance",
        "set alarm distance",
        "set the alarm distance",
        "sonar alarm",
        "set sonar alarm",
        "guard distance",
        "set guard distance",
        "set the guard distance",
        "front guard distance",
        "set front guard distance",
        "set the front guard distance",
        "front guard range",
        "set front guard range",
        "set the front guard range",
        "alarm",
        "set alarm",
    }
    distance = _extract_distance_cm(phrase)
    if distance is not None:
        distance_cm, phrase_rest = distance
        cleaned = _strip_edge_fillers(" ".join(phrase_rest.split()))
        if cleaned in alarm_bases:
            return _intent("sonar.alarm_set", distance_cm=round(distance_cm, 2))
    read_phrases = {
        "how far ahead",
        "how far is it",
        "how far is the object",
        "measure distance",
        "measure the distance",
        "measure the distance ahead",
        "distance ahead",
        "front distance",
        "what is the distance",
        "what's the distance",
        "check the distance",
        "check distance",
        "read the sonar",
        "read sonar",
        "sonar",
        "sonar distance",
        "is there anything ahead",
        "is there something ahead",
        "is there an obstacle ahead",
        "any obstacles ahead",
        "what's ahead",
        "what is ahead",
    }
    if phrase in read_phrases:
        return _intent("sonar.read")
    return None


def _parse_gray(phrase: str) -> dict | None:
    read_phrases = {
        "read the grayscale",
        "read grayscale",
        "read the grayscale sensors",
        "read grayscale sensors",
        "read the gray sensors",
        "read gray sensors",
        "check the grayscale",
        "check the grayscale sensors",
        "read the floor",
        "read the ground",
        "how reflective is the floor",
        "how reflective is the ground",
        "read the floor reflection",
        "gray sensors",
        "grayscale sensors",
    }
    if phrase in read_phrases:
        return _intent("gray.read")
    return None


# ---------------------------------------------------------------------------
# Unsupported but recognised actions
# ---------------------------------------------------------------------------
_VISION_OBJECT_WORDS = r"(?:person|people|chair|chairs|car|cars|cat|cats|dog|dogs|bottle|cups?|cup|laptop|book|cell phone|tv|monitor|keyboard|mouse|backpack|handbag|suitcase|bicycle|bus|truck|bench|dining table|plant|vase|scissors|teddy bear|hair drier|toothbrush|human|face)"
_UNSUPPORTED_PATTERNS: tuple[tuple[str, str], ...] = (
    ("mode.dance", r"\b(?:dance|dancing|next\s+(?:dance|routine)|stop\s+dancing)\b"),
    ("mode.line_follow", r"\b(?:follow\s+(?:the\s+)?line|line\s+follow(?:ing)?|start\s+line\s+follow(?:ing)?|stop\s+line\s+follow(?:ing)?)\b"),
    ("mode.guard_patrol", r"\b(?:start\s+patrol|stop\s+patrol|guard\s+patrol|patrol\s+mode|patrol)\b"),
    ("mode.gesture_led", r"\b(?:gesture\s+control|gesture\s+led|gesture\s+lights?|start\s+gesture|stop\s+gesture)\b"),
    ("mode.artbot", r"\b(?:start\s+drawing|stop\s+drawing|draw\s+(?:a\s+)?(?:circle|square|star|triangle|line)|art\s*bot)\b"),
    ("mode.vision_avoid", r"\b(?:vision\s+avoid(?:ance)?|start\s+vision\s+avoid(?:ance)?|stop\s+vision\s+avoid(?:ance)?)\b"),
    ("mode.auto_avoid", r"\b(?:auto\s+avoid(?:ance)?|auto\s+avoid|start\s+auto\s+avoid(?:ance)?|stop\s+auto\s+avoid(?:ance)?|automatic\s+avoid(?:ance)?)\b"),
    ("mode.face_follow", rf"\b(?:face\s+follow(?:ing)?|follow\s+my\s+face|track\s+my\s+face|face\s+track(?:ing)?|stop\s+following\s+my\s+face)\b"),
    ("mode.hand_follow", r"\b(?:hand\s+follow(?:ing)?|follow\s+my\s+hand|hand\s+track(?:ing)?)\b"),
    ("mode.face_follow", r"\bfollow\s+me\b"),
    ("sonar.target_distance", r"\b(?:keep\s+(?:at\s+)?\d+\s*(?:cm|centimet(?:er|re)s?|m|metres?|meters?)|come\s+closer|go\s+farther|move\s+farther\s+away|keep\s+your\s+distance)\b"),
    ("line.threshold", r"\b(?:line\s+threshold|set\s+(?:the\s+)?line\s+threshold)\b"),
    ("motion.wheel_pwm", r"\b(?:set\s+)?(?:the\s+)?(?:left|right)\s+wheel\s+pwm\b|\bwheel\s+pwm\b"),
    ("camera.snapshot", r"\b(?:take\s+(?:a\s+)?(?:photo|picture|snapshot)|save\s+(?:a\s+)?snapshot|camera\s+snapshot)\b"),
    ("vision.describe", r"\b(?:describe\s+(?:the\s+)?(?:scene|environment|place|room)|what\s+is\s+this\s+place|where\s+should\s+i\s+go)\b"),
    ("vision.report", r"\b(?:what(?:'s| is)\s+in\s+front\s+of\s+you|what\s+do\s+you\s+see|what\s+can\s+you\s+see|recognize\s+(?:what(?:'s| is)\s+)?(?:in\s+front|the\s+scene)|vision\s+report)\b"),
    ("vision.find", rf"\b(?:is\s+there\s+(?:a|an)\s+{_VISION_OBJECT_WORDS}\b|find\s+(?:a|an)\s+{_VISION_OBJECT_WORDS}\b|any\s+{_VISION_OBJECT_WORDS}\s+ahead\b|do\s+you\s+see\s+(?:a|an)\s+{_VISION_OBJECT_WORDS}\b)"),
    ("voice.wake", r"\b(?:wake\s+up|wake\s+up\s+qcar)\b"),
)


def _parse_unsupported(phrase: str) -> dict | None:
    for intent, pattern in _UNSUPPORTED_PATTERNS:
        if re.search(pattern, phrase):
            return _intent(intent)
    return None


# ---------------------------------------------------------------------------
# Public parser
# ---------------------------------------------------------------------------
def parse_voice_command(text: object) -> dict | None:
    """Parse an utterance into ``{"intent", "slots"}`` or return None for chat."""
    raw_basic = _basic_normalize(text)
    if raw_basic in _WAKE_PHRASES:
        return _intent("voice.wake")
    phrase = normalize_voice_text(text)
    if not phrase:
        return None
    if phrase in _END:
        return _intent("voice.end")
    if phrase in _ESTOP:
        return _intent("motion.estop")
    if phrase in _CLEAR_ESTOP:
        return _intent("motion.clear_estop")
    if phrase in _STOP:
        return _intent("motion.stop")
    if phrase in _STOP_ALL:
        return _intent("system.stop_all")
    if phrase in _HELP:
        return _intent("system.help")
    if phrase in _STATUS:
        return _intent("system.status")
    if phrase in _BATTERY:
        return _intent("battery.report")
    if phrase in _MUTE:
        return _intent("audio.mute")
    if phrase in _UNMUTE:
        return _intent("audio.unmute")
    speak_match = re.fullmatch(r"(?:say|speak|announce)\s+(.+)", phrase)
    if speak_match:
        return _intent("audio.speak", text=speak_match.group(1))
    motion = _parse_motion(phrase)
    if motion is not None:
        return motion
    speed = _parse_speed(phrase)
    if speed is not None:
        return speed
    led = _parse_led(phrase)
    if led is not None:
        return led
    gimbal = _parse_gimbal(phrase)
    if gimbal is not None:
        return gimbal
    gray = _parse_gray(phrase)
    if gray is not None:
        return gray
    guard = _parse_front_guard(phrase)
    if guard is not None:
        return guard
    cliff = _parse_cliff(phrase)
    if cliff is not None:
        return cliff
    sonar = _parse_sonar(phrase)
    if sonar is not None:
        return sonar
    unsupported = _parse_unsupported(phrase)
    if unsupported is not None:
        return unsupported
    return None


# Text returned for actions that are deliberately not part of this app.
UNSUPPORTED_REPLIES: dict[str, str] = {
    "vision.report": "Vision isn't available in this app because it has no camera module.",
    "vision.find": "I can't find objects because vision isn't available in this app.",
    "vision.describe": "I can't describe the scene because vision isn't available in this app.",
    "camera.snapshot": "I can't take photos because this app has no camera module.",
    "mode.vision_avoid": "Vision avoidance isn't available in this app.",
    "mode.face_follow": "Face following isn't available in this app.",
    "mode.hand_follow": "Hand following isn't available in this app.",
    "mode.line_follow": "Line following isn't available in this app.",
    "mode.guard_patrol": "Patrol mode isn't available in this app.",
    "mode.gesture_led": "Gesture control isn't available in this app.",
    "mode.dance": "Dancing isn't available in this app.",
    "mode.artbot": "Drawing mode isn't available in this app.",
    "mode.auto_avoid": "Automatic avoidance isn't available in this app.",
    "sonar.target_distance": "Hand-follow target distance isn't available in this app.",
    "line.threshold": "Line following isn't available in this app, so I can't set a line threshold.",
    "motion.wheel_pwm": "Direct wheel PWM calibration isn't available in voice mode.",
}

SUPPORTED_HELP_TEXT = (
    "I can drive forward and backward, turn or curve, set speed, stop, and "
    "engage an emergency stop. I can control LED colors, brightness, blinking "
    "and run an LED self-test. I can pan, tilt, center and scan the camera "
    "gimbal. I can read the sonar and grayscale sensors, set the front guard "
    "and cliff thresholds, report status and battery, mute or unmute my voice, "
    "and stop all actions. Vision, photos, line following, face or hand "
    "following, patrol, gesture control, dancing and drawing aren't available "
    "in this app."
)
