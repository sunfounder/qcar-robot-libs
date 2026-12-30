"""Voice I/O for the Qcar Cloud LLM demo.

capture() is a bounded microphone capture with a simple energy VAD; transcribe()
sends the resulting WAV to OpenAI's transcription endpoint; Speaker uses Edge TTS
and plays through the Qcar audio card.

The capture and transcription flow is adapted from the working Qcar AI Vision
Assistant app on this lab board. No recording is stored on disk.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import uuid
import wave
from collections import deque
from pathlib import Path

from .audio_setup import card_index, ensure_capture_route

STT_URL = "https://api.openai.com/v1/audio/transcriptions"
STT_MODEL = "gpt-transcribe"
MAX_TEXT_CHARS = 300

# Hardware DAC level. 37 was about 25% in listening tests; 8 is about 5%.
HARDWARE_VOLUME = 8
HARDWARE_CONTROLS = ("RX_RX0 Digital", "RX_RX1 Digital")


class VoiceError(RuntimeError):
    """Microphone, transcription or audio-playback failure."""


class NoSpeech(VoiceError):
    """No usable speech was heard before the listening window ended."""


class NoAudio(VoiceError):
    """The capture stream returned only digital silence (no microphone signal)."""


class VoiceCancelled(VoiceError):
    """The user stopped the voice session while capture was in progress."""


class _AlsaRecordStream:
    """Read raw S16_LE blocks from ``arecord`` without PortAudio enumeration.

    The stock LineOut UCM profile does not list ``hw:0,2`` through PortAudio,
    while the raw ALSA PCM still works once the app enables the capture mixer
    path.  This fallback keeps the app independent of host UCM profiles.
    """

    def __init__(self, arecord: str, device: str, *, rate: int = 48000, channels: int = 1) -> None:
        self._channels = channels
        self._bytes_per_frame = channels * 2
        self._proc = subprocess.Popen(
            [
                arecord,
                "-q",
                "-D",
                device,
                "-f",
                "S16_LE",
                "-r",
                str(rate),
                "-c",
                str(channels),
                "-t",
                "raw",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )

    def read(self, frames: int, exception_on_overflow: bool = False) -> bytes:
        size = frames * self._bytes_per_frame
        chunks: list[bytes] = []
        remaining = size
        while remaining > 0:
            chunk = self._proc.stdout.read(remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        if len(data) < size:
            raise VoiceError("Microphone capture stopped unexpectedly.")
        return data

    def close(self) -> None:
        proc = self._proc
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
        except Exception:  # noqa: BLE001
            pass


def capture(ready=None, stop_event=None, wait_s: float = 6.0, on_speech_start=None) -> bytes:
    """Capture one utterance from the board microphone and return WAV bytes.

    ``wait_s`` bounds how long we wait for speech to begin; recording itself is
    capped at about ten seconds and ends after a short pause. ``ready`` is
    called once the microphone stream is open; ``on_speech_start`` is called
    once when speech is first detected (used to pause motor liveliness).
    """
    try:
        import numpy as np
        import pyaudio
    except Exception as exc:  # noqa: BLE001
        raise VoiceError("PyAudio/numpy are unavailable in this app image.") from exc

    ensure_capture_route()
    pa = pyaudio.PyAudio()
    stream = None
    rate, channels = 48000, 1
    try:
        # Prefer a direct hardware capture device over the virtual default/pipewire
        # inputs. On the UNO Q, the virtual default input can report full-scale
        # noise while the real capture PCM (hw:0,2, the headset-mic path) is sane.
        candidates: list[tuple[int, str]] = []
        seen: set[int] = set()

        def add_candidate(info) -> None:
            try:
                index = int(info.get("index"))
            except (TypeError, ValueError):
                return
            if index in seen or not info.get("maxInputChannels"):
                return
            seen.add(index)
            candidates.append((index, str(info.get("name", ""))))

        try:
            add_candidate(pa.get_default_input_device_info())
        except Exception:  # noqa: BLE001
            pass
        for index in range(pa.get_device_count()):
            try:
                add_candidate(pa.get_device_info_by_index(index))
            except Exception:  # noqa: BLE001
                continue

        def rank(item: tuple[int, str]) -> int:
            name = item[1].lower()
            if "(hw:" in name:
                return 0
            if "plug_card" in name or "dsnoop" in name:
                return 1
            if name in ("pipewire", "default", "sysdefault"):
                return 3
            return 2

        candidates.sort(key=lambda item: (rank(item), item[0]))
        selected_name = ""
        has_direct_hardware = any("(hw:" in name for _index, name in candidates)
        if not has_direct_hardware:
            # The stock LineOut UCM profile exposes no PortAudio capture device,
            # but the kernel's hw:0,2 capture PCM works once the app enables the
            # capture mixer route (above). Stream it with arecord so no host UCM
            # change is required.
            arecord = shutil.which("arecord")
            if arecord:
                device = f"hw:{card_index()},2"
                try:
                    stream = _AlsaRecordStream(arecord, device)
                    rate, channels = 48000, 1
                    selected_name = device + " (arecord)"
                except Exception as exc:  # noqa: BLE001
                    print(f"[VOICE] arecord capture unavailable: {type(exc).__name__}: {exc}", flush=True)
                    stream = None
        if stream is None:
            for index, device_name in candidates:
                for candidate_rate in (48000, 16000, 44100):
                    for candidate_channels in (1, 2):
                        try:
                            stream = pa.open(
                                format=pyaudio.paInt16,
                                channels=candidate_channels,
                                rate=candidate_rate,
                                input=True,
                                input_device_index=index,
                                frames_per_buffer=candidate_rate // 25,
                            )
                            rate, channels = candidate_rate, candidate_channels
                            selected_name = device_name
                            break
                        except Exception:  # noqa: BLE001 - try the next format
                            continue
                    if stream is not None:
                        break
                if stream is not None:
                    break
        if stream is None:
            raise VoiceError("No Qcar microphone input. Check the audio card / AVIO connection.")
        print(
            f"[VOICE] input device: {selected_name!r} @ {rate} Hz x{channels}",
            flush=True,
        )

        if ready is not None:
            ready()

        pre = deque(maxlen=10)
        frames: list[bytes] = []
        hits = quiet = 0
        floor = 160.0
        warmup_levels: list[float] = []
        warmup_blocks = 8  # ~0.32 s of ambient-noise calibration before arming the VAD
        speech_started = False
        peak_seen = 0
        wait_blocks = max(3, int(float(wait_s) * 25))
        for k in range(250):
            if stop_event is not None and stop_event.is_set():
                raise VoiceCancelled("voice capture cancelled")
            raw = stream.read(rate // 25, exception_on_overflow=False)
            samples = np.frombuffer(raw, dtype="<i2").reshape(-1, channels)
            if samples.size:
                block_peak = int(np.max(np.abs(samples.astype(np.int32))))
                if block_peak > peak_seen:
                    peak_seen = block_peak
            power = samples.std(axis=0)
            channel = int(power.argmax())
            level = float(power[channel])
            block = samples[:, channel].tobytes()
            if not frames:
                pre.append(block)
                if k < warmup_blocks:
                    warmup_levels.append(level)
                    if k == warmup_blocks - 1 and warmup_levels:
                        floor = max(40.0, sum(warmup_levels) / len(warmup_levels))
                    continue
                if level > max(160.0, floor * 2.7):
                    hits += 1
                else:
                    hits = 0
                    floor = 0.85 * floor + 0.15 * level
                if hits >= 3:
                    frames.extend(pre)
                    quiet = 0
                    if not speech_started:
                        speech_started = True
                        if on_speech_start is not None:
                            on_speech_start()
                elif k >= wait_blocks + 2:
                    print(
                        f"[VOICE] no speech heard (floor={floor:.0f}, peak={peak_seen})",
                        flush=True,
                    )
                    if peak_seen == 0:
                        raise NoAudio(
                            "Microphone input returned only silence. "
                            "Check that a microphone is connected and enabled."
                        )
                    raise NoSpeech("No speech heard. Move closer to the microphone and try again.")
            else:
                frames.append(block)
                quiet = quiet + 1 if level < max(110.0, floor * 2.0) else 0
                if quiet >= 19:
                    break
        if not frames and peak_seen == 0:
            raise NoAudio(
                "Microphone input returned only silence. "
                "Check that a microphone is connected and enabled."
            )
        if not frames or len(frames) - quiet < 9:
            print(
                f"[VOICE] recording too short (floor={floor:.0f}, peak={peak_seen})",
                flush=True,
            )
            raise NoSpeech("No speech heard. Move closer to the microphone and try again.")

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            wav.writeframes(b"".join(frames))
        return buffer.getvalue()
    finally:
        if stream is not None:
            try:
                stream.close()
            except Exception:  # noqa: BLE001
                pass
        try:
            pa.terminate()
        except Exception:  # noqa: BLE001
            pass


def transcribe(audio: bytes, api_key: str, *, model: str = STT_MODEL, timeout: float = 25.0) -> str:
    """Send WAV bytes to OpenAI transcription and return the recognized text."""
    key = str(api_key or "").strip()
    if not key:
        raise VoiceError(
            "Speech API key unavailable. Set API_KEY in the CloudLLM Brick "
            "configuration or VOICE_API_KEY in this Brick."
        )
    boundary = uuid.uuid4().hex

    def part(field: str) -> bytes:
        return ('--' + boundary + '\r\nContent-Disposition: form-data; name="' + field + '"').encode()

    body = (
        part("model")
        + b"\r\n\r\n"
        + model.encode()
        + b"\r\n"
        + part("file")
        + b'; filename="question.wav"\r\nContent-Type: audio/wav\r\n\r\n'
        + audio
        + ("\r\n--" + boundary + "--\r\n").encode()
    )
    request = urllib.request.Request(
        STT_URL,
        data=body,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "multipart/form-data; boundary=" + boundary,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = json.load(response).get("text", "").strip()
    except urllib.error.HTTPError as exc:
        raise VoiceError(
            f"Speech API returned HTTP {exc.code}. Check the OpenAI key and speech access."
        ) from None
    except Exception as exc:  # noqa: BLE001
        raise VoiceError("Speech API request failed. Check the network and try again.") from exc
    return str(text or "")[:MAX_TEXT_CHARS]


class Speaker:
    """Edge TTS synthesis plus playback on the Qcar audio output."""

    def __init__(self) -> None:
        self._device = None
        self._pa = None

    def close(self) -> None:
        """Release the cached PyAudio instance (best effort)."""
        pa = self._pa
        self._pa = None
        self._device = None
        if pa is not None:
            try:
                pa.terminate()
            except Exception:  # noqa: BLE001
                pass

    def say(self, text: str, voice: str) -> None:
        import edge_tts
        import miniaudio
        import pyaudio

        if re.search(r"[一-鿿]", text):
            voice = "zh-CN-XiaoxiaoNeural"

        async def synth() -> bytes:
            result = bytearray()
            async for chunk in edge_tts.Communicate(text, voice).stream():
                if chunk["type"] == "audio":
                    result.extend(chunk["data"])
            return bytes(result)

        async def request() -> bytes:
            return await asyncio.wait_for(synth(), timeout=30)

        data = miniaudio.decode(
            asyncio.run(request()),
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=1,
            sample_rate=48000,
        )
        if self._pa is None:
            self._pa = pyaudio.PyAudio()
            self._apply_hardware_volume()
        with tempfile.TemporaryDirectory() as folder:
            path = folder + "/answer.wav"
            with wave.open(path, "wb") as wav:
                wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                wav.writeframes(data.samples.tobytes())
            self._play(path)

    @staticmethod
    def _enable_analog_outputs() -> None:
        # EAR / LO RDAC default to off on this board; without them the speaker is quiet.
        for name in ("EAR_RDAC Switch", "LO_RDAC Switch"):
            try:
                subprocess.run(
                    ["amixer", "-c", "0", "cset", "name=" + name, "on"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[tts] {name} failed: {exc}", flush=True)

    def _apply_hardware_volume(self) -> None:
        self._enable_analog_outputs()
        try:
            import alsaaudio

            for name in HARDWARE_CONTROLS:
                mixer = alsaaudio.Mixer(name, cardindex=0)
                mixer.setvolume(HARDWARE_VOLUME)
            print(f"[tts] ALSA DAC={HARDWARE_VOLUME}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[tts] mixer unavailable: {exc}", flush=True)

    def _pick_devices(self):
        # Prefer the direct hardware output (e.g. hw:0,1 on LineOut). The virtual
        # pipewire/default outputs can block on this board. Rotating profiles also
        # change device indexes, so re-enumerate every time rather than pinning a
        # cached index forever.
        ranked: list[tuple[int, int]] = []
        seen: set[int] = set()
        try:
            default_info = self._pa.get_default_output_device_info()
            default_index = int(default_info.get("index"))
            ranked.append((2, default_index))
            seen.add(default_index)
        except Exception:  # noqa: BLE001
            default_index = None
        for index in range(self._pa.get_device_count()):
            try:
                info = self._pa.get_device_info_by_index(index)
            except Exception:  # noqa: BLE001
                continue
            if index in seen or not info.get("maxOutputChannels"):
                continue
            name = str(info.get("name", "")).lower()
            if "(hw:" in name:
                priority = 0
            elif name in ("pipewire", "default", "sysdefault"):
                priority = 3
            else:
                priority = 1
            ranked.append((priority, index))
        ranked.sort(key=lambda item: (item[0], item[1]))
        devices = [index for _priority, index in ranked]
        if None not in devices:
            devices.append(None)
        return devices or [None]

    def _play(self, path: Path) -> None:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            width = wf.getsampwidth()
            rate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())

        last_error = None
        for index in self._pick_devices():
            try:
                stream = self._pa.open(
                    format=self._pa.get_format_from_width(width),
                    channels=channels,
                    rate=rate,
                    output=True,
                    output_device_index=index,
                )
            except Exception as exc:  # noqa: BLE001 - try the next output device
                last_error = exc
                continue
            if self._device != index:
                self._device = index
                print(f"[tts] output device {index}", flush=True)
            try:
                stream.write(frames)
            finally:
                stream.stop_stream()
                stream.close()
            return
        raise last_error if last_error else RuntimeError("no output device")
