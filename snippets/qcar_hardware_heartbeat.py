"""Low-level qcar_hardware example.

Run this inside an Arduino App Lab Python environment after flashing the Qcar firmware
flashed. It sends a short forward pulse while keeping the 20 Hz heartbeat alive.
"""

import time

from qcar_hardware import QCar


def main():
    car = QCar()
    if not car.connect():
        print("Qcar MCU not available; check the sketch and Bridge.")
        return

    try:
        car.forward(40)
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            car.update()
            time.sleep(0.02)
    finally:
        car.stop()
        car.update()


if __name__ == "__main__":
    main()
