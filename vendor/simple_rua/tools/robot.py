"""Thin MCP stdio adapter for a running environment."""

import asyncio
import json
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, Tool
from pydantic import ValidationError

from simple_rua.system import host
from .bridge import stream_request


def create_server(root, tools):
    # Only JSON schemas cross into this process. The trusted bridge validates
    # against their actual argument models before dispatch, including replay.
    streaming = (root / "trace/adapter.json").is_file()
    path = root / "trace/robot_tools.json"
    catalog = (
        {entry["name"]: Tool(**entry) for entry in json.loads(path.read_text())} if path.exists() else {}
    )

    class RobotServer(FastMCP):
        async def list_tools(self):
            return [*await super().list_tools(), *(catalog[k] for k in tools if k in catalog)]

        async def call_tool(self, name, arguments):
            if name not in catalog or name not in tools:
                try:
                    return await super().call_tool(name, arguments)
                except ToolError as exc:
                    # FastMCP validates built-ins before entering their handlers.
                    # Synchronize that rejection, then preserve its native reply.
                    error = exc.__cause__
                    if streaming and name in tools and isinstance(error, ValidationError):
                        model = self._tool_manager.get_tool(name).fn_metadata.arg_model
                        if error.title == model.__name__:
                            await relay(name, arguments, invalid_arguments=True)
                    raise
            reply = await request(name, **arguments)
            return as_observation(reply) if "image" in reply else reply["data"]

    server = RobotServer("robot", log_level="WARNING")
    send_lock = asyncio.Lock()

    async def relay(tool, args, *, invalid_arguments=False):
        context = server.get_context().request_context
        rpc = context.request_id if streaming else str(context.request_id)
        meta = context.meta.model_dump(by_alias=True, exclude_none=True) if streaming and context.meta else None
        return await stream_request(root, tool, args, rpc, meta, send_lock, invalid_arguments=invalid_arguments)

    async def request(tool, /, **args):
        return await relay(tool, args)

    def image(reply):
        return Image(path=root / reply["image"])

    def as_observation(reply):
        text = json.dumps(reply["data"], separators=(",", ":"), allow_nan=False)
        return CallToolResult(content=[TextContent(type="text", text=text), image(reply).to_image_content()])

    async def run(cmd: str) -> dict:
        return (await request("run", cmd=cmd))["data"]

    run.__doc__ = host.SHELL_HELP

    async def view_image(path: str) -> Image:
        """Show a PNG relative to work, including an observation's ../obs/ image_path."""
        return image(await request("view_image", path=path))

    async def observe() -> CallToolResult:
        """Return an image, image_path and state. Open a separate wrist_image_path with view_image if present."""
        return as_observation(await request("observe"))

    async def observe_goal(index: int | None = None, label: str | None = None) -> CallToolResult:
        """Review one fixed goal with calibration by 1-based index (default 1) or unique label."""
        return as_observation(await request("observe_goal", index=index, label=label))

    async def get_robot_spec() -> dict:
        """Read fixed robot specifications, coordinate conventions and limits."""
        return (await request("get_robot_spec"))["data"]

    async def get_robot_state() -> dict:
        """Read current robot measurements without an image."""
        return (await request("get_robot_state"))["data"]

    async def clock() -> dict:
        """Read elapsed and remaining evaluation time in MM:SS.mmm and seconds. No motion or image."""
        return (await request("clock"))["data"]

    builtins = (run, view_image, observe, observe_goal, get_robot_spec, get_robot_state, clock)
    missing = set(tools) - catalog.keys() - {f.__name__ for f in builtins}
    if missing:
        raise ValueError(f"Missing MCP tool definitions: {sorted(missing)}")
    for func in builtins:
        if func.__name__ in tools:
            server.add_tool(func)
    return server


if __name__ == "__main__":
    create_server(Path(sys.argv[1]), sys.argv[2:]).run()
