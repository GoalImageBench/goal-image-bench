"""Content identities and submission checks, independent of the simulator."""

import json
from hashlib import file_digest, sha256
from importlib.metadata import version
from pathlib import Path

from gib.agents import PROFILES, check_invocation
from gib.protocol import DEPLOYMENT as PROTOCOL
from gib.protocol import EVALUATION, EVIDENCE, POLICY, SUBMISSION
from gib.validation.scoring import check_reference, difficulty, value

ADMISSION = {
    PROFILES["astra-high"]: "Astra-6.3 High x Codex",
    PROFILES["opus-high"]: "Opus-5.6 High x Claude Code",
}
RENDERER = "IsaacSimRTX"
ISAAC = {"isaacsim": "5.0.0.0", "warp-lang": "1.8.1"}


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def platform_id():
    import simple_rua
    import simple_rua_envs
    import yam_arena

    h = sha256()
    for package in (
        Path(__file__).resolve().parents[1],
        *(Path(m.__file__).parent for m in (simple_rua, simple_rua_envs, yam_arena)),
    ):
        for f in sorted(package.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and "licenses" not in f.parts:
                h.update(f.relative_to(package.parent).as_posix().encode() + b"\0" + bytes.fromhex(digest(f)))
    return h.hexdigest()


def identity(task, sim_id):
    return dict(
        task=task.id,
        version=task.version,
        station=task.station,
        goals=list(task.goals),
        wrist_protection=POLICY,
        task_sha256=task.check(),
        simulator_sha256=sim_id,
        platform_sha256=platform_id(),
        protocol=PROTOCOL,
        simulator="newton",
        renderer=RENDERER,
        engines={k: version(k) for k in ("newton", "usd-core", "mujoco-core", "warp-lang")}
        | {"renderer": ISAAC},
        time_limit_s=task.time_limit_s,
    )


def require_match(row, entry):
    if bad := [k for k, v in entry.items() if k not in row or type(row[k]) is not type(v) or row[k] != v]:
        raise ValueError(f"Incompatible evidence: {bad}")


def inputs(entry):
    """The folder recorded for a run locates it in Git. Renaming it changes no input."""
    return {k: v for k, v in entry.items() if k != "task"}


def check_verify(report, entry):
    require_match(report, inputs(entry))
    scores = report["scores"]
    partial = report["partial"]
    if len(scores) != 2 or not 0 <= partial["initial"] < value(partial) < 1:
        raise ValueError("Expected two full reference runs and a real partial score")
    check_reference(scores)


def validate_live(run, entry):
    from gib.evaluator.audit import reconstruct

    meta = read(run / "entry.json")
    require_match(meta, dict(entry, role="live"))
    permission = read(run / "trace/permissions.json")
    launch = read(run / "trace/invocation.json")
    custom_provider = check_invocation(meta, launch, permission)
    audit = read(run / "script_audit.json")
    budget = entry["time_limit_s"] * 20_000_000
    if (
        audit["budget_ns"] != budget
        or len(audit["totals_ns"]) != 3
        or audit["total_ns"] != sorted(audit["totals_ns"])[1]
    ):
        raise ValueError("Missing or inconsistent script audit")
    program = read(run / "trace/decisions.json")
    recorded = [r["request"] for r in permission["receipts"] if "request" in r]
    if recorded and recorded[: len(program["requests"])] != [g["request"] for g in program["requests"]]:
        raise ValueError("Model receipts disagree with the decision trace")
    timing = reconstruct(
        program,
        read(run / "trace/target_costs.json"),
        audit,
        entry["time_limit_s"] * 10**9,
    )
    if timing != read(run / "timing.json"):
        raise ValueError("Episode timing mismatch")
    score = read(run / "score.json")
    label = ADMISSION.get((meta["agent"], meta["model"], meta["effort"]))
    valid = not custom_provider and 0 <= audit["total_ns"] <= budget
    return dict(
        valid=valid,
        custom_provider=custom_provider,
        model=meta["model"],
        agent=meta["agent"],
        effort=meta["effort"],
        label=label,
        fast=meta["fast"],
        service_tier=permission["service_tier"],
        timing=timing,
        script_budget_ns=budget,
        progress=value(score),
        eligible=valid and label is not None and difficulty(score),
    )


def run_key(receipt):
    payload = {k: v for k, v in receipt.items() if k != "run_key"}
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def evaluation(run, entry):
    from gib.registry import run_id

    meta = read(run / "entry.json")
    check_verify(read(run / "verification.json"), entry)
    result = validate_live(run, entry)
    receipt = dict(
        entry,
        **result,
        schema=EVALUATION,
        id=run_id(run.name),
        git_commit=meta["git_commit"],
        version_cli=meta["version_cli"],
        sha256={f: digest(run / f) for f in EVIDENCE},
    )
    receipt["run_key"] = run_key(receipt)
    return receipt


def submission(receipt, verification, entry):
    check_verify(verification, entry)
    return dict(
        entry,
        schema=SUBMISSION,
        reference=[value(x) for x in verification["scores"]],
        partial=verification["partial"],
        evaluation=receipt,
    )
