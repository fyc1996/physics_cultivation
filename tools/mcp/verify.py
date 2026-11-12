"""Read-only MCP handshake and editor connectivity check."""
import asyncio
import json
import os
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[2]

async def check():
    async with streamable_http_client("http://127.0.0.1:8000/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            info = await session.initialize()
            toolsets = await session.call_tool("list_toolsets", {})
            assert not toolsets.isError, toolsets
            print("UE5:", info.serverInfo.model_dump_json())
            print("UE5 toolsets:", str(toolsets)[:1800])
    env = dict(os.environ, BLENDER_HOST="127.0.0.1", BLENDER_PORT="9876", DISABLE_TELEMETRY="true")
    params = StdioServerParameters(command=str(ROOT / ".venv-mcp/Scripts/mcp-for-blender.exe"), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            info = await session.initialize()
            tools = await session.list_tools()
            scene = await session.call_tool("get_scene_info", {})
            assert not scene.isError, scene
            print("Blender:", info.serverInfo.model_dump_json())
            print("Blender tools:", len(tools.tools))
            print("Blender scene:", str(scene)[:1200])

asyncio.run(check())
