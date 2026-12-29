# Examples

- **`cloud_llm_demo/`** — the complete App Lab LLM application. It includes its own
  `python/`, `assets/`, `sketch/` and tests, and is a separate project rather than a pip
  package. See [`cloud_llm_demo/README.md`](cloud_llm_demo/README.md).
- **`robot_hat_heartbeat.py`** — low-level Qcar movement with explicit `update()` calls.
- **`unoq_car_move.py`** — high-level `UnoQCar` timed move and turn.
- **`camera_snapshot.py`** — capture a JPEG with `vilib.Vision`.

The small scripts require the Arduino App Lab Python environment and the appropriate
hardware. They do not run on a normal desktop Python installation. The cloud LLM demo
also needs CloudLLM/OpenAI/Edge-TTS network access and a board microphone/speaker.
