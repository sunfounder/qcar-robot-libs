"""QCar - hardware API for the Arduino UNO Q robot.

This is a compatibility facade over the modular components:

* :class:`qcar_hardware.device.QCarDevice` - Bridge session, telemetry, heartbeat
* :class:`qcar_hardware.motor.Motors` - wheel PWM and differential drive
* :class:`qcar_hardware.servo.PanTilt` - camera pan/tilt servos
* :class:`qcar_hardware.led.LEDStrip` - 16-LED strip
* :class:`qcar_hardware.sensors.Sensors` - ultrasonic, grayscale, battery
* :class:`qcar_hardware.safety.SafetyGuard` - E-STOP and auto guard

New code can use the components directly; the facade keeps the original QCar
API working for existing applications.

Neo-style usage:

    from qcar_hardware import QCar
    car = QCar()
    car.connect()
    car.forward(50)
    car.set_cam_pan(20)
    car.stop()
"""

from __future__ import annotations

from .bridge import BridgeError
from .config import QCarConfig
from .device import (
    MODE_ESTOP,
    MODE_FAULT,
    MODE_IDLE,
    MODE_MANUAL,
    QCarDevice,
)
from .led import LEDStrip
from .motor import Motors
from .safety import SafetyGuard
from .sensors import Sensors
from .servo import PanTilt
from .telemetry import Telemetry


class QCar:
    def __init__(self, config: QCarConfig | None = None, bridge=None):
        self.device = QCarDevice(config, bridge)
        self.motors = Motors(self.device)
        self.leds = LEDStrip(self.device)
        self.pan_tilt = PanTilt(self.device)
        self.sensors = Sensors(self.device)
        self.safety = SafetyGuard(self.device, self.motors)

        # Neo-style calibration values (kept for compatibility).
        self.line_reference = (1000, 1000, 1000)
        self.cliff_reference = (200, 200, 200)

    # ------------------------------------------------------------------
    # Device properties (compatible with the original monolithic QCar)
    # ------------------------------------------------------------------
    @property
    def cfg(self):
        return self.device.cfg

    @cfg.setter
    def cfg(self, value):
        self.device.cfg = value

    @property
    def bridge(self):
        return self.device.bridge

    @bridge.setter
    def bridge(self, value):
        self.device.bridge = value

    @property
    def telemetry(self):
        return self.device.telemetry

    @telemetry.setter
    def telemetry(self, value):
        self.device.telemetry = value

    @property
    def online(self) -> bool:
        return self.device.online

    @online.setter
    def online(self, value) -> None:
        self.device.online = bool(value)

    @property
    def estopped(self) -> bool:
        return self.device.estopped

    @estopped.setter
    def estopped(self, value) -> None:
        self.device.estopped = bool(value)

    @property
    def last_error(self) -> str:
        return self.device.last_error

    @last_error.setter
    def last_error(self, value: str) -> None:
        self.device.last_error = str(value)

    # ------------------------------------------------------------------
    # Connection / heartbeat
    # ------------------------------------------------------------------
    def _call(self, name: str, *args):
        return self.device._call(name, *args)

    def _write_mode(self, mode: int) -> bool:
        return self.device._write_mode(mode)

    def connect(self, timeout: float = 0.6) -> bool:
        return self.device.connect(timeout)

    def ensure_online(self) -> bool:
        return self.device.ensure_online()

    def on_telemetry(self, csv: object) -> None:
        self.device.on_telemetry(csv)

    def update(self) -> None:
        """Call from the App loop. Sends the MCU heartbeat."""
        self.device.ensure_online()
        self.motors.update()

    # ------------------------------------------------------------------
    # Motion (Neo-style API)
    # ------------------------------------------------------------------
    def drive(self, v_mm_s: float, w_mrad_s: float) -> bool:
        return self.motors.drive(v_mm_s, w_mrad_s)

    def move(self, angle: float, power: float, rotate: float = 0) -> bool:
        return self.motors.move(angle, power, rotate)

    def forward(self, power: int = 50) -> bool:
        return self.motors.forward(power)

    def backward(self, power: int = 50) -> bool:
        return self.motors.backward(power)

    def turn_left(self, power: int = 50) -> bool:
        return self.motors.turn_left(power)

    def turn_right(self, power: int = 50) -> bool:
        return self.motors.turn_right(power)

    def set_wheel_pwm(self, left: int, right: int) -> bool:
        return self.motors.set_wheel_pwm(left, right)

    def stop(self) -> bool:
        return self.motors.stop()

    def estop(self, enabled: bool = True) -> bool:
        return self.safety.estop(enabled)

    def clear_estop(self) -> bool:
        return self.safety.clear_estop()

    def _send_twist(self, v: float, w: float) -> bool:
        return self.motors._send_twist(v, w)

    def _send_wheel_pwm(self, left: int, right: int) -> bool:
        return self.motors._send_wheel_pwm(left, right)

    # ------------------------------------------------------------------
    # Pan-tilt (Neo convention: -90..90, -55..90)
    # ------------------------------------------------------------------
    def set_cam(self, pan_deg: float, tilt_deg: float) -> bool:
        return self.pan_tilt.set(pan_deg, tilt_deg)

    def set_cam_pan(self, angle: float) -> bool:
        return self.pan_tilt.set_pan(angle)

    def set_cam_tilt(self, angle: float) -> bool:
        return self.pan_tilt.set_tilt(angle)

    def center_cam(self) -> bool:
        return self.pan_tilt.center()

    def _apply_servos(self, pan: float, tilt: float) -> bool:
        return self.pan_tilt._apply_servos(pan, tilt)

    # ------------------------------------------------------------------
    # Sensors (cached telemetry - never blocks)
    # ------------------------------------------------------------------
    @property
    def distance_cm(self) -> int:
        return self.sensors.distance_cm

    def read_ultrasonic(self) -> int:
        return self.sensors.read_ultrasonic()

    def read_grayscale(self) -> tuple[int, int, int]:
        return self.sensors.read_grayscale()

    def read_battery_mv(self) -> int:
        return self.sensors.read_battery_mv()

    def read_euler(self):
        """No fused IMU on v1 yet; returns (None, None, None)."""
        return (None, None, None)

    def read_imu(self):
        return None

    def read_imu_raw(self):
        return None

    def read_compass_raw(self):
        return None

    def read_compass(self):
        return None

    def read_compass_angle(self, filter: bool = False):
        return None

    # ------------------------------------------------------------------
    # Neo compatibility shims
    # ------------------------------------------------------------------
    def reset(self) -> None:
        self.stop()
        self.center_cam()

    def set_cam_servos_offset(self, offset) -> None:
        self.pan_tilt.set_offsets(offset)

    def set_line_reference(self, reference) -> None:
        if len(reference) != 3:
            raise TypeError("reference must be a 3-element list")
        self.line_reference = tuple(int(v) for v in reference)

    def set_cliff_reference(self, reference) -> None:
        if len(reference) != 3:
            raise TypeError("reference must be a 3-element list")
        self.cliff_reference = tuple(int(v) for v in reference)

    def move_with_pid(self, angle, power, heading=0, drift=False, angle_flag=False) -> bool:
        """v1 has no fused IMU, so heading hold is unavailable."""
        return self.move(angle, power)

    def set_move_pid(self, kp=None, ki=None, kd=None, out_max=None) -> None:
        """Accepted for Neo compatibility; heading PID arrives with the IMU."""

    def start_imu_fusion(self, with_mag: bool = False) -> bool:
        return False

    def stop_imu_fusion(self) -> None:
        pass

    def set_compass_offset(self, *args, **kwargs) -> None:
        """No compass on v1."""

    def set_compass_magnetic_declination(self, declination) -> None:
        """No compass on v1."""

    def reset_heading(self) -> None:
        """No compass/IMU heading on v1."""

    def set_motors(self, m0_power, m1_power, m2_power, m3_power) -> None:
        raise NotImplementedError(
            "Qcar v1 has two motor channels; use set_wheel_pwm(left, right)"
        )

    def set_motors_direction(self, motors_direction) -> None:
        """Motor direction is a compile-time constant on v1."""

    def stop_motors(self) -> bool:
        return self.stop()

    def set_auto_guard(self, stop_mm: int = 300, enabled: bool = True) -> bool:
        """Enable/disable the MCU-side forward obstacle guard (auto mode)."""
        return self.safety.set_auto_guard(stop_mm, enabled)

    # ------------------------------------------------------------------
    # LEDs
    # ------------------------------------------------------------------
    def set_leds(self, r: int, g: int, b: int, brightness: int = 100) -> bool:
        return self.leds.set_color(r, g, b, brightness)

    def set_led_blink(
        self,
        r: int,
        g: int,
        b: int,
        brightness: int = 100,
        period_ms: int = 250,
    ) -> bool:
        return self.leds.blink(r, g, b, brightness, period_ms)

    def leds_off(self) -> bool:
        return self.leds.off()

    def led_test(self) -> bool:
        return self.leds.test()

    def enable_speaker(self) -> None:
        """Audio is not used by the v1 firmware."""

    def disable_speaker(self) -> None:
        """Audio is not used by the v1 firmware."""

    # ------------------------------------------------------------------
    # Status for the Web UI
    # ------------------------------------------------------------------
    def telemetry_dict(self) -> dict:
        return self.device.telemetry_dict()

    def status(self) -> dict:
        return self.device.status()

    @staticmethod
    def _clamp(value: float, low: float, high: float) -> float:
        return QCarDevice._clamp(value, low, high)
