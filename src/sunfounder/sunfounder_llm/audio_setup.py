"""App-owned audio routing for the UNO Q Qcar.

The board image boots with the stock ALSA UCM ``LineOut`` profile.  That profile
exposes the speaker but leaves the headset-microphone capture route disabled.
The app enables only the capture mixer controls it needs, in process, so a
freshly flashed board or a power cycle does not depend on host-side UCM or
systemd edits.  The stock ``LineOut`` profile remains the playback route.

This module is deliberately best-effort: if a control is not present on a
different firmware revision it is reported once and capture continues with the
device selection in ``voice_io``.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
from pathlib import Path

# Mixer controls from the board's stock Headphones use case's "Headset
# microphone" device, plus the TX PCM switch and a high enough capture gain
# for the quiet onboard microphone.  TX_DEC0 Volume 124 is the hardware gain
# the app uses instead of the volatile PipeWire source volume.
CAPTURE_CONTROLS: tuple[tuple[str, str], ...] = (
    ("MultiMedia3 Mixer TX_CODEC_DMA_TX_3", "1"),
    ("ADC2_MIXER Switch", "1"),
    ("ADC2 MUX", "INP2"),
    ("ADC2 Switch", "1"),
    ("TX DEC0 MUX", "SWR_MIC"),
    ("TX SMIC MUX0", "SWR_MIC1"),
    ("TX_AIF1_CAP Mixer DEC0", "1"),
    ("DEC0 MODE", "ADC_DEFAULT"),
    ("TX_DEC0 Volume", "124"),
    ("ADC2 Volume", "0"),
)

_lock = threading.Lock()
_last_log = ""


def card_index() -> str:
    """Return the ALSA card number for the Qcar audio codec (default 0)."""
    try:
        for line in Path("/proc/asound/cards").read_text(encoding="utf-8", errors="replace").splitlines():
            lowered = line.lower()
            if "arduino" in lowered or "imola" in lowered or "qcm2290" in lowered:
                parts = line.split()
                if parts and parts[0].isdigit():
                    return parts[0]
    except Exception:  # noqa: BLE001
        pass
    return "0"


def _report(message: str) -> None:
    global _last_log
    if message != _last_log:
        _last_log = message
        print(message, flush=True)


def ensure_capture_route() -> bool:
    """Enable the onboard headset-mic capture path on the running audio card.

    Called at app start and before every capture so a hot restart of the audio
    services or a fresh power-up cannot leave a half-configured capture path.
    """
    if not sys.platform.startswith("linux"):
        return False
    amixer = shutil.which("amixer")
    if not amixer:
        _report("[AUDIO] capture route unavailable: amixer is not installed")
        return False
    card = card_index()
    failures: list[str] = []
    with _lock:
        for name, value in CAPTURE_CONTROLS:
            try:
                result = subprocess.run(
                    [amixer, "-c", card, "cset", "name=" + name, value],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{name}: {type(exc).__name__}")
                continue
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "").strip().splitlines()
                failures.append(f"{name}: {detail[-1] if detail else 'failed'}")
    if failures:
        _report("[AUDIO] capture route incomplete: " + "; ".join(failures))
        return False
    _report("[AUDIO] capture route ready")
    return True
