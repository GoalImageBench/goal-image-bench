"""Configure a per-episode Codex CLI with only the selected robot tools."""
import json
import os
import subprocess
import sys
from dataclasses import replace

from simple_rua import PACKAGE
from simple_rua.system import host
from .base import Harness, Launch, Opening


def codex_command(out, spec, tools, initial, model=None, effort=None):
    opening = Opening(spec.instruction, spec.get_robot_spec(), tuple(sorted(tools)), initial,
                      spec.goal_list())
    return codex_argv(out, opening, model, effort)


def codex_argv(out, opening, model=None, effort=None):
    args = [*host.MCP_FLAGS, "-B", "-m", "simple_rua.tools.robot", str(out), *opening.tools]
    env = dict(PYTHONPATH=str(PACKAGE.parent), **host.MCP_ENV)
    env_fields = ", ".join(f"{key}={json.dumps(value)}" for key, value in env.items())
    server = (
        f'mcp_servers.robot={{command={json.dumps(sys.executable)}, args={json.dumps(args)}, '
        f'cwd={json.dumps(str(out))}, env={{{env_fields}}}, '
        'required=true, startup_timeout_sec=90, tool_timeout_sec=90, default_tools_approval_mode="approve"}'
    )
    options = ["--model", model] if model else []
    if effort:
        options.extend(["-c", f"model_reasoning_effort={json.dumps(effort)}"])
    images = [arg for path in opening.images for arg in ("--image", path)]
    return [
        "codex", "exec", *options, "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
        "--cd", str(out / "work"), "--sandbox", "read-only", "--disable", "shell_tool",
        "--disable", "shell_snapshot", "--disable", "goals",
        "--disable", "view_image", "--disable", "apps", "--disable", "plugins",
        "--disable", "multi_agent", "--disable", "image_generation",
        "-c", 'web_search="disabled"', "-c", 'approval_policy="never"', "-c", server,
        *images, "--output-last-message", str(out / "trace/result.txt"), opening.prompt(attachments=True),
    ]


def events(event):
    item = event.get("item", {})
    if event["type"] == "message":
        yield dict(event="message", text=event["text"])
    elif event["type"] == "item.completed" and item.get("type") == "agent_message":
        yield dict(event="message", text=item["text"], phase=item.get("phase"))
    elif event["type"] in {"error", "turn.failed"}:
        yield dict(event="agent.error", info=event)


def _direct_mcp(launch, harness, fast):
    """The bundled Astra profile forces a JS executor even with code_mode disabled.

    Keep the selected model's settings and instructions. Only narrow the tool
    surface, in a session-local catalog. Never change the user's configuration.
    """
    raw = subprocess.check_output(["codex", "debug", "models", "--bundled"], env=launch.env,
                                  cwd=harness.out / "work", timeout=30)
    model, = (m for m in json.loads(raw)["models"] if m["slug"] == harness.model)
    for k in ("tool_mode", "multi_agent_version", "apply_patch_tool_type"):
        model.pop(k, None)
    model.update(experimental_supported_tools=[], supports_search_tool=False)
    catalog = harness.out / "trace/codex-tools.json"
    catalog.write_text(json.dumps(dict(models=[model])))
    args = ["-c", f"model_catalog_json={json.dumps(str(catalog))}"]
    for name in ("code_mode", "code_mode_only", "multi_agent_v2", "browser_use", "computer_use"):
        args.extend(["--disable", name])
    if fast:
        args.extend(["-c", 'service_tier="fast"'])
    return replace(launch, argv=[*launch.argv[:2], *args, *launch.argv[2:]])


class Codex(Harness):
    name = "codex"
    model_required = False
    efforts = ("low", "medium", "high", "xhigh")
    session_env = ("CODEX_HOME",)
    trace_name = "codex.jsonl"
    events = staticmethod(events)
    audited = True
    fast_tier = True

    def configure_evaluation(self, launch):
        self.evaluation.allowed = ("list_mcp_resources", "list_mcp_resource_templates")
        return _direct_mcp(launch, self, self.evaluation.fast)

    def observe_evaluation(self, event, stamp):
        ev = self.evaluation
        kind = event.get("type")
        if kind not in ("item.started", "item.completed"):
            return
        item = event["item"]
        typ, tool = item.get("type"), item.get("tool")
        # The CLI labels its own resource-list functions as MCP calls to
        # the "codex" server. These are timed local tools, not robot calls.
        if typ == "mcp_tool_call" and item.get("server") == "codex":
            ev.native(tool, item["id"], kind == "item.started", stamp)
        elif typ == "mcp_tool_call":
            if item.get("server") != "robot" or tool not in ev.tools:
                ev.violations.add(f"{item.get('server')}/{tool}")
        elif typ == "tool_call":
            ev.native(tool, item["id"], kind == "item.started", stamp)
        elif typ in ("command_execution", "file_change", "web_search", "collab_tool_call",
                     "image_generation") or tool:
            ev.violations.add(str(tool or typ))

    def live_requests(self):
        from .codex_timing import reconstruct
        return reconstruct(self.evaluation.batches, live=True)

    @staticmethod
    def ready(requests, through_ns, final):
        # A later sampling_end can rule out an earlier response. Do not wait
        # for the outer span, which may depend on the tool being scheduled.
        latest = requests[-1]
        return final or (latest.status == "completed" and latest.start_ns <= through_ns
                         and latest.points.get("sampling_end", through_ns) >= through_ns)

    def receipts(self, timed_out):
        ev = self.evaluation
        stamps = [r for batch in ev.batches for r in batch["records"] if "signal" in r]
        for r in stamps:
            if r["signal"] in ("failed", "incomplete", "http_error"):
                ev.failures.add(r["signal"])
        receipts = [r for r in stamps if r["signal"] == "completed" and "tier" in r]
        requests = ev.requests()
        if not requests or (not timed_out and any(r.end_ns is None for r in requests)):
            ev.failures.add("incomplete_telemetry")
        if len(receipts) != sum(r.status == "completed" for r in requests):
            ev.failures.add("missing_service_tier_receipt" if ev.fast else "missing_model_receipt")
        if ev.fast:
            for r in receipts:
                if r["tier"] not in ("priority", "fast"):
                    ev.failures.add("unexpected_service_tier")
                if r["effort"] != ev.harness.effort or r["model"] != ev.harness.model:
                    ev.failures.add("unexpected_model_or_effort")
        return receipts

    @staticmethod
    def submitted(event):
        item = event.get("item", {})
        return (event.get("type") == "item.completed" and item.get("type") == "agent_message"
                and item.get("phase") == "final_answer")

    def instrument(self, launch):
        from simple_rua.recording.otlp import collector
        from .codex_timing import select
        evidence = getattr(self, "evaluation", None)
        if evidence:
            # Export promptly even while an early tool is blocking the CLI.
            launch.env.update(OTEL_BSP_SCHEDULE_DELAY="5", OTEL_BLRP_SCHEDULE_DELAY="5")
        url = self.stack.enter_context(collector(self.out / "trace/codex-timing.jsonl", select,
                                                receive=evidence.receive if evidence else None))
        options = ["-c", "otel.log_user_prompt=false"]
        for option, path in (("exporter", "logs"), ("trace_exporter", "traces")):
            options.extend(["-c", f'otel.{option}={{otlp-http={{endpoint="{url}/{path}",protocol="json"}}}}'])
        return replace(launch, argv=[*launch.argv[:2], *options, *launch.argv[2:]])

    @classmethod
    def model_requests(cls, trace):
        from .codex_timing import requests
        return requests(trace)

    @classmethod
    def native_usage(cls, trace):
        from .codex_timing import COUNTS
        if (trace / cls.trace_name).exists():
            with (trace / cls.trace_name).open() as stream:
                for line in stream:
                    event = json.loads(line)["event"]
                    if event["type"] == "turn.completed" and event.get("usage"):
                        yield {k: event["usage"][k] for k in COUNTS.values() if k in event["usage"]}

    @classmethod
    def host_events(cls, trace):
        # Native item boundaries timestamped by the reader, not model inference spans.
        active = {}
        with (trace / cls.trace_name).open() as stream:
            for line in stream:
                row = json.loads(line)
                event, stamp = row["event"], row["mono_ns"]
                item = event.get("item", {})
                kind = {"tool_call": "cli.call", "mcp_tool_call": "cli.mcp"}.get(item.get("type"))
                if kind and event["type"] == "item.started":
                    active[item["id"]] = (kind, item["tool"], item["id"], stamp)
                elif kind and event["type"] == "item.completed":
                    start = active.pop(item["id"], None)
                    if start:
                        yield (*start, stamp)
        for start in active.values():
            yield (*start, None)

    def environment(self):
        pythonpath = os.pathsep.join(filter(None, [str(PACKAGE.parent), os.environ.get("PYTHONPATH")]))
        return dict(os.environ, PATH=self.cli_path, TMPDIR=str(self.out), PYTHONPATH=pythonpath)

    def prepare(self, opening: Opening) -> Launch:
        if self.test_url:
            raise ValueError("Codex does not use the local provider fixture")
        return Launch(codex_argv(self.out, opening, self.model, self.effort), self.environment(), "attachments")
