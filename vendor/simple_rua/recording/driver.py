"""Target-time execution shared by simulated robots.

The decision source supplies absolute target nanoseconds at causal boundaries.
Only the owner thread advances physics, up to a confirmed target time.
"""
from collections import deque
from dataclasses import asdict, dataclass
import os
import time

from simple_rua.environment import Frame, bridge_call
from .target import Camera, NS, TargetClock


@dataclass
class Exposure:
    row: dict
    mono_ns: int
    wall_ns: int
    rgb: object = None


class TargetDriver:
    client_clock = True

    def __init__(self, env, source, *, camera=Camera(), image_ns=0, record_video=True):
        self.env, self.spec, self.source = env, env.spec, source
        self.record_video = record_video
        self.camera, self.image_ns = camera, image_ns
        meta = self.spec.metadata
        self.clock = TargetClock(meta["physics_hz"], round(meta["time_limit_s"] * NS))
        self.period = self.clock.period
        if camera.hz != self.spec.fps or camera.hz > meta["physics_hz"]:
            raise ValueError("Camera rate must match the recording and not exceed the control rate")
        if type(image_ns) is not int or image_ns < 0:
            raise ValueError("Expected a nonnegative image delivery latency in ns")
        meta.update(target_camera=asdict(camera), image_ns=image_ns, revalidate_static_frames=False)
        self.now = self.frame = self.seq = 0
        self.timed_out = False
        self.recent = deque(maxlen=3 + camera.hz * camera.latency_ns // NS)
        self.steps = []
        self.motion_call = None

    def timestamp(self, event, host_ns):
        # The collector thread can report a submission before the owner has
        # advanced to it. The authoritative endpoint is target.finish/timeout.
        return self.now

    def send(self, event):
        data = event.data if self.motion_call is None else dict(event.data, call=self.motion_call)
        self.bridge.log(event.kind, source="environment", tick=event.tick, data=data,
                        mono_ns=event.mono_ns, wall_ns=event.wall_ns)

    def record(self, kind, start, **data):
        self.seq += 1
        self.bridge.log("target." + kind, source="environment", tick=self.runtime.tick,
                        data=dict(seq=self.seq, call=bridge_call.get(), start_ns=start,
                                  end_ns=self.now, **data))

    def snapshot(self):
        start = time.monotonic_ns()
        row = self.runtime.snapshot()
        row["host"] = dict(physics_pid=os.getpid(), measured_ns=time.monotonic_ns(), advances=self.steps)
        self.steps = []
        return Exposure(row, start, time.time_ns())

    def render(self, exposure):
        timing = exposure.row["host"]
        timing["received_ns"] = time.monotonic_ns()
        # A frozen motion reference needs real pixels at frame zero only.
        if self.frame and not self.record_video:
            return
        timing["render_start_ns"] = time.monotonic_ns()
        exposure.rgb = self.env.render_sample(exposure.row)
        timing["render_end_ns"] = time.monotonic_ns()

    def evaluate(self, exposure, terminal=False):
        row, timing = exposure.row, exposure.row["host"]
        timing["evaluate_start_ns"] = time.monotonic_ns()
        result = self.env.evaluate(row, self.now / NS)
        timing["evaluate_end_ns"] = time.monotonic_ns()
        state = row["state"]
        frame = Frame(row["tick"], exposure.rgb, self.env.public_state(state), result, row["step"], row["moving"],
                      mono_ns=exposure.mono_ns, wall_ns=exposure.wall_ns,
                      gripper_gap_m=state.get("width"), host=timing, target_ns=self.now,
                      terminal=terminal, wrist_rgb=row.get("wrist_rgb"))
        if not terminal:
            self.recent.append(frame)
            self.frame += 1
        return frame

    def sample(self, terminal=False):
        exposure = self.snapshot()
        self.render(exposure)
        return self.evaluate(exposure, terminal)

    def advance_tick(self):
        start = time.monotonic_ns()
        with self.runtime.lock:
            self.runtime.advance()
        self.steps.append((start, time.monotonic_ns()))

    def until(self, end, job=None):
        """Complete the tick before an equal-time exposure, even at the deadline."""
        if type(end) is not int or end < self.now:
            raise ValueError(f"Invalid target boundary {end} at {self.now} ns")
        end = min(end, self.clock.limit)
        p = self.runtime
        while self.now < end:
            exposure = self.camera.exposure(self.frame)
            tick = (p.tick + 1) * self.period
            self.now = min(end, exposure, tick)
            if self.now == tick:
                self.advance_tick()
            if self.now == exposure:
                self.recorder.append(self.sample(), self.bridge.publish)
            if job is not None and "result" in job:
                break
        if self.now == self.clock.limit:
            self.timed_out = True
            self.stop.set()

    def advance(self, kind, end, *, job=None, **fields):
        start = self.now
        self.until(end, job)
        self.record(kind, start, **fields)
        if self.timed_out:
            raise TimeoutError("Target deadline reached")

    def begin(self, key, tool, *, sent_ns):
        target = self.source.before(key, tool, sent_ns, self.now)
        self.advance("decision", target, tool=tool)

    def complete(self, key, tool, meta):
        self.source.after(key, self.now)

    def read_clock(self):
        """Read target time after begin() has accounted for this decision."""
        def display(ns):
            minutes, ms = divmod((ns + 500_000) // 1_000_000, 60_000)
            return f"{minutes:02d}:{ms // 1000:02d}.{ms % 1000:03d}"

        elapsed = self.now
        remaining = self.clock.limit - elapsed
        return dict(elapsed=display(elapsed), remaining=display(remaining),
                    elapsed_s=elapsed / NS, remaining_s=remaining / NS)

    def validate_actions(self, actions):
        self.runtime.validate_actions(actions)

    def execute(self, tool, args):
        p = self.runtime
        if tool == "get_robot_state":
            return p.measure()
        if not self.spec.tools[tool].motion:
            return p.query(tool, args)
        self.advance("grid", self.now + (-self.now % self.period))
        self.motion_call = bridge_call.get()
        try:
            job = p.submit(tool, args)
            self.advance("motion", self.clock.limit, job=job, step=p.step, tool=tool)
            return job["result"]
        finally:
            self.motion_call = None

    def observe(self, key, end_tick):
        shot = self.camera.observe(self.now, end_tick * self.period)
        self.advance("camera", shot["ready_ns"], **shot)
        return next(frame for frame in self.recent if frame.target_ns == shot["sample_ns"])

    def image(self, key, sample):
        self.advance("image", self.now + self.image_ns, frame=sample.host["frame"])

    def open_runtime(self, stop):
        """Return a context manager yielding the episode runtime."""
        raise NotImplementedError

    def stream(self, stop, server, recorder, bridge):
        self.stop, self.recorder, self.bridge = stop, recorder, bridge
        with self.open_runtime(stop) as self.runtime:
            yield self.sample()
            if getattr(self.source, "streaming", False) is True:
                from .execution import Execution
                start = Execution(self, server).run(stop)
            else:
                while not stop.is_set():
                    server.handle_request()
                start = self.now
                if not self.timed_out:
                    self.until(self.source.finish(self.now))
            if (self.now + 500) // 1000 > recorder.pts:
                recorder.append(self.sample(terminal=True), bridge.publish)
            self.record("timeout" if self.timed_out else "finish", start)
