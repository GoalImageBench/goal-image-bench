"""OpenCode v2 private CLI sessions with only the episode's robot MCP tools."""
import json
import os

from .base import Harness, Launch, Opening


class OpenCode(Harness):
    name = "opencode"

    audited = True

    def observe_evaluation(self, event, stamp):
        part = event.get("part", {})
        if part.get("type") == "tool" or event.get("type") == "tool_use":
            self.evaluation.check_tool(part.get("tool"), "robot_")

    @classmethod
    def options(cls, model, effort):
        model, effort = super().options(model, effort)
        provider, _, slug = model.partition("/")
        if not provider or not slug:
            raise ValueError("OpenCode requires --model provider/model")
        return model, effort

    @staticmethod
    def evaluation_model(model):
        # Built-in provider names can override user settings and bypass the recorder.
        return "gib/" + model.split("/", 1)[1]

    @classmethod
    def model_requests(cls, trace):
        if (trace / "opencode-provider.jsonl").exists():
            from .transport import requests
            yield from requests(trace, cls.name)

    def provider(self):
        from .transport import relay
        provider, slug = self.model.split("/", 1)
        if self.test_url:
            if self.model != "fixture/vision":
                raise ValueError("OpenCode fixture requires --model fixture/vision")
            base, key = self.test_url + "/v1", "local-fixture"
        else:
            base = os.getenv("GIB_OPENCODE_BASE_URL")
            if not base:
                if provider != "opencode":
                    raise ValueError("Set GIB_OPENCODE_BASE_URL for this OpenCode provider")
                base = "https://opencode.ai/inference/openai/v1"
            key = os.getenv("OPENCODE_API_KEY")

        def configure(path, body):
            if path != "/chat/completions" or body["model"] != slug or not body["stream"]:
                raise ValueError("Expected streaming chat completions for the configured model")
            return {"Authorization": "Bearer " + key} if key else {}

        url, token = self.stack.enter_context(relay(self, base, configure, "Authorization"))
        model = dict(capabilities=dict(input=["text", "image"], output=["text"], tools=True))
        return {"gib": dict(package="@ai-sdk/openai-compatible",
                               settings=dict(baseURL=url, apiKey=token), models={slug: model})}

    def prepare(self, opening: Opening) -> Launch:
        env = self.environment()
        env.update(XDG_DATA_HOME=str(self.home / ".local/share"), XDG_STATE_HOME=str(self.home / ".local/state"),
                   OPENCODE_DISABLE_PROJECT_CONFIG="1", OPENCODE_DISABLE_AUTOUPDATE="1")
        robot = self.robot(opening)
        server = dict(type="local", command=[robot["command"], *robot["args"]], environment=robot["env"],
                      protocol="legacy", codemode=False)
        permissions = [dict(action="*", resource="*", effect="deny")]
        permissions.extend(dict(action=f"robot_{tool}", resource="*", effect="allow") for tool in opening.tools)
        config = dict(share="disabled", update="disable", snapshots=False, permissions=permissions,
                      media=dict(image=dict(auto_resize=False)),
                      agents=dict(robot=dict(mode="primary", description="Operate the robot")),
                      mcp=dict(servers=dict(robot=server)))
        model = self.model
        if self.test_url or getattr(self, "evaluation", None):
            model = self.evaluation_model(model)
            env.update(OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_FREE_MODELS="1")
            config["providers"] = self.provider()
        path = self.home / ".config/opencode/opencode.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config))
        argv = ["opencode", "--standalone", "run", "--model", model, "--agent", "robot",
                "--title", "SimpleRUA", "--format", "json"]
        for image in opening.images:
            argv.extend(["--file", image])
        return Launch([*argv, "--", opening.prompt(attachments=True)], env, "attachments")

    @staticmethod
    def events(event):
        if event["type"] == "error":
            yield dict(event="agent.error", info=event)
        elif event["type"] == "text":
            yield dict(event="message", text=event["part"]["text"])
