"""Forward-only physical execution for confirmed Adapter v1 commands."""
from collections import deque
from dataclasses import dataclass, field

from simple_rua.environment import MotionResult, bridge_call
from .decisions import MissingEvidence


@dataclass
class Work:
    key: int
    packet: object
    event: dict
    meta: dict = field(default_factory=dict)
    actions: deque = field(default_factory=deque)
    service: int | None = None
    freed: int | None = None
    job: dict | None = None
    result: MotionResult | None = None
    history: list = field(default_factory=list)


class Execution:
    """An actuator queue, a set of sensor deliveries and one simulator owner."""

    def __init__(self, driver, channel):
        self.d, self.channel = driver, channel
        self.bridge, self.source = driver.bridge, driver.source
        self.pending = {}
        self.motions = deque()
        self.cameras = {}

    def finish(self, work, answer):
        k = work.key
        if "error" in answer:
            if self.source.frozen and not work.event.get("rejected"):
                raise MissingEvidence("Previously accepted action was rejected")
            work.event["rejected"] = True
            self.bridge.log("tool.end", id=k, error=answer["error"], **work.meta)
        else:
            if work.event.get("rejected"):
                raise MissingEvidence("Previously rejected action was accepted")
            self.bridge.log("tool.end", id=k, result=answer, **work.meta)
        self.source.complete(k, self.d.now, service=work.service, freed=work.freed)
        received = self.channel.reply(work.packet, answer)
        self.bridge.log("tool.received", id=k, **work.packet.sender, received_ns=received)
        del self.pending[k]

    def camera(self, work):
        result = work.result
        earliest = result.end_tick * self.d.period if result else 0
        shot = self.d.camera.observe(self.d.now, earliest)
        self.cameras[work.key] = (shot["ready_ns"], shot, None)

    def deliver(self):
        for key, (at, shot, reply) in list(self.cameras.items()):
            if at != self.d.now:
                continue
            work = self.pending[key]
            if reply is None:
                frame = next(f for f in self.d.recent if f.target_ns == shot["sample_ns"])
                r = work.result
                history = (work.history, r) if work.packet.tool == "execute" else None
                reply = self.bridge.observe(key, r.end_tick if r else 0, r.step if r else None,
                                            confirmed=frame, history=history)
                if "error" in work.meta:
                    reply["data"]["error"] = work.meta["error"]
                if self.d.image_ns:
                    self.cameras[key] = (at + self.d.image_ns, shot, reply)
                    continue
            del self.cameras[key]
            self.finish(work, reply)

    def motion(self):
        """Start on a control boundary. Keep the device until completion, separate from imaging."""
        d = self.d
        while self.motions:
            work = self.motions[0]
            if work.service is None:
                work.service = d.now
                # A queued batch must be validated against the target left by its predecessor.
                if work.packet.tool == "execute":
                    try:
                        d.validate_actions(list(work.actions))
                    except ValueError as exc:
                        self.motions.popleft()
                        self.finish(work, dict(error=str(exc)))
                        continue
            if work.job is not None:
                if "result" not in work.job:
                    return
                result = work.result = work.job["result"]
                if not isinstance(result, MotionResult):
                    raise TypeError("A motion must return a MotionResult")
                work.job = None
                d.motion_call = None
                work.meta.update(step=result.step, motion=result.motion, waypoint=result.waypoint)
                if result.motion != "completed":
                    work.meta["error"] = f"Action {work.meta['action']} ({work.meta['tool_name']}) {result.motion}"
                    if result.waypoint is not None:
                        target = result.waypoint
                        start = "the starting pose" if target == 1 else f"waypoint {target - 1}"
                        work.meta["error"] += f" while moving from {start} to waypoint {target}"
                    if result.detail:
                        work.meta["error"] += f". {result.detail}"
                    work.meta["error"] += ". No later actions ran."
                    work.actions.clear()
            if work.actions:
                if d.now % d.period:
                    return
                action = work.actions.popleft()
                name = action["tool"]
                args = {k: v for k, v in action.items() if k != "tool"}
                work.meta.update(action=work.meta.get("action", 0) + 1, tool_name=name)
                d.motion_call = work.key
                try:
                    work.job = d.runtime.submit(name, args)
                except ValueError as exc:
                    d.motion_call = None
                    if work.result is None:
                        work.freed = d.now
                        self.motions.popleft()
                        self.finish(work, dict(error=str(exc)))
                        continue
                    work.meta["error"] = (
                        f"Action {work.meta['action']} ({name}) failed. Earlier actions ran. No later actions ran. {exc}"
                    )
                else:
                    if work.result is not None:
                        work.history.append(self.bridge.stage_step(work.result, d.recent[-1]))
                    return
            work.freed = d.now
            self.motions.popleft()
            self.camera(work)

    def dispatch(self, plan):
        packet = self.channel.queue.popleft()
        k = self.source.begin(plan, packet)
        tool, args = packet.tool, packet.args
        self.bridge.log("tool.begin", id=k, tool=tool, arguments=args, **packet.sender)
        work = self.pending[k] = Work(k, packet, plan.call)
        token = bridge_call.set(k)
        try:
            if tool not in self.bridge.allowed:
                raise MissingEvidence(f"Prohibited robot tool {tool!r}")
            if packet.sender.get("invalid_arguments"):
                self.finish(work, dict(error="Invalid MCP arguments"))
                return
            if tool == "observe":
                self.camera(work)
                return
            try:
                spec = self.bridge.catalog.get(tool)
                if spec and (spec.motion or tool == "execute"):
                    validated = spec.validate(args)
                    if tool == "execute":
                        work.actions.extend(validated["actions"])
                    else:
                        work.actions.append(dict(tool=tool, **validated))
                    self.motions.append(work)
                    return
                answer = self.bridge.dispatch(k, tool, args, work.meta)
            except ValueError as exc:
                answer = dict(error=str(exc))
            except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
                if tool != "view_image":
                    raise
                answer = dict(error=str(exc))
            self.finish(work, answer)
        finally:
            bridge_call.reset(token)

    def advance(self, target):
        d = self.d
        job = None
        if self.motions:
            job = self.motions[0].job
            if job is None:
                target = min(target, d.now + (-d.now % d.period))
        if self.cameras:
            target = min(target, min(item[0] for item in self.cameras.values()))
        if target <= d.now:
            raise MissingEvidence("A command would reverse or stall deployment time")
        start = d.now
        d.until(target, job)
        d.record("motion" if job else "decision", start)

    def run(self, stop):
        d = self.d
        while not d.timed_out:
            self.motion()
            self.deliver()
            packet = self.channel.queue[0] if self.channel.queue else None
            plan = self.source.plan(packet)
            if plan.kind == "evidence":
                if stop.is_set():
                    # The collector may have flushed a terminal between plan() and stop.
                    if self.source.plan(packet).kind == "evidence":
                        raise MissingEvidence("Agent exited before confirming its causal prefix")
                    continue
                self.channel.poll(.02)
                continue
            if plan.kind == "result":
                if not self.pending:
                    raise MissingEvidence("Cannot resolve pending dependency")
                self.advance(d.clock.limit)
                continue
            if plan.kind == "finish" and not self.pending:
                start = d.now
                d.until(plan.at)
                if not d.timed_out:
                    while not stop.is_set():
                        self.channel.poll(.02)
                        if self.channel.queue:
                            raise MissingEvidence("Command after final submission")
                return start
            if plan.at == d.now:
                self.dispatch(plan)
            else:
                self.advance(plan.at)
        # At equality the deadline wins. The client cannot use a result at this boundary.
        for work in self.pending.values():
            if work.service is None and work in self.motions:
                work.service = d.now
            self.source.complete(work.key, d.now, service=work.service, freed=work.freed)
            self.bridge.log("tool.end", id=work.key, error="Target deadline reached")
        return d.now
