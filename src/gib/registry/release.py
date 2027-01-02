"""Static checks used by PRs. Only the benchmark operator runs submitted Python."""

import re
from pathlib import Path

from gib.protocol import CONTRIBUTOR, EVALUATION, EVIDENCE, POLICY, RELEASE, REMOTE_EVALUATION, SUBMISSION
from gib.registry import REVIEW_FRAME, load, run_id, task_id, write_json
from gib.registry.branch import digest
from gib.registry.evidence import ADMISSION, PROTOCOL, RENDERER, read, require_match, run_key
from gib.registry.history import committed, evaluation_commit, verified_base
from gib.validation.scoring import value


def check_evaluation(task, result, *, head="HEAD"):
    run_id(result["id"])
    if result["run_key"] != run_key(result):
        raise ValueError("Evaluation key mismatch")
    sha = evaluation_commit(task.path, result["git_commit"])
    revision = committed(task, sha, head=head, folder=result["task"])
    patch = revision.pop("patch_sha256")
    if patch and result["simulator_sha256"] != patch:
        raise ValueError("Wrong historical simulation patch")
    limit = revision["time_limit_s"]
    if type(limit) is not int or limit <= 0:
        raise ValueError("Invalid historical time limit")
    budget = limit * 20_000_000
    label = ADMISSION.get((result["agent"], result["model"], result["effort"]))
    if not label:
        raise ValueError("Need Astra-6.3 High x Codex or Opus-5.6 High x Claude Code")
    remote = result["schema"] == REMOTE_EVALUATION
    if remote:
        require_match(result, CONTRIBUTOR)
    elif any(k in result for k in CONTRIBUTOR):
        raise ValueError("Contributor runs require a separate evaluation schema")
    value(result)
    # The receipt records eligibility at evaluation time. Apply today's requirements here.
    if type(result["eligible"]) is not bool:
        raise ValueError("Expected a boolean eligibility flag")
    require_match(
        result,
        dict(
            revision,
            schema=REMOTE_EVALUATION if remote else EVALUATION,
            protocol=PROTOCOL,
            simulator="newton",
            renderer=RENDERER,
            wrist_protection=POLICY,
            valid=True,
            custom_provider=False,
            label=label,
            script_budget_ns=budget,
        ),
    )
    timing = result["timing"]
    if (
        type(result["fast"]) is not bool
        or not 0 <= timing["script_ns"] <= budget
        or not 0 <= timing["online_ns"] <= limit * 10**9
        or not 0 <= timing["extra_ns"] <= timing["script_ns"]
        or timing["reference_ns"] != timing["online_ns"] + timing["extra_ns"]
    ):
        raise ValueError("Invalid clock or script budget")
    if result["fast"] and (result["agent"] != "codex" or result["service_tier"] not in ("fast", "priority")):
        raise ValueError("Missing Fast tier confirmation")
    if set(EVIDENCE) != result["sha256"].keys():
        raise ValueError("Incomplete evidence index")
    for h in [result["platform_sha256"], result["simulator_sha256"], *result["sha256"].values()]:
        if not re.fullmatch("[0-9a-f]{64}", h):
            raise ValueError("Invalid SHA-256")


def check_packet(task, *, head="HEAD", upstream=None):
    if not (task.path / REVIEW_FRAME).is_file():
        raise ValueError(f"Missing {REVIEW_FRAME}. Run gib submit and commit the generated frame.")
    task_hash = task.check()
    row = read(task.path / "submission.json")
    base = digest()
    if task.branch and task.branch["base_sha256"] != base:
        raise ValueError("Outdated Newton patch base")
    runtime = task.branch["patch_sha256"] if task.branch else base
    verified = runtime
    if not task.branch and row["simulator_sha256"] != runtime:
        verified, head = verified_base(task, head, upstream, task_hash)
    require_match(
        row,
        dict(
            schema=SUBMISSION,
            goals=list(task.goals),
            wrist_protection=POLICY,
            version=task.version,
            task_sha256=task_hash,
            station=task.station,
            protocol=PROTOCOL,
            simulator="newton",
            renderer=RENDERER,
            simulator_sha256=verified,
            time_limit_s=task.time_limit_s,
        ),
    )
    if (
        len(row["reference"]) != 2
        or any(value({"progress": x}) != 1 for x in row["reference"])
        or not 0 <= row["partial"]["initial"] < value(row["partial"]) < 1
    ):
        raise ValueError("Expected partial progress and two full references")
    if not re.fullmatch("[0-9a-f]{64}", row["platform_sha256"]):
        raise ValueError("Invalid SHA-256")
    result = row["evaluation"]
    if task.evaluation != result["id"]:
        raise ValueError("submission.evaluation does not select this run")
    check_evaluation(task, result, head=head)
    keys = ("version", "station", "time_limit_s", "task_sha256")
    release = dict(task=task.id, name=task.name, **{key: row[key] for key in keys}, simulator_sha256=runtime)
    if verified != runtime:
        release["verified_simulator_sha256"] = verified
    return release


def freeze(root):
    from gib.registry.evidence import platform_id

    tasks = [
        check_packet(load(p))
        for p in sorted(Path(root).iterdir())
        if p.is_dir() and not p.name.startswith(".")
    ]
    if not tasks:
        raise ValueError("No submitted tasks")
    return dict(schema=RELEASE, protocol=PROTOCOL, platform_sha256=platform_id(), tasks=tasks)


def run_suite(args, out):
    import subprocess
    import sys

    from gib.registry.evidence import platform_id

    frozen = read(args.release)
    require_match(frozen, dict(schema=RELEASE, protocol=PROTOCOL, platform_sha256=platform_id()))
    ids = [task_id(r["task"]) for r in frozen["tasks"]]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Need a non-empty release with unique task IDs")
    for row in frozen["tasks"]:
        if check_packet(load(args.root / row["task"])) != row:
            raise ValueError(f"Task revision changed: {row['task']}")
    results = []
    for row in frozen["tasks"]:
        slug = row["task"]
        cmd = [
            sys.executable,
            "-IB",
            "-m",
            "gib.cli",
            "eval",
            str(args.root / slug),
            *args.session.flags(),
        ]
        log = out / (slug + ".log")
        print(slug, row["name"], log, flush=True)
        with log.open("x") as stream:
            subprocess.run(cmd, stdout=stream, check=True)
        with log.open() as stream:
            folder = Path(stream.readline().strip())
        report = read(folder / "report.json")
        if any(k in report for k in CONTRIBUTOR):
            raise ValueError("Contributor runs cannot supply release scores")
        results.append(dict(task=slug, name=row["name"], run=str(folder), report=report))
        write_json(out / "results.json", results)
        if not report["valid"]:
            raise ValueError(f"Invalid episode for {slug}")
