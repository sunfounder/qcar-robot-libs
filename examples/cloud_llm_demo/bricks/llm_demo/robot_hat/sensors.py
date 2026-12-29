"""Telemetry-backed sensor accessors for Qcar."""

from __future__ import annotations


class Ultrasonic:
    def __init__(self, device):
        self.device = device

    def read(self) -> int:
        return self.device.telemetry.distance_cm


class Grayscale:
    def __init__(self, device):
        self.device = device

    def read(self) -> tuple[int, int, int]:
        return self.device.telemetry.gray


class Battery:
    def __init__(self, device):
        self.device = device

    def read(self) -> int:
        return self.device.telemetry.battery_mv


class Sensors:
    """Cached sensor values; reads never block on the MCU."""

    def __init__(self, device):
        self.device = device
        self.ultrasonic = Ultrasonic(device)
        self.grayscale = Grayscale(device)
        self.battery = Battery(device)

    @property
    def distance_cm(self) -> int:
        return self.device.telemetry.distance_cm

    def read_ultrasonic(self) -> int:
        return self.distance_cm

    def read_grayscale(self) -> tuple[int, int, int]:
        return self.device.telemetry.gray

    def read_battery_mv(self) -> int:
        return self.device.telemetry.battery_mv
