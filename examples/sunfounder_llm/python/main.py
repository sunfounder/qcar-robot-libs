"""Minimal host App for the sunfounder:sunfounder_llm Brick.

The Brick owns the frontend, WebUI, chat and robot runtime. This App only
starts it and supplies the Qcar sketch. The API key is provided by the
arduino:cloud_llm Brick configuration.
"""

from sunfounder.sunfounder_llm.app import run

run()
