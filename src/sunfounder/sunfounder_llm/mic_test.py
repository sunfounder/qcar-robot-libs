"""Microphone-only diagnostic session.

Captures utterances from the board microphone, sends them to the same speech
to-text function used by voice mode, and reports the recognised English text.
It never calls the LLM and never touches the Qcar body, so microphone accuracy
can be checked independently from motion.
"""

from __future__ import annotations

import threading
import time

from .voice_io import NoAudio, NoSpeech, VoiceCancelled


class MicTestSession:
    def __init__(
        self,
        *,
        capture,
        transcribe,
        api_key: str = "",
        send_result,
        send_state,
        log=print,
        now=time.monotonic,
    ) -> None:
        self._capture = capture
        self._transcribe = transcribe
        self._api_key = str(api_key or "").strip()
        self._send_result = send_result
        self._send_state = send_state
        self._log = log
        self._now = now
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._active = False
        self._message = ""

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    @property
    def busy(self) -> bool:
        with self._lock:
            thread = self._thread
            return self._active or (thread is not None and thread.is_alive())

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "active": self._active,
                "message": self._message,
                "ready": bool(self._api_key),
            }

    def start(self) -> tuple[bool, str]:
        with self._lock:
            if self._active:
                return False, "Microphone test is already running."
            if self._thread is not None and self._thread.is_alive():
                return False, "Microphone test is still stopping. Try again in a moment."
            if not self._api_key:
                return (
                    False,
                    "Microphone test needs an OpenAI API key for speech-to-text. "
                    "Set API_KEY in the CloudLLM Brick configuration (with OpenAI), "
            "or set the Brick's VOICE_API_KEY.",
                )
            self._stop.clear()
            self._active = True
            self._message = "Listening for English…"
            self._send_state(
                {
                    "active": True,
                    "message": self._message,
                    "ready": True,
                }
            )
            self._thread = threading.Thread(target=self._run, name="qcar-mic-test", daemon=True)
            self._thread.start()
        return True, ""

    def stop(self) -> bool:
        with self._lock:
            was_active = self._active
            self._stop.set()
            self._active = False
            self._message = "Microphone test stopped."
            if was_active:
                self._send_state(
                    {"active": False, "message": self._message, "ready": True}
                )
        return was_active

    def wait(self, timeout: float | None = None) -> bool:
        with self._lock:
            thread = self._thread
        if thread is None:
            return True
        thread.join(timeout)
        return not thread.is_alive()

    def _finish_error(self, message: str) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            self._active = False
            self._message = message
            self._send_state({"active": False, "message": message, "ready": True})
            self._send_result({"ok": False, "error": message})

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                try:
                    audio = self._capture(self._stop)
                except NoAudio as exc:
                    self._log(f"[MIC TEST] no audio: {exc}")
                    self._finish_error(
                        "No microphone signal: the audio input returned only silence. "
                        "Check that a microphone is connected and enabled."
                    )
                    return
                except NoSpeech:
                    self._send_state(
                        {
                            "active": True,
                            "message": "No speech heard yet — move closer to the microphone.",
                            "ready": True,
                        }
                    )
                    continue
                except VoiceCancelled:
                    return
                except Exception as exc:  # noqa: BLE001
                    self._log(f"[MIC TEST] capture failed: {type(exc).__name__}: {exc}")
                    self._finish_error("Microphone failed to open. Check the audio connection and logs.")
                    return
                if self._stop.is_set():
                    return
                self._send_state(
                    {"active": True, "message": "Transcribing…", "ready": True}
                )
                started = self._now()
                try:
                    text = self._transcribe(audio, self._api_key)
                except Exception as exc:  # noqa: BLE001
                    if self._stop.is_set():
                        return
                    self._log(f"[MIC TEST] transcription failed: {type(exc).__name__}: {exc}")
                    self._finish_error(
                        "Speech recognition failed. Check the OpenAI key, model access and network."
                    )
                    return
                text = str(text or "").strip()
                if not text:
                    self._send_result(
                        {"ok": False, "error": "No English speech recognized. Try again closer to the microphone."}
                    )
                    continue
                elapsed = max(0.0, self._now() - started)
                self._log(f"[MIC TEST] {text!r} ({elapsed:.2f}s)")
                self._send_result(
                    {"ok": True, "text": text, "elapsed_s": round(elapsed, 2)}
                )
        except Exception as exc:  # noqa: BLE001
            self._log(f"[MIC TEST] unexpected failure: {type(exc).__name__}: {exc}")
            self._finish_error("Microphone test stopped after an unexpected error.")
