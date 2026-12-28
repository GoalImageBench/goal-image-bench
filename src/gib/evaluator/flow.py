"""One physics and clock path for references, live evaluations and replays."""

import math
import shutil
import time
from contextlib import ExitStack

from simple_rua.recording.decisions import FORMAT, Decisions

from gib.registry import select, write_json
from gib.registry.author import invoke
from gib.registry.evidence import (
    check_verify,
    evaluation,
    identity,
    inputs,
    read,
    require_match,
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


def run_episode(run, p, entry, *, requests=None, live=None):
    from simple_rua.runner import save_images, supervise

    from gib.agents.sandbox import prepare_sandbox
    from gib.evaluator.audit import audit, reconstruct
    from gib.evaluator.episode import Driver, Episode
    from gib.evaluator.ledger import finalize
    from gib.runtime.session import serial_reason

    t = p.task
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
        reason = serial_reason(env.embodiment, t, live)
        lookahead = reason is None
        if live is not None:
            prepare_sandbox(run, env.spec.robot["camera"])
            evidence = live.session.start(run, stack)
            harness = evidence.harness
            agent, policy, model, effort = harness.name, None, harness.model, harness.effort
            entry = dict(entry, version_cli=harness.version(), fast=evidence.fast)
        else:
            agent, policy = "scripted", "gib.agents.replay:replay"
            if any(c.get("tool") == "run" for g in requests for c in g["calls"]):
                prepare_sandbox(run, env.spec.robot["camera"])
            write_json(trace / "input.json", dict(schema=FORMAT, requests=requests))
        source = Decisions(limit_ns=limit, evidence=evidence, frozen=requests)
        driver = Driver(env, source, lookahead=lookahead)
        write_json(
            run / "entry.json",
            dict(entry, agent=agent, model=model, effort=effort, lookahead=lookahead, serial_reason=reason),
        )
        started = time.monotonic_ns()
        try:
            result = supervise(run, env, agent, policy, model, effort, stack, harness=harness, driver=driver)
        finally:
            if evidence:
                evidence.audit(timed_out=driver.timed_out)
        if result["status"] not in ("finished", "environment_terminated"):
            raise RuntimeError(f"{result['status']}: inspect {trace}/stderr.log")
        source.save(trace, driver.now)
    finalize(run, time.monotonic_ns() - started)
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


def verify(out, p, entry):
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


def submit(args, task, out, entry):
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
    if receipt != evaluation(run, historical):
        raise ValueError("Local evidence differs from the selected evaluation")
    same_inputs = inputs(historical) == inputs(entry)
    if same_inputs and rescore(task, run, out) != read(run / "score.json"):
        raise ValueError("Score changed on identical input")
    if args.verification or same_inputs:
        report = read((args.verification or run) / "verification.json")
    else:
        with prepare(task, out, verify=True) as p:
            if entry["task_sha256"] != p.digest:
                raise ValueError("Task changed before verification")
            report = verify(out, p, entry)
    packet = submission(receipt, report, entry)
    if task.digest() != entry["task_sha256"]:
        raise ValueError("Task changed before submission")
    select(task, receipt["id"])
    write_json(task.path / "submission.json", packet)
    print(task.path / "submission.json")


def dispatch(args, task, out, sim_id):
    entry = identity(task, sim_id)
    if args.cmd in ("submit", "pack"):
        submit(args, task, out, entry)
        return
    if args.cmd in ("verify", "eval"):
        with prepare(task, out, verify=True) as p:
            if entry["task_sha256"] != p.digest:
                raise ValueError("Task changed before verification")
            if args.cmd == "verify":
                verify(out, p, entry)
                return
            if args.verification:
                report = read(args.verification / "verification.json")
                check_verify(report, entry)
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
        if payload["schema"] != FORMAT or not payload["requests"]:
            raise ValueError("Missing or invalid decision evidence")
        with prepare(task, out, verify=True) as p:
            run_episode(out, p, dict(entry, role="replay"), requests=payload["requests"])
        from gib.evaluator.ledger import compare_replay

        print(compare_replay(run, out))
    else:
        raise ValueError(args.cmd)
