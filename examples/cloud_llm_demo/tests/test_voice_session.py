"""Tests for voice command parsing and the voice conversation state machine."""

from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bricks"))

from llm_demo.voice_io import NoSpeech, VoiceCancelled  # noqa: E402
from llm_demo.voice_session import VoiceSession, parse_voice_command  # noqa: E402


class FakeBody:
    def __init__(self, turn_result: bool = True) -> None:
        self.states = []
        self.stops = 0
        self.turn_requests = []
        self.turn_result = turn_result
        self.turn_event = None
        self.last_refusal_reason = ""
        self.led_tests = 0
        self.cliff_enabled = True
        self.speed_percent = 50

    def set_state(self, state):
        self.states.append(state)

    def stop_motion(self):
        self.stops += 1
        if self.turn_event is not None:
            self.turn_event.set()

    def request_turn(self, direction, **_kwargs):
        self.turn_requests.append(direction)
        if not self.turn_result:
            self.last_refusal_reason = "cliff"
            return None
        self.last_refusal_reason = ""
        self.turn_event = threading.Event()
        self.turn_event.set()
        return self.turn_event

    def led_test(self):
        self.led_tests += 1
        return True

    def set_cliff_protection(self, enabled):
        self.cliff_enabled = bool(enabled)


class FakeChat:
    def __init__(self, ready: bool = True, busy: bool = False, answer: str = "hi there") -> None:
        self.ready = ready
        self.busy = busy
        self.answer = answer
        self.calls = []

    def ask(self, text):
        self.calls.append(text)
        return self.answer


class ParserTests(unittest.TestCase):
    def assertIntent(self, utterance, intent, **slots):
        parsed = parse_voice_command(utterance)
        self.assertIsNotNone(parsed, utterance)
        self.assertEqual(parsed["intent"], intent, utterance)
        for key, expected in slots.items():
            self.assertEqual(parsed["slots"].get(key), expected, (utterance, key))

    def test_turn_variants(self) -> None:
        cases = {
            "turn left": "motion.turn_left",
            "TURN LEFT.": "motion.turn_left",
            "left turn": "motion.turn_left",
            "turn to the left": "motion.turn_left",
            "please turn left": "motion.turn_left",
            "hey qcar, turn to the left now": "motion.turn_left",
            "can you turn left please": "motion.turn_left",
            "turn right": "motion.turn_right",
            "go right": "motion.turn_right",
            "spin right": "motion.turn_right",
            "turn to the right": "motion.turn_right",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertIntent(text, expected)
        self.assertIntent("turn right please", "motion.turn_right")

    def test_stop_and_end(self) -> None:
        self.assertIntent("stop", "motion.stop")
        self.assertIntent("stop the car", "motion.stop")
        self.assertIntent("halt", "motion.stop")
        self.assertIntent("goodbye", "voice.end")
        self.assertIntent("stop listening", "voice.end")
        self.assertIntent("bye qcar", "voice.end")

    def test_motion_slots(self) -> None:
        self.assertIntent("go forward", "motion.forward")
        self.assertIntent("go forward for 1 second", "motion.forward", duration_s=1.0)
        self.assertIntent("forward half a metre", "motion.forward", distance_cm=50.0)
        self.assertIntent("back up 50 cm", "motion.backward", distance_cm=50.0)
        self.assertIntent("turn left 90 degrees", "motion.turn_left", angle_deg=90.0)
        self.assertIntent(
            "turn left 90 degrees at 30 percent",
            "motion.turn_left",
            angle_deg=90.0,
            power=30.0,
        )
        self.assertIntent("curve left for 2 seconds", "motion.arc_left", duration_s=2.0)
        self.assertIntent("faster", "motion.set_speed", delta=10)
        self.assertIntent("slower", "motion.set_speed", delta=-10)
        self.assertIntent("speed 30%", "motion.set_speed", power=30.0)
        self.assertIntent("full speed", "motion.set_speed", power=100)

    def test_led_intents(self) -> None:
        self.assertIntent("test the led", "led.test")
        self.assertIntent("test the leds", "led.test")
        self.assertIntent("LED self test", "led.test")
        self.assertIntent("lights on", "led.on")
        self.assertIntent("turn the lights off", "led.off")
        self.assertIntent("red light", "led.color", color="red")
        self.assertIntent("make the LEDs green", "led.color", color="green")
        self.assertIntent("blink red", "led.blink", color="red")
        self.assertIntent("fast blink", "led.blink", period_ms=250)
        self.assertIntent("slow blink", "led.blink", period_ms=1000)
        self.assertIntent("brighter", "led.brightness", delta=10)
        self.assertIntent("dimmer", "led.brightness", delta=-10)
        self.assertIntent("brightness 50%", "led.brightness", brightness=50.0)
        self.assertIntent("brightness down", "led.brightness", delta=-10)

    def test_gimbal_intents(self) -> None:
        self.assertIntent("pan left", "gimbal.pan_left")
        self.assertIntent("pan right 30 degrees", "gimbal.pan_right", delta_deg=30.0)
        self.assertIntent("tilt up 10 degrees", "gimbal.tilt_up", delta_deg=10.0)
        self.assertIntent("look down", "gimbal.tilt_down")
        self.assertIntent("center camera", "gimbal.center")
        self.assertIntent("look straight ahead", "gimbal.center")
        self.assertIntent("pan 30 degrees tilt 10 degrees", "gimbal.set_pose", pan=30.0, tilt=10.0)
        self.assertIntent("gimbal left 30 degrees up 10 degrees", "gimbal.set_pose", pan=30.0, tilt=10.0)
        self.assertIntent("look around", "gimbal.scan")

    def test_sensor_and_system_intents(self) -> None:
        self.assertIntent("emergency stop", "motion.estop")
        self.assertIntent("clear e-stop", "motion.clear_estop")
        self.assertIntent("stop all actions", "system.stop_all")
        self.assertIntent("enable front guard", "motion.front_guard", enabled=True)
        self.assertIntent("disable front guard", "motion.front_guard", enabled=False)
        self.assertIntent("front guard 20 cm", "motion.front_guard", distance_cm=20.0)
        self.assertIntent("alarm distance 30 cm", "sonar.alarm_set", distance_cm=30.0)
        self.assertIntent("cliff protection on", "cliff.toggle", enabled=True)
        self.assertIntent("cliff threshold 5", "cliff.threshold", threshold=5.0)
        self.assertIntent("how far ahead", "sonar.read")
        self.assertIntent("read the grayscale", "gray.read")
        self.assertIntent("what is your status", "system.status")
        self.assertIntent("battery level", "battery.report")
        self.assertIntent("help", "system.help")
        self.assertIntent("mute", "audio.mute")
        self.assertIntent("say hello", "audio.speak", text="hello")

    def test_unavailable_actions_are_recognised(self) -> None:
        cases = {
            "what's in front of you": "vision.report",
            "take a picture": "camera.snapshot",
            "start dancing": "mode.dance",
            "follow the line": "mode.line_follow",
            "follow my face": "mode.face_follow",
            "start patrol": "mode.guard_patrol",
            "draw a circle": "mode.artbot",
            "keep 40 cm": "sonar.target_distance",
            "line threshold 8": "line.threshold",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertIntent(text, expected)

    def test_non_commands_go_to_chat(self) -> None:
        for text in ("hello", "turn around", "what is the capital of France?", "", None):
            with self.subTest(text=text):
                self.assertIsNone(parse_voice_command(text))


class VoiceSessionTests(unittest.TestCase):
    def make_session(
        self,
        *,
        audio_queue=None,
        transcript: str = "turn left",
        silent_turns: int = 2,
        key: str = "sk-voice-test",
        chat: FakeChat | None = None,
        body: FakeBody | None = None,
        blocking_capture=None,
    ):
        self.body = body or FakeBody()
        self.chat = chat or FakeChat()
        self.transcripts = []
        self.replies = []
        self.spoken = []
        self.states = []
        self.transcribe_keys = []
        self.audio_queue = list(audio_queue or [])
        self.capture_started = threading.Event()

        def capture(stop_event):
            if blocking_capture is not None:
                return blocking_capture(stop_event)
            if not self.audio_queue:
                raise NoSpeech("test queue empty")
            item = self.audio_queue.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item

        def transcribe(audio, voice_key):
            self.transcribe_keys.append(voice_key)
            return transcript

        def speak(text):
            self.spoken.append(text)

        self.session = VoiceSession(
            body=self.body,
            chat=self.chat,
            capture=capture,
            transcribe=transcribe,
            speak=speak,
            send_state=self.states.append,
            send_transcript=self.transcripts.append,
            send_reply=lambda ok, text: self.replies.append((ok, text)),
            api_key=key,
            silent_turns=silent_turns,
            log=lambda _message: None,
        )
        return self.session

    def test_turn_left_flow(self) -> None:
        session = self.make_session(audio_queue=[b"audio", NoSpeech("1"), NoSpeech("2")])
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertEqual(self.transcribe_keys, ["sk-voice-test"])
        self.assertEqual(self.body.turn_requests, ["left"])
        self.assertEqual(self.body.states, ["listening", "thinking", "speaking", "listening", "idle"])
        self.assertEqual(self.replies, [(True, "Turning left.")])
        self.assertEqual(self.spoken, ["Turning left."])
        self.assertEqual([item["state"] for item in self.states],
                         ["listening", "thinking", "speaking", "listening", "listening", "idle"])
        self.assertEqual(self.states[-2]["message"], "No speech heard — move closer and try again.")
        self.assertTrue(self.states[-2]["active"])
        self.assertFalse(self.states[-1]["active"])
        self.assertFalse(session.active)

    def test_normal_chat_flow(self) -> None:
        chat = FakeChat(answer="The capital of France is Paris.")
        session = self.make_session(
            audio_queue=[b"audio", NoSpeech("1"), NoSpeech("2")],
            transcript="what is the capital of France?",
            chat=chat,
        )
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertEqual(chat.calls, ["what is the capital of France?"])
        self.assertEqual(self.replies, [(True, "The capital of France is Paris.")])
        self.assertEqual(self.spoken, ["The capital of France is Paris."])
        self.assertEqual(self.body.turn_requests, [])
        self.assertEqual(self.body.states, ["listening", "thinking", "speaking", "listening", "idle"])

    def test_goodbye_ends_immediately(self) -> None:
        session = self.make_session(audio_queue=[b"audio"], transcript="goodbye")
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertEqual(self.body.states, ["listening", "thinking", "speaking", "idle"])
        self.assertEqual(self.spoken, ["Goodbye."])
        self.assertEqual(self.states[-1]["state"], "idle")
        self.assertFalse(self.states[-1]["active"])

    def test_stop_command_stops_and_ends_voice_mode(self) -> None:
        session = self.make_session(audio_queue=[b"audio"], transcript="stop")
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertGreaterEqual(self.body.stops, 1)
        self.assertEqual(self.body.states, ["listening", "thinking", "speaking", "idle"])
        self.assertEqual(self.spoken, ["Stopped."])
        self.assertFalse(self.states[-1]["active"])
        self.assertEqual(self.states[-1]["state"], "idle")

    def test_silence_ends_the_session(self) -> None:
        session = self.make_session(audio_queue=[NoSpeech("1")], silent_turns=1)
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertEqual(self.body.states, ["listening", "idle"])
        self.assertEqual(self.states[-1]["message"], "Voice mode ended after silence.")
        self.assertFalse(self.states[-1]["active"])

    def test_turn_refusal_is_spoken(self) -> None:
        body = FakeBody(turn_result=False)
        session = self.make_session(
            audio_queue=[b"audio", NoSpeech("1")],
            silent_turns=1,
            body=body,
        )
        session.start()
        self.assertTrue(session.wait(2.0))
        self.assertEqual(self.body.turn_requests, ["left"])
        self.assertTrue(self.replies[0][0])
        self.assertIn("too close to an edge", self.replies[0][1])
        self.assertEqual(self.spoken, [self.replies[0][1]])

    def test_led_test_command_runs_led_test_without_llm(self) -> None:
        session = self.make_session(
            audio_queue=[b"audio", NoSpeech("1")],
            transcript="test the led",
            silent_turns=1,
        )
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(session.wait(2.0))
        self.assertEqual(self.body.led_tests, 1)
        self.assertIn((True, "LED self-test complete."), self.replies)
        self.assertEqual(self.spoken, ["LED self-test complete."])
        self.assertFalse(self.body.turn_requests)

    def test_safety_action_requires_confirmation(self) -> None:
        session = self.make_session(audio_queue=[])
        session._handle_text("disable cliff protection")
        self.assertTrue(self.body.cliff_enabled)
        self.assertIn("safety-critical", self.spoken[0])
        self.assertEqual(session.snapshot()["active"], False)
        session._handle_text("confirm")
        self.assertFalse(self.body.cliff_enabled)
        self.assertEqual(self.replies[-1], (True, "Cliff protection off."))
        self.assertEqual(self.spoken[-1], "Cliff protection off.")

    def test_continuous_forward_asks_confirmation(self) -> None:
        session = self.make_session(audio_queue=[])
        session._handle_text("go forward")
        self.assertEqual(session._pending_confirm["intent"], "motion.forward")
        self.assertTrue(any("continuous move" in text for text in self.spoken))
        session._handle_text("cancel")
        self.assertIsNone(session._pending_confirm)
        self.assertEqual(self.spoken[-1], "Cancelled.")

    def test_start_needs_a_speech_key(self) -> None:
        session = self.make_session(audio_queue=[], key="")
        ok, message = session.start()
        self.assertFalse(ok)
        self.assertIn("OpenAI API key", message)
        self.assertEqual(self.body.states, [])
        self.assertFalse(session.active)

    def test_start_refused_while_chat_is_busy(self) -> None:
        session = self.make_session(audio_queue=[], chat=FakeChat(busy=True))
        ok, message = session.start()
        self.assertFalse(ok)
        self.assertIn("still being generated", message)
        self.assertFalse(session.active)

    def test_stop_interrupts_capture_and_returns_to_idle(self) -> None:
        def blocking_capture(stop_event):
            self.capture_started.set()
            while not stop_event.is_set():
                time.sleep(0.002)
            raise VoiceCancelled("stopped")

        session = self.make_session(audio_queue=[], blocking_capture=blocking_capture)
        ok, _message = session.start()
        self.assertTrue(ok)
        self.assertTrue(self.capture_started.wait(2.0))
        self.assertTrue(session.stop())
        self.assertTrue(session.wait(2.0))
        self.assertFalse(session.active)
        self.assertEqual(self.body.states[-1], "idle")
        self.assertEqual(self.states[-1]["active"], False)
        self.assertEqual(self.states[-1]["state"], "idle")
        self.assertEqual(self.replies, [])


if __name__ == "__main__":
    unittest.main()
