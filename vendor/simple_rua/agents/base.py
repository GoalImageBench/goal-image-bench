"""One harness instance per episode. Only public observations enter prepare()."""
from abc import ABC, abstractmethod
from contextlib import ExitStack
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

from simple_rua import PACKAGE
from simple_rua.system import host


class ToolError(RuntimeError):
    """The registered MCP tool returned isError, with a working transport."""


@dataclass(frozen=True)
class Opening:
    instruction: str
    robot: dict
    tools: tuple[str, ...]
    initial: dict
    goals: tuple[dict, ...] = ()
    prefer_single: bool = True

    @property
    def images(self) -> tuple[str, ...]:
        """Paths relative to work, in presentation order."""
        return (*(g["image_path"] for g in self.goals), self.initial["image_path"])

    def prompt(self, *, attachments=False) -> str:
        preference = "Prefer one primitive at a time. " if self.prefer_single else ""
        rules = (
            "Control the robot with the provided tools. Physics continues while you think. "
            f"{preference}Each motion returns a camera image and its measured state. "
            "Inspect both before deciding what to do next. Use observe only when you need a fresh observation. "
            "Image paths are relative to your work directory. Use run for Python analysis and view_image "
            "to inspect PNGs. Files in ../obs are read-only. Verify the result and report in English."
        )
        if "clock" in self.tools:
            rules = ("The evaluation clock runs independently of real time. "
                     "Use clock() to check elapsed and remaining evaluation time. "
                     "System time and shell commands such as date cannot tell you the deadline.\n\n" + rules)
        if "execute" in self.tools:
            rules += (" Use execute only for actions you can decide together. They run in order and return "
                      "one observation at the end or on a stall.")
        task = ["## Task Specification"]
        if self.instruction:
            task.append(self.instruction)
        for goal in self.goals:
            task.append(f'Goal image {goal["index"]} ({goal["label"]}) at {goal["image_path"]}')
        current = "Current camera image (last attachment)" if attachments else "Current camera image"
        return "\n\n".join([
            rules, "\n".join(task),
            "## Robot Specification\n" + json.dumps(self.robot, ensure_ascii=False, allow_nan=False),
            f"## Initial Observation\n{current}\n" + json.dumps(self.initial, ensure_ascii=False, allow_nan=False),
        ])


@dataclass(frozen=True)
class Launch:
    argv: list[str]
    env: dict[str, str] = field(repr=False)
    image_delivery: str
    stdin: Path | None = None


@dataclass(frozen=True)
class ModelRequest:
    """One native request. All known timestamps use the host monotonic clock in ns."""
    id: str
    start_ns: int | None = None
    end_ns: int | None = None
    points: dict[str, int] = field(default_factory=dict)
    usage: dict[str, int] = field(default_factory=dict)
    model: str | None = None
    status: str = "partial"
    timing_source: str | None = None
    attempts: int | None = None
    ttft_ms: int | None = None

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in self.usage.values()):
            raise ValueError("Expected nonnegative integer token counts")
        if not self.id or (self.start_ns is None and not self.points):
            raise ValueError("Request needs an ID and timing evidence")
        if self.end_ns is not None and (self.start_ns is None or self.end_ns < self.start_ns):
            raise ValueError("Invalid request interval")


class Harness(ABC):
    name: str
    trace_name = "agent.jsonl"
    model_required = True
    session_env = ()
    efforts = ()
    audited = False
    fast_tier = False

    def __init__(self, out: Path, model: str | None, effort: str | None, *, stack: ExitStack, test_url=None, cli_path=None):
        if test_url is not None:
            url = urlsplit(test_url)
            if not url.port or test_url != f"http://127.0.0.1:{url.port}":
                raise ValueError("Fixture must be a loopback HTTP origin")
        self.model, self.effort = self.options(model, effort)
        self.out = out
        self.cli_path = cli_path or os.environ["PATH"]
        self.stack, self.test_url = stack, test_url
        self.home = out / "trace/home"

    @classmethod
    def options(cls, model, effort):
        if cls.model_required and not model:
            raise ValueError(f"Specify --model for {cls.name}")
        if cls.efforts and effort and effort not in cls.efforts:
            raise ValueError(f"Specify --effort for {cls.name} from {cls.efforts}")
        if not cls.efforts and effort:
            raise ValueError(f"{cls.name} uses its native default effort")
        return model, effort

    def environment(self):
        self.home.mkdir(exist_ok=True)
        return dict(**host.agent_environment(self.home, self.out), PATH=self.cli_path,
                    HOME=str(self.home), TMPDIR=str(self.out), LANG="C.UTF-8", CI="1",
                    XDG_CONFIG_HOME=str(self.home/".config"), XDG_CACHE_HOME=str(self.home/".cache"))

    def version(self):
        return subprocess.check_output([self.name, "--version"], cwd=self.out / "work",
                                       env=self.environment(), text=True).strip()

    def robot(self, opening: Opening):
        args = [*host.MCP_FLAGS, "-B", "-m", "simple_rua.tools.robot", str(self.out), *opening.tools]
        env = dict(TMPDIR=str(self.out), PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(PACKAGE.parent))
        env.update(host.MCP_ENV)
        return dict(command=sys.executable, args=args, env=env)

    def mcp_config(self, opening: Opening):
        return json.dumps({"mcpServers": {"robot": self.robot(opening)}})

    @abstractmethod
    def prepare(self, opening: Opening) -> Launch:
        """Configure the native session, without starting the process."""

    @staticmethod
    @abstractmethod
    def events(event):
        """Map a native JSONL record to zero or more timeline updates."""

    @staticmethod
    def submitted(event):
        """True only for an explicit final submission. Otherwise use successful process exit."""
        return False

    @staticmethod
    def evaluation_model(model):
        return model

    def configure_evaluation(self, launch):
        return launch

    def observe_evaluation(self, event, stamp):
        """Check native tool use and signal new evidence to the session."""
        raise NotImplementedError

    def live_requests(self):
        trace = self.evaluation.trace
        if (trace / self.trace_name).is_file():
            yield from self.model_requests(trace)

    @staticmethod
    def ready(requests, through_ns, final):
        from simple_rua.recording.decisions import MissingEvidence
        if all(r.status == "completed" for r in requests):
            return True
        if final or any(r.status in ("cancelled", "failed") for r in requests):
            raise MissingEvidence("Missing or failed provider request")
        return False

    def receipts(self, timed_out):
        ev = self.evaluation
        requests = ev.requests()
        if (not requests or ev.inflight or any(
                r.status != "completed" or r.start_ns is None or r.end_ns is None for r in requests)):
            ev.failures.add("incomplete_telemetry")
        return [dict(request=r.id, model=r.model, effort=self.effort, effort_source="invocation",
                     tier=None, timing_source=r.timing_source) for r in requests if r.status == "completed"]

    @classmethod
    def check_launch(cls, argv, model, effort):
        if argv[0] != cls.name or argv[argv.index("--model") + 1] != cls.evaluation_model(model):
            raise ValueError("Wrong CLI or model in invocation")

    def instrument(self, launch: Launch) -> Launch:
        """Optional per-session timing, independent of the benchmark."""
        return launch

    @classmethod
    def model_requests(cls, trace):
        """Yield ModelRequest records when the native CLI exposes them."""
        return ()

    @classmethod
    def native_usage(cls, trace):
        """Independent completed-turn counters, when the provider exposes them."""
        return ()

    @classmethod
    def host_events(cls, trace):
        """Optional CLI receipt intervals as (kind, name, id, start_ns, end_ns)."""
        return ()

    @staticmethod
    def shutdown_warning(first, info, code):
        return False


def stream_json_submitted(event):
    return event.get("type") == "result" and event.get("subtype") == "success" and not event.get("is_error")


def stream_json_events(event):
    """Claude Code and Qwen Code use the same assistant content blocks."""
    if event["type"] in ("error", "turn.failed") or event.get("is_error"):
        yield dict(event="agent.error", info=event)
    elif event["type"] == "assistant":
        for part in event["message"]["content"]:
            if part["type"] == "text":
                yield dict(event="message", text=part["text"])
