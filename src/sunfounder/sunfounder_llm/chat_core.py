"""Pure helpers for the Cloud LLM demo (no App Lab imports).

Keeping the text cleaning, provider selection and the busy/ready gate here
means the logic can be unit tested on a PC.  The Brick app runtime owns the
CloudLLM instance, the WebUI adapter and the API-key wiring.
"""

from __future__ import annotations

import threading

MAX_CHARS = 600


class ChatUnavailable(RuntimeError):
    """CloudLLM was not configured or failed to initialise."""


class ChatBusy(RuntimeError):
    """A previous request is still being answered."""


def pick_provider(api_key: str, override: str = "") -> tuple[str, str]:
    """Return ``(provider, model_override)`` for an App Lab CloudLLM config.

    App Lab's CloudLLM brick exposes one generic ``API_KEY`` variable, so the
    key prefix selects the provider when no explicit model override is given:
    ``sk-ant-`` -> Anthropic, ``AIza`` -> Google, otherwise OpenAI.
    """
    key = (api_key or "").strip()
    override = (override or "").strip()
    if override:
        provider = override.split(":", 1)[0].lower() if ":" in override else ""
        return provider or "openai", override
    if key.startswith("sk-ant-"):
        return "anthropic", ""
    if key.startswith("AIza"):
        return "google", ""
    return "openai", ""


# App Lab requires the CloudLLM brick's API_KEY variable to be non-empty at
# start-up.  app.yaml carries this sentinel so the app can boot before the user
# has entered a key; it is treated as "no key configured", never sent anywhere.
PLACEHOLDER_API_KEYS = {
    "EDIT_API_KEY_IN_CLOUD_LLM_BRICK",
    "EDIT_API_KEY_IN_MAIN_PY",  # old host examples
    "optional",  # neutral default for VOICE_API_KEY
}


def _usable_key(value: object) -> str:
    text = str(value or "").strip()
    return "" if text in PLACEHOLDER_API_KEYS else text


def choose_api_key(entry_key: object, env_key: object = "") -> str:
    """A Brick default wins; otherwise fall back to the App Lab env."""
    return _usable_key(entry_key) or _usable_key(env_key)


def choose_provider(api_key: str, provider_setting: object = "auto", base_url: object = "") -> str:
    """Resolve the provider name from the entry-point settings.

    A non-empty API_BASE_URL selects "custom" (an OpenAI-compatible endpoint).
    "auto" uses the key prefix; explicit provider names pass through.
    """
    if str(base_url or "").strip():
        return "custom"
    setting = str(provider_setting or "auto").strip().lower()
    if setting in ("", "auto"):
        return pick_provider(api_key, "")[0]
    if setting in ("openai", "anthropic", "google", "custom"):
        return setting
    raise ValueError(
        f"Unknown API_PROVIDER {setting!r}. Use auto, openai, anthropic, google or custom."
    )


def choose_voice_key(voice_key: object, chat_key: object, provider: str) -> str:
    """OpenAI key for speech-to-text; a dedicated voice key wins.

    An empty VOICE_API_KEY falls back to the chat key only when the chat
    provider is OpenAI (a separate Anthropic/Google/custom key cannot call
    OpenAI's transcription endpoint).
    """
    dedicated = _usable_key(voice_key)
    if dedicated:
        return dedicated
    if provider == "openai":
        return _usable_key(chat_key)
    return ""


def model_id_for_provider(provider: str, model: object) -> str:
    """Prefix a bare model name for an official provider; custom stays raw."""
    model_name = str(model or "").strip()
    if not model_name:
        return ""
    if provider in ("openai", "anthropic", "google"):
        return model_name if ":" in model_name else f"{provider}:{model_name}"
    return model_name


def clean_text(text: object) -> str:
    """Trim a user message and cap its length."""
    return str(text or "").strip()[:MAX_CHARS]


class ChatService:
    """One blocking CloudLLM conversation at a time, with shared memory."""

    def __init__(self, llm=None) -> None:
        self.llm = llm
        self._lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self.llm is not None

    @property
    def busy(self) -> bool:
        """True while ask() or clear() holds the CloudLLM lock."""
        if self.llm is None:
            return False
        if not self._lock.acquire(blocking=False):
            return True
        self._lock.release()
        return False

    def ask(self, text: object) -> str:
        message = clean_text(text)
        if not message:
            raise ValueError("empty message")
        if self.llm is None:
            raise ChatUnavailable("CloudLLM is not configured")
        if not self._lock.acquire(blocking=False):
            raise ChatBusy("CloudLLM is still answering")
        try:
            answer = self.llm.chat(message)
            return str(answer or "").strip()
        finally:
            self._lock.release()

    def clear(self) -> None:
        if self.llm is None:
            return
        with self._lock:
            self.llm.clear_memory()
