# Qcar LLM firmware

`sketch.ino` and `sketch.yaml` are the complete Qcar MCU firmware used by the
SunFounder LLM Brick. They are deliberately outside `examples/` and `src/`, so
they are not part of the Brick or its Registry release zip.

The Brick is Linux-side Python plus a container runtime; it cannot flash or
contain an MCU sketch. Flash this firmware separately before using Qcar motion
and telemetry. For example, copy these two files into the `sketch/` directory
of a temporary App Lab App and start that App once. After the firmware has been
flashed, the `examples/sunfounder_llm/` Python App can use the Brick.

The sketch talks to the Linux side through the Arduino App Lab `Bridge`. It
provides the motor, servo, LED, ultrasonic, grayscale and safety commands used
by `qcar_hardware`.
