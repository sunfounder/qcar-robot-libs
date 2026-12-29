"""Unit tests for the pure chat helpers (no App Lab, no network)."""

from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bricks"))

from llm_demo.chat_core import (  # noqa: E402
    MAX_CHARS,
    ChatBusy,
    ChatService,
    ChatUnavailable,
    choose_api_key,
    choose_provider,
    choose_voice_key,
    clean_text,
    model_id_for_provider,
    pick_provider,
)


class FakeLLM:
    def __init__(self, block: bool = False, error: Exception | None = None) -> None:
        self.calls = []
        self.cleared = 0
        self.block = block
        self.error = error
        self.entered = threading.Event()
        self.release = threading.Event()

    def chat(self, message: str) -> str:
        self.calls.append(message)
        if self.error is not None:
            raise self.error
        if self.block:
            self.entered.set()
            self.release.wait(2.0)
        return f"echo:{message}"

    def clear_memory(self) -> None:
        self.cleared += 1


class ProviderTests(unittest.TestCase):
    def test_key_prefixes(self) -> None:
        self.assertEqual(pick_provider("sk-ant-api03-abc", ""), ("anthropic", ""))
        self.assertEqual(pick_provider("sk-proj-abc", ""), ("openai", ""))
        self.assertEqual(pick_provider("AIzaSyAbc", ""), ("google", ""))
        self.assertEqual(pick_provider("", ""), ("openai", ""))
        self.assertEqual(pick_provider("", "  "), ("openai", ""))

    def test_model_override(self) -> None:
        self.assertEqual(
            pick_provider("sk-ant-api03-abc", "openai:gpt-5-mini"),
            ("openai", "openai:gpt-5-mini"),
        )
        self.assertEqual(
            pick_provider("sk-proj-abc", "anthropic:claude-sonnet-5"),
            ("anthropic", "anthropic:claude-sonnet-5"),
        )
        self.assertEqual(
            pick_provider("x", "some-local-model"),
            ("openai", "some-local-model"),
        )

    def test_entry_point_api_key_precedence(self) -> None:
        self.assertEqual(choose_api_key("entry-key", "env-key"), "entry-key")
        self.assertEqual(choose_api_key("  entry-key  ", "env-key"), "entry-key")
        self.assertEqual(choose_api_key("", "env-key"), "env-key")
        self.assertEqual(choose_api_key("   ", "  env-key  "), "env-key")
        self.assertEqual(choose_api_key(None, None), "")
        # The app.yaml sentinel satisfies App Lab but is never a real key.
        self.assertEqual(
            choose_api_key("EDIT_API_KEY_IN_MAIN_PY", "sk-real-key"),
            "sk-real-key",
        )
        self.assertEqual(choose_api_key("", "EDIT_API_KEY_IN_MAIN_PY"), "")

    def test_provider_selection(self) -> None:
        self.assertEqual(choose_provider("sk-ant-abc", "auto"), "anthropic")
        self.assertEqual(choose_provider("sk-abc", "auto"), "openai")
        self.assertEqual(choose_provider("AIza-abc", "auto"), "google")
        self.assertEqual(choose_provider("whatever", "openai"), "openai")
        self.assertEqual(choose_provider("whatever", "custom"), "custom")
        self.assertEqual(
            choose_provider("whatever", "openai", "https://api.example/v1"),
            "custom",
        )
        with self.assertRaises(ValueError):
            choose_provider("whatever", "not-a-provider")

    def test_voice_key_selection(self) -> None:
        self.assertEqual(choose_voice_key("sk-voice", "sk-chat", "openai"), "sk-voice")
        self.assertEqual(choose_voice_key("", "sk-openai", "openai"), "sk-openai")
        self.assertEqual(choose_voice_key("", "sk-ant-chat", "anthropic"), "")
        self.assertEqual(choose_voice_key("", "AIza-chat", "google"), "")
        self.assertEqual(choose_voice_key("", "sk-chat", "custom"), "")
        self.assertEqual(
            choose_voice_key("EDIT_API_KEY_IN_MAIN_PY", "sk-openai", "openai"),
            "sk-openai",
        )
        self.assertEqual(choose_voice_key("", "", "openai"), "")

    def test_model_id_for_provider(self) -> None:
        self.assertEqual(model_id_for_provider("openai", "gpt-4o-mini"), "openai:gpt-4o-mini")
        self.assertEqual(model_id_for_provider("openai", "openai:gpt-5-mini"), "openai:gpt-5-mini")
        self.assertEqual(model_id_for_provider("anthropic", "claude-sonnet-5"), "anthropic:claude-sonnet-5")
        self.assertEqual(model_id_for_provider("google", "gemini-3-flash"), "google:gemini-3-flash")
        self.assertEqual(model_id_for_provider("openai", ""), "")
        self.assertEqual(model_id_for_provider("custom", "deepseek-chat"), "deepseek-chat")
        self.assertEqual(model_id_for_provider("custom", "qwen3:4b"), "qwen3:4b")


class CleanTextTests(unittest.TestCase):
    def test_trim_and_cap(self) -> None:
        self.assertEqual(clean_text("  hello  "), "hello")
        self.assertEqual(clean_text(None), "")
        self.assertEqual(clean_text(123), "123")
        self.assertEqual(len(clean_text("x" * (MAX_CHARS + 200))), MAX_CHARS)


class ChatServiceTests(unittest.TestCase):
    def test_ask_and_clear(self) -> None:
        fake = FakeLLM()
        service = ChatService(fake)
        self.assertTrue(service.ready)
        self.assertEqual(service.ask("  hi  "), "echo:hi")
        self.assertEqual(fake.calls, ["hi"])
        service.clear()
        self.assertEqual(fake.cleared, 1)

    def test_blank_message_is_rejected(self) -> None:
        fake = FakeLLM()
        service = ChatService(fake)
        with self.assertRaises(ValueError):
            service.ask("   ")
        self.assertEqual(fake.calls, [])

    def test_unavailable_without_llm(self) -> None:
        service = ChatService(None)
        self.assertFalse(service.ready)
        with self.assertRaises(ChatUnavailable):
            service.ask("hello")
        service.clear()  # no-op

    def test_busy_flag(self) -> None:
        self.assertFalse(ChatService(None).busy)
        fake = FakeLLM(block=True)
        service = ChatService(fake)
        self.assertFalse(service.busy)
        worker = threading.Thread(target=lambda: service.ask("hi"))
        worker.start()
        self.assertTrue(fake.entered.wait(2.0))
        self.assertTrue(service.busy)
        fake.release.set()
        worker.join(2.0)
        self.assertFalse(service.busy)

    def test_one_request_at_a_time(self) -> None:
        fake = FakeLLM(block=True)
        service = ChatService(fake)
        result = {}

        def run() -> None:
            result["reply"] = service.ask("first")

        worker = threading.Thread(target=run)
        worker.start()
        self.assertTrue(fake.entered.wait(2.0))
        with self.assertRaises(ChatBusy):
            service.ask("second")
        fake.release.set()
        worker.join(2.0)
        self.assertEqual(result["reply"], "echo:first")
        self.assertEqual(fake.calls, ["first"])

    def test_provider_error_propagates(self) -> None:
        fake = FakeLLM(error=RuntimeError("provider down"))
        service = ChatService(fake)
        with self.assertRaises(RuntimeError):
            service.ask("hello")


if __name__ == "__main__":
    unittest.main()
