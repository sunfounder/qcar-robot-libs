"""16-LED strip control for Qcar."""

from __future__ import annotations

from .bridge import BridgeError


class LEDStrip:
    def __init__(self, device):
        self.device = device

    def set_color(self, r: int, g: int, b: int, brightness: int = 100) -> bool:
        """Set all 16 WS2812 LEDs to one solid RGB colour."""
        r = max(0, min(255, int(r)))
        g = max(0, min(255, int(g)))
        b = max(0, min(255, int(b)))
        brightness = max(0, min(100, int(brightness)))
        try:
            return int(self.device._call("set_leds", r, g, b, brightness)) == 0
        except BridgeError as exc:
            self.device.record_error(exc)
            return False

    def blink(
        self,
        r: int,
        g: int,
        b: int,
        brightness: int = 100,
        period_ms: int = 250,
    ) -> bool:
        """Blink the strip; the MCU owns the timing."""
        r = max(0, min(255, int(r)))
        g = max(0, min(255, int(g)))
        b = max(0, min(255, int(b)))
        brightness = max(0, min(100, int(brightness)))
        period_ms = max(100, min(5000, int(period_ms)))
        try:
            return int(
                self.device._call("set_led_blink", r, g, b, brightness, period_ms)
            ) == 0
        except BridgeError as exc:
            self.device.record_error(exc)
            return False

    def off(self) -> bool:
        try:
            return int(self.device._call("leds_off")) == 0
        except BridgeError as exc:
            self.device.record_error(exc)
            return False

    def test(self) -> bool:
        try:
            return int(self.device._call("led_test")) == 0
        except BridgeError as exc:
            self.device.record_error(exc)
            return False
