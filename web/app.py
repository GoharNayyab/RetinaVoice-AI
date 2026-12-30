"""Streamlit Community Cloud entrypoint; local dashboard remains at project root."""
import os
import runpy
from pathlib import Path

os.environ["RETINAVOICE_REQUIRE_CLOUD"] = "1"
runpy.run_path(str(Path(__file__).resolve().parent.parent / "dashboard_studio.py"), run_name="__main__")
