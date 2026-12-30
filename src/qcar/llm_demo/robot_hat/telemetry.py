"""Telemetry frame parsing for Qcar.

The MCU sends one CSV line:

    seq,uptime_ms,left_pwm,right_pwm,dist_cm,g0,g1,g2,
    yaw_ddeg,roll_ddeg,pitch_ddeg,vbat_mv,mode,flags

yaw/roll/pitch are 0 on the v1 firmware (no IMU yet).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

MODE_NAMES = {
    0: "IDLE",
    1: "MANUAL",
    2: "ESTOP",
    3: "FAULT",
}

FLAG_ESTOP = 1 << 0
FLAG_LOW_BATTERY = 1 << 1
FLAG_STALL = 1 << 2
FLAG_IMU_OK = 1 << 3
FLAG_SONAR_OK = 1 << 4
FLAG_LINE_LOST = 1 << 5
FLAG_CLIFF = 1 << 6
FLAG_CHARGING = 1 << 7
FLAG_NO_BATTERY = 1 << 8
FLAG_AUTO_BLOCKED = 1 << 9
FLAG_AUTO_GUARD = 1 << 10


@dataclass
class Telemetry:
    seq: int = 0
    uptime_ms: int = 0
    left_pwm: int = 0
    right_pwm: int = 0
    distance_cm: int = -1
    gray: tuple[int, int, int] = (0, 0, 0)
    yaw_ddeg: int = 0
    roll_ddeg: int = 0
    pitch_ddeg: int = 0
    battery_mv: int = 0
    mode: int = 0
    flags: int = 0
    timestamp: float = 0.0

    @classmethod
    def parse(cls, text: object) -> "Telemetry | None":
        if isinstance(text, (bytes, bytearray)):
            text = text.decode("utf-8", "ignore")
        if not isinstance(text, str):
            return None

        parts = [part.strip() for part in text.strip().split(",")]
        if len(parts) < 14:
            return None

        try:
            numbers = [int(float(part)) for part in parts[:14]]
        except (TypeError, ValueError):
            return None

        return cls(
            seq=numbers[0],
            uptime_ms=numbers[1],
            left_pwm=numbers[2],
            right_pwm=numbers[3],
            distance_cm=numbers[4],
            gray=(numbers[5], numbers[6], numbers[7]),
            yaw_ddeg=numbers[8],
            roll_ddeg=numbers[9],
            pitch_ddeg=numbers[10],
            battery_mv=numbers[11],
            mode=numbers[12],
            flags=numbers[13],
            timestamp=time.monotonic(),
        )

    # ---- decoded flags -------------------------------------------------
    @property
    def estop(self) -> bool:
        return bool(self.flags & FLAG_ESTOP)

    @property
    def low_battery(self) -> bool:
        return bool(self.flags & FLAG_LOW_BATTERY)

    @property
    def stall(self) -> bool:
        return bool(self.flags & FLAG_STALL)

    @property
    def imu_ok(self) -> bool:
        return bool(self.flags & FLAG_IMU_OK)

    @property
    def sonar_ok(self) -> bool:
        return bool(self.flags & FLAG_SONAR_OK)

    @property
    def line_lost(self) -> bool:
        return bool(self.flags & FLAG_LINE_LOST)

    @property
    def cliff(self) -> bool:
        return bool(self.flags & FLAG_CLIFF)

    @property
    def charging(self) -> bool:
        return bool(self.flags & FLAG_CHARGING)

    @property
    def no_battery(self) -> bool:
        return bool(self.flags & FLAG_NO_BATTERY)

    @property
    def auto_blocked(self) -> bool:
        return bool(self.flags & FLAG_AUTO_BLOCKED)

    @property
    def auto_guard(self) -> bool:
        return bool(self.flags & FLAG_AUTO_GUARD)

    @property
    def mode_name(self) -> str:
        return MODE_NAMES.get(self.mode, f"MODE_{self.mode}")

    @property
    def age(self) -> float:
        if self.timestamp <= 0:
            return 999.0
        return max(0.0, time.monotonic() - self.timestamp)

    def as_dict(self) -> dict:
        return {
            "seq": self.seq,
            "uptime_ms": self.uptime_ms,
            "left_pwm": self.left_pwm,
            "right_pwm": self.right_pwm,
            "distance_cm": self.distance_cm,
            "gray": list(self.gray),
            "yaw_ddeg": self.yaw_ddeg,
            "roll_ddeg": self.roll_ddeg,
            "pitch_ddeg": self.pitch_ddeg,
            "battery_mv": self.battery_mv,
            "mode": self.mode,
            "mode_name": self.mode_name,
            "flags": self.flags,
            "estop": self.estop,
            "low_battery": self.low_battery,
            "no_battery": self.no_battery,
            "sonar_ok": self.sonar_ok,
            "auto_blocked": self.auto_blocked,
            "auto_guard": self.auto_guard,
            "charging": self.charging,
            "age": None if self.timestamp <= 0 else round(self.age, 2),
        }
