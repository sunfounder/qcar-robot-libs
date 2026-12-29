# Examples

- The complete LLM application now lives at
  [`../libs/cloud_llm_demo/`](../libs/cloud_llm_demo/README.md), alongside the libraries.
  It is a separate App Lab project, not a pip package.
- **`robot_hat_heartbeat.py`** — low-level Qcar movement with explicit `update()` calls.
- **`unoq_car_move.py`** — high-level `UnoQCar` timed move and turn.
- **`camera_snapshot.py`** — capture a JPEG with `vilib.Vision`.

The small scripts require the Arduino App Lab Python environment and the appropriate
hardware. They do not run on a normal desktop Python installation. The cloud LLM demo
also needs CloudLLM/OpenAI/Edge-TTS network access and a board microphone/speaker.
