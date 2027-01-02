"""One physics and clock path for references, live evaluations and replays."""

import math
import shutil
import sys
import time
from contextlib import ExitStack

from simple_rua.recording.causal import FORMAT as STREAM
from simple_rua.recording.decisions import FORMAT, Decisions
from simple_rua.recording.stream import StreamDecisions

from gib.registry import select, write_json
from gib.registry.author import invoke
from gib.registry.evidence import (
    check_verify,
    evaluation,
    identity,
    inputs,
    read,
    require_match,
    run_key,
    submission,
)
from gib.validation.scoring import check_reference
from gib.validation.views import prepare

NS = 10**9


def program(actions, station):
    from gib.embodiments import resolve

    if not actions:
        raise ValueError("Expected at least one reference action")
    allowed = {k: v for k, v in resolve(station).tools.items() if v.motion}
    groups = []
    for i, action in enumerate(actions, 1):
        args = dict(action)
        tool = args.pop("tool")
        delay = args.pop("delay_s", 0.0)
        if tool not in allowed or not math.isfinite(delay) or delay < 0:
            raise ValueError(f"Invalid reference action {i} for {station}")
        args = allowed[tool].validate(args)
        dt = round(delay * NS)
        call = dict(id=i, at_ns=dt, tool=tool, arguments=args)
        groups.append(dict(request=f"motion-{i}", duration_ns=dt, calls=[call]))
    groups.append(dict(request="settle", duration_ns=NS, calls=[]))
    return groups


def targets(p):
    from gib.evaluator.episode import table_poses

    return {label: table_poses(p.layouts[label]) for label in p.task.goals}


def run_episode(run, p, entry, *, requests=None, live=None, schema=FORMAT):
    from simple_rua.runner import save_images, supervise

    from gib.agents.sandbox import prepare_sandbox
    from gib.evaluator.audit import audit, reconstruct
    from gib.evaluator.episode import Driver, Episode
    from gib.evaluator.ledger import finalize

    t = p.task
    record_video = entry["role"] != "reference" or entry.get("reference_video", True)
    if t.digest() != p.digest:
        raise ValueError("Task changed after verification")
    run.mkdir(exist_ok=True)
    for name in ("obs", "work", "video", "trace"):
        (run / name).mkdir(mode=0o700)
    trace = run / "trace"
    write_json(run / "goals.json", targets(p))
    limit = t.time_limit_s * NS
    with ExitStack() as stack:
        env = Episode(p, stack.enter_context((run / "frames.jsonl").open("x")))

        save_images(env.spec, run / "obs", keys=("goal",))
        harness = evidence = model = effort = None
        remote = getattr(live, "ssh_worker", False)
        if live is not None:
            prepare_sandbox(run, env.spec.robot)
        if remote:
            from gib.evaluator.remote import Serial
            from gib.evaluator.remote import supervise as remote_supervise

            source = Serial(limit)
        elif live is not None:
            evidence = live.session.start(run, stack)
            harness = evidence.harness
            agent, policy, model, effort = harness.name, None, harness.model, harness.effort
            entry = dict(entry, version_cli=harness.version(), fast=evidence.fast)
            source = StreamDecisions(limit_ns=limit, evidence=evidence)
        else:
            agent, policy = "scripted", "gib.agents.replay:replay"
            if any(c.get("tool") == "run" for g in requests for c in g["calls"]):
                prepare_sandbox(run, env.spec.robot)
            write_json(trace / "input.json", dict(schema=schema, requests=requests))
            if schema == STREAM:
                write_json(trace / "adapter.json", dict(version=1, harness="replay"))
            clock = StreamDecisions if schema == STREAM else Decisions
            source = clock(limit_ns=limit, frozen=requests)
        driver = Driver(env, source, record_video=record_video)
        if not remote:
            write_json(run / "entry.json", dict(entry, agent=agent, model=model, effort=effort))
        started = time.monotonic_ns()
        try:
            if remote:
                result = remote_supervise(run, env, driver, stack, live, entry)
            else:
                result = supervise(
                    run, env, agent, policy, model, effort, stack, harness=harness, driver=driver
                )
        except Exception as exc:
            if evidence:
                try:
                    evidence.audit(timed_out=driver.timed_out)
                except Exception as audit_error:
                    exc.add_note(f"Secondary evidence audit failure: {audit_error}")
            raise
        if evidence:
            report = evidence.audit(timed_out=driver.timed_out)
            if report["violations"] or report["failures"] or not report["receipts"]:
                raise ValueError(f"Incomplete or invalid model telemetry. Inspect {trace}/permissions.json")
        if result["status"] not in ("finished", "environment_terminated"):
            raise RuntimeError(f"{result['status']}: inspect {trace}/stderr.log")
        source.save(trace, driver.now)
    finalize(run, time.monotonic_ns() - started, record_video=record_video)
    report = audit(run, t.budget_ns)
    costs = read(trace / "target_costs.json")
    timing = reconstruct(read(trace / "decisions.json"), costs, report, limit)
    write_json(run / "timing.json", timing)
    if entry["role"] == "reference":
        if driver.timed_out or len(costs["tools"]) != len(requests) - 1:
            raise ValueError("Reference must complete and settle inside the deadline")
    if entry.get("probe"):
        (run / "check_progress").write_text(entry["probe"])
    score = invoke(t, "score", run)
    if t.digest() != p.digest:
        raise ValueError("Task changed while executing the episode")
    print(run, score, flush=True)
    return score


def verify(out, p, entry, *, video=False):
    entry = dict(entry, reference_video=video)
    actions = invoke(p.task, "reference", out)
    scores = []
    probe = out / "reference-1"
    if actions["partial"] is not None:
        probe = out / "partial"
        run_episode(
            probe,
            p,
            dict(entry, role="reference", probe="partial"),
            requests=program(actions["partial"], p.task.station),
        )
    for i in (1, 2):
        run = out / f"reference-{i}"
        scores.append(
            run_episode(
                run,
                p,
                dict(entry, role="reference", probe="prefix" if probe == run else None),
                requests=program(actions["full"], p.task.station),
            )
        )
        check_reference(scores)
    report = dict(entry, scores=scores, partial=read(probe / "partial.json"))
    write_json(out / "verification.json", report)
    return report


def rescore(task, run, out):
    out.mkdir(exist_ok=True)
    for file in ("frames.jsonl", "events.jsonl", "goals.json"):
        shutil.copyfile(run / file, out / file)
    return invoke(task, "score", out)


def find_verification(out, entry, selected):
    """An explicit choice is binding. Otherwise use the newest valid local match."""
    if selected is not None:
        report = read(selected / "verification.json")
        check_verify(report, entry)
        return report

    paths = (path for path in out.parent.glob("*/verification.json") if path.parent != out)
    for path in sorted(paths, key=lambda p: p.stat().st_mtime_ns, reverse=True):
        try:
            report = read(path)
            check_verify(report, entry)
        except (KeyError, TypeError, ValueError):
            continue
        print(f"Reusing verification from {path.parent}", file=sys.stderr)
        return report
    return None


def submit(args, task, out, entry):
    from gib.evaluator.ledger import review_frame
    from gib.registry.release import check_evaluation

    if args.cmd == "pack":
        run = args.run.resolve(strict=True)
    else:
        selected = args.evaluation or task.evaluation
        if not selected:
            raise ValueError("Select a run with --eval ID or [submission] evaluation in task.toml")
        run = out.parent / selected
    receipt = read(run / "evaluation.json")
    check_evaluation(task, receipt)
    historical = {k: receipt[k] for k in entry}
    verified = evaluation(run, historical)
    # Older receipts can predate the current admission policy. Preserve their original key.
    if verified["eligible"] and not receipt["eligible"]:
        verified["eligible"] = False
        verified["run_key"] = run_key(verified)
    if receipt != verified:
        raise ValueError("Local evidence differs from the selected evaluation")
    same_inputs = inputs(historical) == inputs(entry)
    if same_inputs and rescore(task, run, out) != read(run / "score.json"):
        raise ValueError("Score changed on identical input")
    report = find_verification(out, entry, args.verification or (run if same_inputs else None))
    if report is None:
        with prepare(task, out, verify=True) as p:
            if entry["task_sha256"] != p.digest:
                raise ValueError("Task changed before verification")
            report = verify(out, p, entry)
    packet = submission(receipt, report, entry)
    if task.digest() != entry["task_sha256"]:
        raise ValueError("Task changed before submission")
    select(task, receipt["id"], packet=packet, frame=review_frame(run, task))
    print(task.path / "submission.json")


def dispatch(args, task, out, sim_id):
    entry = identity(task, sim_id)
    if args.cmd in ("submit", "pack"):
        submit(args, task, out, entry)
        return
    if args.cmd in ("verify", "eval"):
        report = find_verification(out, entry, args.verification) if args.cmd == "eval" else None
        with prepare(task, out, verify=True) as p:
            if entry["task_sha256"] != p.digest:
                raise ValueError("Task changed before verification")
            if args.cmd == "verify":
                verify(out, p, entry, video=args.video)
                return
            if report is not None:
                write_json(out / "verification.json", report)
            else:
                verify(out, p, entry)
            from gib.registry.history import snapshot

            if snapshot(task) != args.git_commit:
                raise ValueError("Task revision changed before model launch")
            run_episode(out, p, dict(entry, role="live", git_commit=args.git_commit), live=args)
            if rescore(task, out, out / "rescore") != read(out / "score.json"):
                raise ValueError("Score changed on identical input")
            receipt = evaluation(out, entry)
            write_json(out / "evaluation.json", receipt)
            result = {k: v for k, v in receipt.items() if k not in entry and k != "sha256"}
            write_json(out / "report.json", result)
            print(result)
        return
    run = args.run.resolve(strict=True)
    require_match(read(run / "entry.json"), inputs(entry))
    if args.cmd == "rescore":
        score = rescore(task, run, out)
        if score != read(run / "score.json"):
            raise ValueError("Score changed on identical input")
        print(score)
    elif args.cmd == "replay":
        payload = read(run / "trace/decisions.json")
        if payload["schema"] not in (FORMAT, STREAM) or not payload["requests"]:
            raise ValueError("Missing or invalid decision evidence")
        with prepare(task, out, verify=True) as p:
            run_episode(
                out, p, dict(entry, role="replay"), requests=payload["requests"], schema=payload["schema"]
            )
        from gib.evaluator.ledger import compare_replay

        print(compare_replay(run, out))
    else:
        raise ValueError(args.cmd)
