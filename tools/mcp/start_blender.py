"""Load the project-local Blender MCP addon without changing global preferences."""
import importlib.util
import sys
import os
from pathlib import Path

os.environ["BLENDERMCP_NO_UPDATE_CHECK"] = "1"
addon_path = Path(__file__).with_name("blender_mcp_addon.py")
spec = importlib.util.spec_from_file_location("blender_mcp_addon", addon_path)
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
addon.register()
