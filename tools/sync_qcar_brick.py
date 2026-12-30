"""Copy the Qcar libraries into the Brick's vendored package tree.

The standalone libraries under ``libs/`` are authoritative.  The Brick carries
copies so the Registry package is self-contained; qcar_body's import of
qcar_hardware must be relative inside the Brick package.  Run this after
changing either standalone library, then run the tests.

Use ``--check`` in CI: it exits non-zero when the Brick copies are stale.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRICK = ROOT / "src" / "sunfounder" / "sunfounder_llm"
PACKAGES = ("qcar_hardware", "qcar_body")


def desired_files(package: str) -> dict[Path, str]:
    source = ROOT / "libs" / package / package
    destination = BRICK / package
    result: dict[Path, str] = {}
    for path in sorted(source.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if package == "qcar_body" and path.name == "car.py":
            text = text.replace(
                "from qcar_hardware import QCar",
                "from ..qcar_hardware import QCar",
            )
        result[destination / path.name] = text
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="report drift without writing")
    args = parser.parse_args()

    stale = False
    for package in PACKAGES:
        destination = BRICK / package
        expected = desired_files(package)
        existing = {path for path in destination.glob("*.py")} if destination.exists() else set()
        for path, text in expected.items():
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != text:
                stale = True
                if args.check:
                    print(f"stale: {path.relative_to(ROOT)}")
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding="utf-8", newline="\n")
                    print(f"synced: {path.relative_to(ROOT)}")
        for path in sorted(existing - set(expected)):
            stale = True
            if args.check:
                print(f"extra: {path.relative_to(ROOT)}")
            else:
                path.unlink()
                print(f"removed: {path.relative_to(ROOT)}")

    if args.check and stale:
        return 1
    if args.check:
        print("brick vendored qcar libraries are in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())
