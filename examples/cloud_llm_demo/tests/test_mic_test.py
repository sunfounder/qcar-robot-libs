"""Tests for the microphone-only diagnostic session (no hardware, no cloud)."""

from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bricks"))

from llm_demo.mic_test import MicTestSession  # noqa: E402
from llm_demo.voice_io import NoAudio, NoSpeech, VoiceCancelled, VoiceError  # noqa: E402


class MicTestSessionTests(unittest.TestCase):
    def make_session(self, *, key="sk-mic-test", script=None, transcripts=None):
        self.states = []
        self.results = []
        self.transcribe_keys = []
        self.transcribe_calls = []
        self.capture_calls = 0
        self.blocked = threading.Event()
        self.script = list(script or [])
        self.transcripts = list(transcripts or [])

        def capture(stop_event):
            self.capture_calls += 1
            if self.script:
                item = self.script.pop(0)
                if isinstance(item, BaseException):
                    raise item
                return item
            self.blocked.set()
            while not stop_event.is_set():
                time.sleep(0.002)
            raise VoiceCancelled("stopped")

        def transcribe(audio, api_key):
            self.transcribe_keys.append(api_key)
            self.transcribe_calls.append(audio)
            if self.transcripts:
                item = self.transcripts.pop(0)
                if isinstance(item, BaseException):
                    raise item
                return item
            return ""

        self.session = MicTestSession(
            capture=capture,
            transcribe=transcribe,
            api_key=key,
            send_result=self.results.append,
            send_state=self.states.append,
            log=lambda _message: None,
        )
        return self.session

    def wait_until(self, predicate, timeout=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(0.005)
        return predicate()

    def test_start_requires_speech_key(self) -> None:
        session = self.make_session(key="")
        ok, message = session.start()
        self.assertFalse(ok)
        self.assertIn("OpenAI API key", message)
        self.assertEqual(self.states, [])
        self.assertEqual(self.capture_calls, 0)
        self.assertFalse(session.active)

    def test_reports_transcripts_and_keeps_listening(self) -> None:
        session = self.make_session(
            script=[b"one", b"two"],
            transcripts=["turn left", "turn right"],
        )
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(self.wait_until(lambda: len(self.results) >= 2))
        self.assertEqual([r["text"] for r in self.results], ["turn left", "turn right"])
        self.assertEqual(self.transcribe_keys, ["sk-mic-test", "sk-mic-test"])
        self.assertTrue(self.states[0]["active"])
        self.assertTrue(self.wait_until(self.blocked.is_set))
        self.assertTrue(session.active)
        self.assertTrue(session.stop())
        self.assertTrue(session.wait(2.0))
        self.assertFalse(self.states[-1]["active"])
        self.assertFalse(session.active)

    def test_no_speech_is_ignored_and_capture_continues(self) -> None:
        session = self.make_session(
            script=[NoSpeech("quiet"), b"audio"],
            transcripts=["hello qcar"],
        )
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(self.wait_until(lambda: len(self.results) == 1))
        self.assertEqual(self.results[0]["text"], "hello qcar")
        self.assertGreaterEqual(self.capture_calls, 2)
        self.assertTrue(session.stop())
        self.assertTrue(session.wait(2.0))

    def test_silent_audio_input_ends_the_test_with_an_error(self) -> None:
        session = self.make_session(script=[NoAudio("only silence")])
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertFalse(session.active)
        self.assertFalse(self.states[-1]["active"])
        self.assertEqual(self.results[-1]["ok"], False)
        self.assertIn("No microphone signal", self.results[-1]["error"])

    def test_capture_error_ends_the_test_with_an_error(self) -> None:
        session = self.make_session(script=[VoiceError("no microphone")])
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertFalse(session.active)
        self.assertFalse(self.states[-1]["active"])
        self.assertEqual(self.results[-1]["ok"], False)
        self.assertIn("Microphone failed to open", self.results[-1]["error"])

    def test_transcription_error_ends_the_test_with_an_error(self) -> None:
        session = self.make_session(script=[b"audio"], transcripts=[VoiceError("HTTP 401")])
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertFalse(session.active)
        self.assertFalse(self.states[-1]["active"])
        self.assertEqual(self.results[-1]["ok"], False)
        self.assertIn("Speech recognition failed", self.results[-1]["error"])


if __name__ == "__main__":
    unittest.main()
