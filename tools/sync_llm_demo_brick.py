#!/usr/bin/env python3
"""Sync the shared LLM Brick code from the Registry source into the example.

The Registry copy in ``src/sunfounder/llm_demo`` is the source of truth for the Brick
code. Its local manifest and README are Registry-specific, while the example
needs an un-namespaced custom Brick. This script copies the shared code and
dependencies only; both manifests and README files stay as they are.
"""

from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "src" / "sunfounder" / "llm_demo"
DESTINATION = REPO / "examples" / "cloud_llm_demo" / "bricks" / "llm_demo"

# These files are intentionally different in the local custom Brick.
KEEP_LOCAL = {"brick_config.yaml", "README.md"}


def copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main() -> int:
    if not SOURCE.is_dir():
        raise SystemExit(f"Registry Brick source not found: {SOURCE}")
    if not DESTINATION.is_dir():
        raise SystemExit(f"Example Brick not found: {DESTINATION}")

    for item in sorted(SOURCE.iterdir()):
        if item.name in KEEP_LOCAL or item.name == "__pycache__":
            continue
        target = DESTINATION / item.name
        if item.is_dir():
            shutil.copytree(
                item,
                target,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        else:
            copy_file(item, target)
    print(f"synced {SOURCE} -> {DESTINATION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
