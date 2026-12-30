"""High-level qcar_body example.

Run this inside an Arduino App Lab Python environment after flashing the Qcar firmware.
The helper loop keeps tick() alive while timed motions are active.
"""

import time

from qcar_body import UnoQCar


def run_for(car, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        car.tick()
        time.sleep(0.02)


def main():
    car = UnoQCar()
    if not car.start():
        print("Qcar MCU not available; check the sketch and Bridge.")
        return

    try:
        car.forward(power=40, duration=1.0)
        run_for(car, 1.2)
        car.turn_left(power=40, angle_deg=90)
        run_for(car, 1.2)
    finally:
        car.stop()
        car.shutdown()


if __name__ == "__main__":
    main()
