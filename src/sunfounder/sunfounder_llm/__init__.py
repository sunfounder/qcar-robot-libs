"""Qcar Cloud LLM voice assistant Brick.

This Brick packages the voice/chat/robot runtime and its own Web UI. The host
App supplies the API key, and calls ``sunfounder.sunfounder_llm.app.run()``. The
Qcar firmware is flashed separately and is not part of this Brick.
"""

__version__ = "1.2.0"

from .audio_setup import card_index, ensure_capture_route
from .chat_core import (
    MAX_CHARS,
    ChatBusy,
    ChatService,
    ChatUnavailable,
    choose_api_key,
    choose_provider,
    choose_voice_key,
    clean_text,
    model_id_for_provider,
)
from .mic_test import MicTestSession
from .qcar_hardware import QCar, QCarConfig, Telemetry
from .qcar_body import IDLE, LISTENING, SPEAKING, THINKING, ERROR, UnoQCar
from .voice_actions import ActionResult, VoiceActions, requires_confirmation
from .voice_intents import normalize_voice_text, parse_voice_command
from .voice_io import NoAudio, NoSpeech, Speaker, VoiceCancelled, VoiceError, capture, transcribe
from .voice_session import VoiceSession

__all__ = [
    "ActionResult",
    "ChatBusy",
    "ChatService",
    "ChatUnavailable",
    "ERROR",
    "IDLE",
    "LISTENING",
    "MAX_CHARS",
    "MicTestSession",
    "NoAudio",
    "NoSpeech",
    "QCar",
    "QCarConfig",
    "SPEAKING",
    "Speaker",
    "THINKING",
    "Telemetry",
    "UnoQCar",
    "VoiceActions",
    "VoiceCancelled",
    "VoiceError",
    "VoiceSession",
    "capture",
    "card_index",
    "choose_api_key",
    "choose_provider",
    "choose_voice_key",
    "clean_text",
    "ensure_capture_route",
    "model_id_for_provider",
    "normalize_voice_text",
    "parse_voice_command",
    "requires_confirmation",
    "transcribe",
    "__version__",
]
