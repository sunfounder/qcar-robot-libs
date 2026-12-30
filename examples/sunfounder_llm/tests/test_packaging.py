"""Static checks for the Brick package contract and release layout."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BRICK = ROOT / "src" / "sunfounder" / "sunfounder_llm"
EXAMPLE = ROOT / "examples" / "sunfounder_llm"


class PackagingTests(unittest.TestCase):
    def test_manifest_and_python_version_match(self):
        manifest = (BRICK / "brick_config.yaml").read_text(encoding="utf-8")
        init = (BRICK / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("id: sunfounder:sunfounder_llm", manifest)
        version = re.search(r"^version:\s*(\S+)", manifest, re.MULTILINE).group(1)
        code_version = re.search(r'__version__\s*=\s*"([^"]+)"', init).group(1)
        self.assertEqual(version, code_version)
        self.assertIn("category: ai", manifest)
        self.assertIn("required_devices:", manifest)
        self.assertIn("  - microphone", manifest)
        self.assertIn("  - speaker", manifest)
        self.assertIn("requires_display: webview", manifest)
        self.assertIn("ports:", manifest)

    def test_runtime_requirements_are_declared(self):
        requirements = (BRICK / "requirements.txt").read_text(encoding="utf-8")
        for package in ("edge-tts", "miniaudio"):
            self.assertIn(package, requirements)
        self.assertIn("PyAudio and numpy are provided by the App Lab base image", requirements)
        self.assertNotIn("\npyaudio", requirements)

    def test_no_sketch_is_published_in_examples_or_brick(self):
        for base in (BRICK, EXAMPLE):
            sketches = list(base.rglob("sketch*.ino")) + list(base.rglob("sketch.yaml"))
            self.assertEqual(sketches, [], f"published sketch under {base}")
        self.assertTrue((ROOT / "firmware" / "qcar_llm" / "sketch.ino").is_file())

    def test_example_pins_the_same_brick_version(self):
        manifest = (BRICK / "brick_config.yaml").read_text(encoding="utf-8")
        version = re.search(r"^version:\s*(\S+)", manifest, re.MULTILINE).group(1)
        example = (EXAMPLE / "app.yaml").read_text(encoding="utf-8")
        self.assertIn('version: "' + version + '"', example)
        self.assertIn("sunfounder:sunfounder_llm", example)


if __name__ == "__main__":
    unittest.main()
