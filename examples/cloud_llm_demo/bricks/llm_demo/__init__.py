"""Qcar Cloud LLM voice assistant Brick.

This Brick packages the reusable voice/chat/robot core of the Qcar Cloud LLM
Demo. The host App keeps its Web UI assets, ``main.py`` wiring and Qcar
``sketch/``; it imports these components from this Brick.
"""

__version__ = "1.0.0"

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
from .robot_hat import QCar, QCarConfig, Telemetry
from .unoq_car import IDLE, LISTENING, SPEAKING, THINKING, ERROR, UnoQCar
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
