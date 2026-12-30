"""Minimal host App for the sunfounder:sunfounder_llm Brick.

The Brick owns the frontend, WebUI, chat and robot runtime. This App only
starts it. The API key is provided by the arduino:cloud_llm Brick
configuration, and Qcar firmware is flashed separately.
"""

from sunfounder.sunfounder_llm.app import run

run()
