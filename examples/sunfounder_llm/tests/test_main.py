"""Smoke tests for the Brick app runtime with stubbed App Lab modules."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[3] / "src"
MAIN_PATH = SRC_DIR / "sunfounder" / "sunfounder_llm" / "app.py"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sunfounder.sunfounder_llm import qcar_hardware as brick_qcar_hardware  # noqa: E402


class FakeCloudModel:
    ANTHROPIC_CLAUDE = "fake-anthropic"
    OPENAI_GPT = "fake-openai"
    GOOGLE_GEMINI = "fake-google"


class FakeCloudLLM:
    instances = []

    def __init__(self, model=None, system_prompt="", api_key="", timeout=None, **kwargs):
        self.model = model
        self.system_prompt = system_prompt
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = kwargs.get("base_url")
        self.temperature = kwargs.get("temperature")
        self.max_tokens = kwargs.get("max_tokens")
        self.memory_max = None
        self.calls = []
        self.cleared = 0
        self.error = None
        type(self).instances.append(self)

    def with_memory(self, max_messages=10):
        self.memory_max = max_messages
        return self

    def chat(self, message):
        self.calls.append(message)
        if self.error is not None:
            raise self.error
        return f"Fake cloud reply: {message}"

    def clear_memory(self):
        self.cleared += 1


class FakeWebUI:
    instances = []

    def __init__(self, *args, **kwargs):
        self.handlers = {}
        self.sent = []
        type(self).instances.append(self)

    def on_message(self, name, handler):
        self.handlers[name] = handler

    def send_message(self, name, payload, client=None):
        self.sent.append((name, payload, client))


class FakeApp:
    runs = []

    @staticmethod
    def run(user_loop=None, **kwargs):
        FakeApp.runs.append(user_loop)


class FakeBridge:
    provided = []

    @staticmethod
    def provide(name, callback):
        FakeBridge.provided.append(name)


class FakeQCar:
    instances = []

    def __init__(self):
        self.online = True
        self.estopped = False
        self.telemetry = types.SimpleNamespace(estop=False, no_battery=False, gray=(60, 60, 60))
        self.connect_calls = 0
        self.leds = []
        self.cams = []
        self.drives = []
        self.pwms = []
        self.stops = 0
        type(self).instances.append(self)

    def on_telemetry(self, csv):
        return None

    def connect(self, timeout=1.0):
        self.connect_calls += 1
        return True

    def estop(self, value):
        self.estopped = bool(value)

    def update(self):
        return None

    def set_leds(self, *values):
        self.leds.append(tuple(values))

    def leds_off(self):
        return None

    def set_cam(self, pan, tilt):
        self.cams.append((pan, tilt))

    def drive(self, speed, yaw):
        self.drives.append((speed, yaw))

    def set_wheel_pwm(self, left, right):
        self.pwms.append((left, right))

    def stop(self):
        self.stops += 1


def install_stubs() -> None:
    arduino = types.ModuleType("arduino")
    app_utils = types.ModuleType("arduino.app_utils")
    app_utils.App = FakeApp
    app_utils.Bridge = FakeBridge
    bricks = types.ModuleType("arduino.app_bricks")
    web_ui = types.ModuleType("arduino.app_bricks.web_ui")
    web_ui.WebUI = FakeWebUI
    cloud_llm = types.ModuleType("arduino.app_bricks.cloud_llm")
    cloud_llm.CloudLLM = FakeCloudLLM
    cloud_llm.CloudModel = FakeCloudModel
    arduino.app_utils = app_utils
    arduino.app_bricks = bricks
    bricks.web_ui = web_ui
    bricks.cloud_llm = cloud_llm
    sys.modules["arduino"] = arduino
    sys.modules["arduino.app_utils"] = app_utils
    sys.modules["arduino.app_bricks"] = bricks
    sys.modules["arduino.app_bricks.web_ui"] = web_ui
    sys.modules["arduino.app_bricks.cloud_llm"] = cloud_llm
    qcar_module = types.ModuleType("qcar")
    qcar_module.QCar = FakeQCar
    sys.modules["qcar"] = qcar_module
    # main.py imports the Brick's qcar_hardware facade; point it at the fake car.
    brick_qcar_hardware.QCar = FakeQCar


install_stubs()


class MainTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_key = os.environ.get("API_KEY")
        os.environ.pop("API_KEY", None)

    def tearDown(self) -> None:
        if self._old_key is None:
            os.environ.pop("API_KEY", None)
        else:
            os.environ["API_KEY"] = self._old_key

    def load_main(self, api_key: str, *, entry_key=None, entry_provider=None,
                  entry_model=None, entry_base_url=None, entry_voice_key=None,
                  speak_text_replies=False):
        os.environ["API_KEY"] = api_key
        FakeCloudLLM.instances = []
        FakeWebUI.instances = []
        FakeApp.runs = []
        FakeBridge.provided = []
        FakeQCar.instances = []

        source = MAIN_PATH.read_text(encoding="utf-8")
        replacements = [
            ('API_KEY = ""', entry_key),
            ('API_PROVIDER = "auto"', entry_provider),
            ('API_MODEL = ""', entry_model),
            ('API_BASE_URL = ""', entry_base_url),
            ('VOICE_API_KEY = ""', entry_voice_key),
            ('SPEAK_TEXT_REPLIES = True', speak_text_replies),
        ]
        for needle, value in replacements:
            if value is not None:
                source = source.replace(needle, f"{needle.split(' = ', 1)[0]} = {value!r}", 1)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "main_under_test.py"
            path.write_text(source, encoding="utf-8")
            spec = importlib.util.spec_from_file_location(
                "sunfounder.sunfounder_llm._app_under_test", path
            )
            module = importlib.util.module_from_spec(spec)
            module.__package__ = "sunfounder.sunfounder_llm"
            spec.loader.exec_module(module)
        return module

    def test_anthropic_key_initialises_cloudllm_and_registers_handlers(self) -> None:
        self.load_main("sk-ant-api03-test")
        self.assertEqual(len(FakeCloudLLM.instances), 1)
        llm = FakeCloudLLM.instances[0]
        self.assertEqual(llm.model, FakeCloudModel.ANTHROPIC_CLAUDE)
        self.assertEqual(llm.api_key, "sk-ant-api03-test")
        self.assertTrue(llm.system_prompt)
        self.assertEqual(llm.memory_max, 10)

        ui = FakeWebUI.instances[-1]
        self.assertTrue(
            {
                "chat",
                "chat_clear",
                "get_chat_state",
                "voice_start",
                "voice_stop",
                "mic_test_start",
                "speak_test",
                "robot_stop",
                "get_voice_state",
                "get_mic_test_state",
            }.issubset(ui.handlers)
        )
        self.assertIn("qcar_telemetry", FakeBridge.provided)

    def test_key_prefix_selects_provider(self) -> None:
        expected = {
            "sk-ant-api03-test": FakeCloudModel.ANTHROPIC_CLAUDE,
            "sk-proj-test": "openai:gpt-4o-mini",
            "AIza-test": FakeCloudModel.GOOGLE_GEMINI,
        }
        for key, model in expected.items():
            with self.subTest(key=key):
                self.load_main(key)
                self.assertEqual(FakeCloudLLM.instances[0].model, model)

    def test_chat_reply_and_state(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        llm = FakeCloudLLM.instances[0]

        ui.handlers["chat"](None, {"rc": True, "seq": 7, "text": "  Hello  "})
        self.assertEqual(llm.calls, ["Hello"])
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_reply")
        self.assertEqual(payload["ok"], True)
        self.assertEqual(payload["seq"], 7)
        self.assertEqual(payload["text"], "Fake cloud reply: Hello")

        before = len(ui.sent)
        ui.handlers["chat"](None, {"seq": 8, "text": "no rc marker"})
        self.assertEqual(len(ui.sent), before)

        ui.handlers["chat"](None, {"rc": True, "seq": 9, "text": "   "})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_reply")
        self.assertFalse(payload["ok"])
        self.assertIn("type a message", payload["error"])
        self.assertEqual(llm.calls, ["Hello"])

        ui.handlers["get_chat_state"](None, {})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_state")
        self.assertTrue(payload["ready"])
        self.assertTrue(payload["configured"])
        self.assertEqual(payload["provider"], "openai")
        self.assertEqual(payload["max_chars"], 600)

    def test_clear_chat(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        llm = FakeCloudLLM.instances[0]
        llm.calls.append("hi")

        before = len(ui.sent)
        ui.handlers["chat_clear"](None, {"rc": True})
        self.assertEqual(llm.cleared, 1)
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_cleared")
        self.assertTrue(payload["ok"])
        self.assertEqual(len(ui.sent), before + 1)

    def test_without_key_the_app_still_reports_not_configured(self) -> None:
        self.load_main("")
        self.assertEqual(FakeCloudLLM.instances, [])
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_state")
        self.assertFalse(payload["ready"])
        self.assertFalse(payload["configured"])
        self.assertIn("API_KEY", payload["error"])

        ui.handlers["chat"](None, {"rc": True, "seq": 1, "text": "Hello"})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_reply")
        self.assertFalse(payload["ok"])
        self.assertIn("API_KEY", payload["error"])

    def test_api_key_at_program_entry_overrides_app_lab_env(self) -> None:
        self.load_main("sk-env-key", entry_key="sk-ant-entry-key")
        llm = FakeCloudLLM.instances[0]
        self.assertEqual(llm.api_key, "sk-ant-entry-key")
        self.assertEqual(llm.model, FakeCloudModel.ANTHROPIC_CLAUDE)
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_state")
        self.assertTrue(payload["ready"])
        self.assertEqual(payload["provider"], "anthropic")

    def test_explicit_provider_and_model_at_program_entry(self) -> None:
        self.load_main("sk-whatever", entry_provider="openai", entry_model="gpt-4o-mini")
        self.assertEqual(FakeCloudLLM.instances[0].model, "openai:gpt-4o-mini")

        self.load_main(
            "sk-whatever",
            entry_provider="anthropic",
            entry_model="claude-test",
        )
        self.assertEqual(FakeCloudLLM.instances[0].model, "anthropic:claude-test")

    def test_custom_openai_compatible_endpoint(self) -> None:
        self.load_main(
            "sk-custom",
            entry_provider="custom",
            entry_model="deepseek-chat",
            entry_base_url="https://api.example.test/v1",
        )
        llm = FakeCloudLLM.instances[0]
        self.assertEqual(llm.model, "deepseek-chat")
        self.assertEqual(llm.base_url, "https://api.example.test/v1")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertEqual(payload["provider"], "custom")
        self.assertTrue(payload["ready"])

    def test_custom_mode_requires_base_url_and_model(self) -> None:
        self.load_main("sk-custom", entry_provider="custom", entry_model="m")
        self.assertEqual(FakeCloudLLM.instances, [])
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertFalse(payload["ready"])
        self.assertIn("API_BASE_URL", payload["error"])

        self.load_main(
            "sk-custom",
            entry_provider="custom",
            entry_base_url="https://api.example.test/v1",
        )
        self.assertEqual(FakeCloudLLM.instances, [])
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertFalse(payload["ready"])
        self.assertIn("API_MODEL", payload["error"])

    def test_voice_ready_follows_openai_key_or_dedicated_voice_key(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertTrue(payload["voice_ready"])
        self.assertEqual(payload["voice_hint"], "")

        self.load_main("sk-ant-api03-test")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertFalse(payload["voice_ready"])
        self.assertIn("VOICE_API_KEY", payload["voice_hint"])

        module = self.load_main("sk-ant-api03-test", entry_voice_key="sk-voice-test")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_chat_state"](None, {})
        payload = ui.sent[-1][1]
        self.assertTrue(payload["voice_ready"])
        self.assertEqual(module.voice._api_key, "sk-voice-test")

    def test_voice_without_key_is_refused(self) -> None:
        self.load_main("")
        ui = FakeWebUI.instances[-1]
        ui.handlers["voice_start"](None, {"rc": True})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "voice_reply")
        self.assertFalse(payload["ok"])
        self.assertIn("OpenAI API key", payload["text"])

    def test_voice_state_snapshot(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_voice_state"](None, {})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "voice_state")
        self.assertFalse(payload["active"])
        self.assertEqual(payload["state"], "idle")
        self.assertTrue(payload["ready"])

    def test_mic_test_without_key_is_refused(self) -> None:
        self.load_main("")
        ui = FakeWebUI.instances[-1]
        ui.handlers["mic_test_start"](None, {"rc": True})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "mic_test_result")
        self.assertFalse(payload["ok"])
        self.assertIn("OpenAI API key", payload["error"])

    def test_mic_test_state_snapshot(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        ui.handlers["get_mic_test_state"](None, {})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "mic_test_state")
        self.assertFalse(payload["active"])
        self.assertTrue(payload["ready"])

    def test_text_chat_and_voice_start_are_blocked_during_mic_test(self) -> None:
        module = self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        llm = FakeCloudLLM.instances[0]
        with module.mic_test._lock:
            module.mic_test._active = True
        try:
            ui.handlers["chat"](None, {"rc": True, "seq": 1, "text": "Hello"})
            name, payload, _client = ui.sent[-1]
            self.assertEqual(name, "chat_reply")
            self.assertFalse(payload["ok"])
            self.assertIn("Microphone test", payload["error"])
            self.assertEqual(llm.calls, [])

            ui.handlers["voice_start"](None, {"rc": True})
            name, payload, _client = ui.sent[-1]
            self.assertEqual(name, "voice_reply")
            self.assertFalse(payload["ok"])
            self.assertIn("microphone test", payload["text"])
        finally:
            with module.mic_test._lock:
                module.mic_test._active = False

    def test_text_chat_is_blocked_while_voice_is_active(self) -> None:
        module = self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        llm = FakeCloudLLM.instances[0]
        with module.voice._lock:
            module.voice._active = True
        try:
            ui.handlers["chat"](None, {"rc": True, "seq": 1, "text": "Hello"})
            name, payload, _client = ui.sent[-1]
            self.assertEqual(name, "chat_reply")
            self.assertFalse(payload["ok"])
            self.assertIn("Voice mode is active", payload["error"])
            self.assertEqual(llm.calls, [])
        finally:
            with module.voice._lock:
                module.voice._active = False

    def test_robot_stop_when_idle_stops_motion_and_reports_idle(self) -> None:
        module = self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        before = len(ui.sent)
        ui.handlers["robot_stop"](None, {"rc": True})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "voice_state")
        self.assertFalse(payload["active"])
        self.assertEqual(payload["state"], "idle")
        self.assertEqual(len(ui.sent), before + 1)
        self.assertEqual(module.voice.snapshot()["ready"], True)

    def test_typed_chat_answer_is_spoken(self) -> None:
        module = self.load_main("sk-proj-test", speak_text_replies=True)
        ui = FakeWebUI.instances[-1]
        spoken = []
        done = threading.Event()

        def fake_speak(text):
            spoken.append(text)
            done.set()

        module.speak_text = fake_speak
        ui.handlers["chat"](None, {"rc": True, "seq": 4, "text": "Hello"})
        self.assertTrue(done.wait(2.0))
        self.assertEqual(spoken, ["Fake cloud reply: Hello"])

    def test_speaker_test_handler_speaks_fixed_sample(self) -> None:
        module = self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        spoken = []
        done = threading.Event()

        def fake_speak(text):
            spoken.append(text)
            done.set()

        module.speak_text = fake_speak
        ui.handlers["speak_test"](None, {"rc": True})
        self.assertTrue(done.wait(2.0))
        self.assertEqual(spoken, [module.TTS_TEST_TEXT])
        self.assertTrue(self._wait_for_event(ui, "speak_test_result", 2.0))

    @staticmethod
    def _wait_for_event(ui, name, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if any(item[0] == name for item in ui.sent):
                return True
            time.sleep(0.005)
        return any(item[0] == name for item in ui.sent)

    def test_provider_error_is_not_leaked_to_the_browser(self) -> None:
        self.load_main("sk-proj-test")
        ui = FakeWebUI.instances[-1]
        llm = FakeCloudLLM.instances[0]
        llm.error = RuntimeError("boom sk-secret-detail")

        ui.handlers["chat"](None, {"rc": True, "seq": 3, "text": "Hello"})
        name, payload, _client = ui.sent[-1]
        self.assertEqual(name, "chat_reply")
        self.assertFalse(payload["ok"])
        self.assertNotIn("sk-secret-detail", payload["error"])
        self.assertNotIn("boom", payload["error"])
        self.assertIn("request failed", payload["error"])
        self.assertEqual(payload["seq"], 3)


if __name__ == "__main__":
    unittest.main()
