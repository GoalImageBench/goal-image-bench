"""CLI selection and native session construction. No task or admission policy here."""

from dataclasses import dataclass

ASTRA = "gpt-6.3-astra"
OPUS = "claude-opus-5-6"
PROFILES = {
    "astra-high": ("codex", ASTRA, "high"),
    "opus-high": ("claude", OPUS, "high"),
}


@dataclass(frozen=True)
class Session:
    agent: str
    model: str
    effort: str | None
    fast: bool

    def start(self, run, stack):
        from simple_rua.agents import HARNESSES
        from simple_rua.agents.evaluation import Evaluation

        harness = HARNESSES[self.agent](run, self.model, self.effort, stack=stack)
        return Evaluation(harness, fast=self.fast)

    def flags(self):
        args = ["--agent", self.agent, "--model", self.model]
        if self.effort:
            args += ["--effort", self.effort]
        if self.fast:
            args.append("--fast")
        return args


def check_invocation(meta, launch, permission):
    """Validate session evidence independently of the submission shortlist."""
    from simple_rua.agents import HARNESSES

    agent, model, effort = (meta[k] for k in ("agent", "model", "effort"))
    harness = HARNESSES[agent]
    if not harness.audited or permission["harness"] != agent:
        raise ValueError("Inconsistent agent telemetry")
    if any(launch[key] != meta[key] for key in ("agent", "model", "effort")):
        raise ValueError("Inconsistent invocation")
    argv = launch["argv"]
    harness.check_launch(argv, model, effort)
    receipts = permission["receipts"]
    if permission["violations"] or permission["failures"] or not receipts:
        raise ValueError("Incomplete or invalid model telemetry")
    if any(r["effort"] != effort or r["model"] != model for r in receipts):
        raise ValueError("Model or effort does not match the actual request")
    if meta["fast"] and (
        not harness.fast_tier or any(r["tier"] not in ("fast", "priority") for r in receipts)
    ):
        raise ValueError("Missing Fast receipt")
    return any(arg.startswith("model_provider") for arg in argv) or bool(launch.get("fixture"))


def options(parser):
    from simple_rua.agents import HARNESSES

    available = tuple(name for name, cls in HARNESSES.items() if cls.audited)
    parser.add_argument(
        "--profile", choices=PROFILES, help="Astra-6.3 High x Codex (default) or Opus-5.6 High x Claude Code"
    )
    parser.add_argument("--agent", choices=available, help="Native CLI (default Codex)")
    parser.add_argument("--model", help="Model identifier accepted by the selected CLI")
    parser.add_argument("--effort", help="Reasoning effort on CLIs with an effort flag")
    parser.add_argument("--fast", action="store_true", help="Request Codex Fast service")


def resolve(args):
    from simple_rua.agents import HARNESSES

    agent, model, effort = args.agent, args.model, args.effort
    if args.profile:
        defaults = PROFILES[args.profile]
        if any(v is not None and v != d for v, d in zip((agent, model, effort), defaults)):
            raise ValueError("Explicit settings conflict with --profile")
        agent, model, effort = defaults
    if agent is None:
        agent = next((a for a, m, _ in PROFILES.values() if m == model), "codex")
    if args.fast and not HARNESSES[agent].fast_tier:
        raise ValueError("--fast requires Codex")
    for default, slug, level in PROFILES.values():
        if agent == default:
            if model is None:
                model = slug
            if effort is None:
                effort = level
    model, effort = HARNESSES[agent].options(model, effort)
    return Session(agent, model, effort, args.fast)
