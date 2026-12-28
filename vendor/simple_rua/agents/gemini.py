"""Restore the PNGs that Antigravity CLI writes to its private media cache."""
import base64
import json
import os
from pathlib import Path
import re

from .transport import relay


def prepare(body, out, tools):
    allowed = {"mcp_robot_" + name for name in tools}
    declarations = [f for group in body["tools"] for f in group["functionDeclarations"]
                    if f["name"] in allowed]
    if {f["name"] for f in declarations} != allowed:
        raise ValueError("Incomplete robot tool inventory")
    body["tools"] = [{"functionDeclarations": declarations}]
    brain = out / "trace/home/.gemini/antigravity-cli/brain"
    for message in body["contents"]:
        for part in message["parts"]:
            result = part.get("functionResponse")
            if not result or result["name"] not in allowed:
                continue
            text = result["response"].get("output", "")
            match = re.search(r"\[Resource offloaded to file://([^\]]+)\]\s*$", text)
            if not match:
                continue
            path = Path(match[1]).resolve(strict=True)
            if not re.fullmatch(r"[a-f0-9-]+/\.system_generated/steps/\d+/media_\d+\.png",
                                str(path.relative_to(brain))):
                raise ValueError("Expected an image in this episode's CLI cache")
            image = path.read_bytes()
            if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid image returned by the CLI")
            result["response"]["output"] = text[:match.start()].strip() or "PNG attached"
            result["parts"] = [dict(inlineData=dict(mimeType="image/png",
                                      data=base64.b64encode(image).decode("ascii")))]


def provider(agent, opening):
    base = agent.test_url or "https://generativelanguage.googleapis.com"
    key = "local-fixture" if agent.test_url else os.environ["GEMINI_API_KEY"]

    def configure(path, body):
        if not re.fullmatch(r"/v1beta/models/[\w.-]+:streamGenerateContent\?alt=sse", path):
            raise ValueError("Unexpected Gemini endpoint")
        prepare(body, agent.out, opening.tools)
        first = next(m for m in body["contents"] if m["role"] == "user")
        for image in opening.images:
            data = (agent.out / "work" / image).read_bytes()
            first["parts"].append(dict(inlineData=dict(mimeType="image/png",
                                        data=base64.b64encode(data).decode("ascii"))))
        return {"x-goog-api-key": key}

    url, token = agent.stack.enter_context(relay(agent, base, configure, "x-goog-api-key"))
    return dict(GEMINI_API_KEY=token, GOOGLE_GEMINI_BASE_URL=url)
