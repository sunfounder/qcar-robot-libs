"""Capture a JPEG snapshot with qcar_vision.

Run this inside an Arduino App Lab Python environment with a CSI camera.
"""

from pathlib import Path

from qcar_vision import Vision


def main():
    output = Path("snapshot.jpg")
    with Vision(resolution=(640, 480), fps=10) as vision:
        jpeg = vision.latest_jpeg()
    if not jpeg:
        print("No camera frame was captured.")
        return
    output.write_bytes(jpeg)
    print(f"Saved {output} ({len(jpeg)} bytes)")


if __name__ == "__main__":
    main()
