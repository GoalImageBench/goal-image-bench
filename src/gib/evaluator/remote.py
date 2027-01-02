"""Contributor runs use a serial decision clock measured entirely on the GPU host."""

import base64
import select
import sys
import threading
import time
from dataclasses import asdict

from simple_rua.agents import Opening
from simple_rua.recording.capture import Recorder, write_line
from simple_rua.recording.decisions import Decisions
from simple_rua.system import host
from simple_rua.tools.bridge import Bridge

from gib.agents.remote import receive, send
from gib.protocol import CONTRIBUTOR
from gib.registry import write_json


class Serial(Decisions):
    """One measured wait followed by at most one tool. Reuse the serial replay format."""

    def __init__(self, limit_ns):
        self.limit = limit_ns
        self.starts, self.costs, self.groups = {}, {}, []

    def before(self, key, tool, sent_ns, now_ns):
        group = self.groups[-1]
        group["calls"].append(dict(id=key, tool=tool, at_ns=group["duration_ns"]))
        return super().before(key, tool, sent_ns, now_ns)

    def handle_request(self):
        driver = self.bridge.driver
        remaining = self.limit - driver.now
        timeout = max(0, self.start + remaining - time.monotonic_ns()) / 1e9
        if select.select([self.reader], [], [], timeout)[0]:
            packet = receive(self.reader)
        else:
            packet = None
        elapsed = remaining if packet is None else min(time.monotonic_ns() - self.start, remaining)
        group = dict(request=str(len(self.groups) + 1), duration_ns=elapsed, calls=[])
        self.groups.append(group)
        if elapsed == remaining or packet == {"finish": True}:
            self.idle_timeout = packet is None
            send(self.writer, deadline=elapsed == remaining)
            driver.stop.set()
            return
        tool, args, rpc = packet["tool"], packet["args"], packet["rpc"]
        if tool not in self.bridge.allowed or not isinstance(args, dict):
            raise ValueError("Invalid remote tool request")
        group["rpc_id"] = rpc
        answer = self.bridge.call(tool, args, dict(sent_ns=self.start + elapsed, rpc_id=rpc))
        if driver.timed_out:
            self.idle_timeout = False
            send(self.writer, deadline=True)
        else:
            if "image" in answer:
                answer["png"] = self.png(answer.pop("image"))
            self.publish(**answer)

    def png(self, name):
        return base64.b64encode((self.bridge.root / name).read_bytes()).decode("ascii")

    def publish(self, **packet):
        self.start = time.monotonic_ns()
        send(self.writer, **packet)


def supervise(run, env, driver, stack, live, entry):
    trace, spec = run / "trace", env.spec
    source = driver.source
    source.reader, source.writer = sys.stdin.buffer, live.ssh_output
    with (trace / "session.jsonl").open("x") as events, Recorder(run, spec) as recorder:

        def log(event, *, source="tools", **fields):
            write_line(events, dict(event=event, source=source, target_ns=driver.now, **fields))

        bridge = source.bridge = Bridge(run, driver, log, shell=True, driver=driver)
        bridge.run_command = host.prepare_shell(run, stack)
        tools = sorted(bridge.allowed)
        catalog = [v.public(k) for k, v in bridge.catalog.items()]
        write_json(trace / "robot_tools.json", catalog)
        for sample in driver.stream(threading.Event(), source, recorder, bridge):
            recorder.append(sample, bridge.publish)
            initial = bridge.observe(0, initial=sample)["data"]
            opening = Opening(spec.instruction, spec.get_robot_spec(), tools, initial, spec.goal_list())
            source.publish(
                opening=asdict(opening),
                catalog=catalog,
                images=[source.png(name.removeprefix("../")) for name in opening.images],
            )
        result = receive(source.reader)
        # One late request can cross the outbound deadline notification in flight.
        if source.idle_timeout and ("tool" in result or result == {"finish": True}):
            result = receive(source.reader)
        bridge.scripts.close()
        status = recorder.finish("environment_terminated" if driver.timed_out else "finished", 0)
    launch = dict(agent=live.session.agent, model=live.session.model, effort=live.session.effort)
    write_json(
        run / "entry.json",
        dict(entry, **launch, **CONTRIBUTOR, fast=live.session.fast, version_cli=result["version"]),
    )
    write_json(
        trace / "invocation.json",
        dict(
            launch,
            **CONTRIBUTOR,
            argv=result["argv"],
            fixture=result["fixture"],
            task=spec.task_id,
            goals=spec.goal_list(),
            tools=tools,
            robot=spec.get_robot_spec(),
            instruction=spec.instruction,
        ),
    )
    write_json(trace / "permissions.json", result["permissions"])
    (trace / "adapter-events.jsonl").write_text(result["events"])
    return status


def check_serial(trace, program, costs, permission, launch, limit):
    """Bind the serial Linux record to the native client's independently recorded RPCs."""
    from simple_rua.agents.evidence import AdapterEvidence
    from simple_rua.recording.decisions import FORMAT

    from gib.registry.evidence import digest

    path = trace / "adapter-events.jsonl"
    if program["schema"] != FORMAT or permission.get("adapter") != dict(
        version=1, events_sha256=digest(path)
    ):
        raise ValueError("Invalid SSH contributor evidence")
    ev = AdapterEvidence()
    ev.read_probe(path, journal=True)
    ev.refresh(final=True)
    timed_out = costs["online_ns"] == limit
    attempts = ev.ordered()
    last = ev.ends.get(attempts[-1].request_id) if attempts else None
    if not attempts or (not timed_out and (not last or not last.final)):
        raise ValueError("Missing native submission")
    receipts = [r["request"] for r in permission["receipts"]]
    expected = [
        s.request_id
        for s in attempts
        if permission["harness"] != "codex"
        or (s.request_id in ev.ends and ev.ends[s.request_id].outcome == "completed")
    ]
    if receipts != expected:
        raise ValueError("SSH model receipt mismatch")
    calls = [c for s in attempts for c in ev.calls.get(s.request_id, {}).values()]
    groups = program["requests"]
    seen = set()
    for i, group in enumerate(groups):
        if not group["calls"] and i == len(groups) - 1:
            break
        (call,) = group["calls"]
        rpc = group["rpc_id"]
        if rpc in seen or i >= len(calls) or rpc not in ev.bindings or rpc not in ev.ingress:
            raise ValueError("Missing or duplicate SSH tool identity")
        native = calls[i]
        _, cid, sent = ev.bindings[rpc]
        if (
            (native.call_id, native.tool) != (cid, call["tool"])
            or sent != ev.ingress[rpc]
            or call["tool"] not in launch["tools"]
            or call["at_ns"] != group["duration_ns"]
        ):
            raise ValueError("SSH tool evidence mismatch")
        if not (timed_out and i == len(groups) - 1):
            if rpc not in ev.returned or (native.request_id, cid) not in ev.deliveries:
                raise ValueError("Missing SSH client delivery")
        seen.add(rpc)
    if not timed_out and (
        groups[-1]["calls"]
        or seen != ev.returned.keys()
        or seen != ev.bindings.keys()
        or len(calls) != len(seen)
        or len(ev.deliveries) != len(seen)
    ):
        raise ValueError("Incomplete SSH tool evidence")
