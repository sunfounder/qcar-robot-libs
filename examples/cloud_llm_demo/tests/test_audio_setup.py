"""Tests for the app-owned ALSA capture setup."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bricks"))

from llm_demo import audio_setup  # noqa: E402


class AudioSetupTests(unittest.TestCase):
    def test_non_linux_is_a_noop(self) -> None:
        with (
            mock.patch.object(audio_setup.sys, "platform", "win32"),
            mock.patch.object(audio_setup.shutil, "which") as which,
            mock.patch.object(audio_setup.subprocess, "run") as run,
        ):
            self.assertFalse(audio_setup.ensure_capture_route())
            which.assert_not_called()
            run.assert_not_called()

    def test_applies_all_capture_controls_on_linux(self) -> None:
        result = mock.Mock(returncode=0, stdout="", stderr="")
        with (
            mock.patch.object(audio_setup.sys, "platform", "linux"),
            mock.patch.object(audio_setup.shutil, "which", return_value="/usr/bin/amixer"),
            mock.patch.object(
                audio_setup.Path,
                "read_text",
                return_value=" 0 [ArduinoImolaHPH]: qcm2290 - Arduino-Imola-1.0\n",
            ),
            mock.patch.object(audio_setup.subprocess, "run", return_value=result) as run,
        ):
            self.assertTrue(audio_setup.ensure_capture_route())
        self.assertEqual(run.call_count, len(audio_setup.CAPTURE_CONTROLS))
        names = [
            call.args[0][4].removeprefix("name=")
            for call in run.call_args_list
        ]
        values = [call.args[0][5] for call in run.call_args_list]
        self.assertEqual(names, [name for name, _value in audio_setup.CAPTURE_CONTROLS])
        self.assertEqual(values, [value for _name, value in audio_setup.CAPTURE_CONTROLS])
        self.assertIn("TX_DEC0 Volume", names)

    def test_reports_missing_control_once(self) -> None:
        ok = mock.Mock(returncode=0, stdout="", stderr="")
        failed = mock.Mock(returncode=1, stdout="", stderr="Invalid command")
        side_effect = [ok] * (len(audio_setup.CAPTURE_CONTROLS) - 1) + [failed]
        with (
            mock.patch.object(audio_setup.sys, "platform", "linux"),
            mock.patch.object(audio_setup.shutil, "which", return_value="/usr/bin/amixer"),
            mock.patch.object(
                audio_setup.Path,
                "read_text",
                return_value=" 0 [ArduinoImolaHPH]: qcm2290 - Arduino-Imola-1.0\n",
            ),
            mock.patch.object(audio_setup.subprocess, "run", side_effect=side_effect),
        ):
            self.assertFalse(audio_setup.ensure_capture_route())
        self.assertIn("capture route incomplete", audio_setup._last_log)


if __name__ == "__main__":
    unittest.main()
