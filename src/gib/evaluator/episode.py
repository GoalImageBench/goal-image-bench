"""Shared live, replay and reference physics. No author scoring runs in the controller."""

import json
from contextlib import contextmanager

import numpy as np
import warp as wp
from simple_rua.environment import Evaluation, Goal, TaskSpec
from simple_rua.recording.driver import TargetDriver

from gib.embodiments import resolve
from gib.protocol import CAMERA_HZ, CONTROL_HZ, DEPLOYMENT, POLICY
from gib.registry.evidence import RENDERER
from gib.runtime.session import Runtime
from gib.stations.camera import TABLE_Z
from gib.validation.views import compare


def table_poses(poses):
    result = {}
    for k, pose in poses.items():
        a = np.array(pose, dtype=float)
        a[..., 2] -= TABLE_Z
        result[k] = a.tolist()
    return result


def robot_spec(p):
    device = resolve(p.task.station)
    robot = device.describe(p.sensor.world)
    robot["tools"] = {k: v.description for k, v in device.tools.items()}
    robot["wrist_protection"] = POLICY
    robot["camera"] = p.cameras["initial"]
    robot["goal_cameras"] = [p.cameras[k] for k in p.task.goals]
    return robot


class Episode:
    def __init__(self, prepared, trace):
        self.p = prepared
        self.trace = trace
        t = prepared.task
        self.embodiment = resolve(t.station)
        note = (
            f"Reproduce the physical result specified by the {len(t.goals)} goal image(s). "
            "The last opening image shows the initial scene. Use the supplied robot tools. "
            f"You have {t.time_limit_s} seconds of evaluation time, including thinking and motion. "
            f"The total offline script budget is {t.budget_ns / 1e9:g} seconds (2% of the limit). "
            "Each goal has its own external calibration in goal_cameras, in attachment order. "
            "The camera module uses the live external calibration only. Offline Python supports "
            "`from kinematics import fk, ik, wrist_camera_pose`. "
            "fk(joints, arm=None) returns [x,y,z,qw,qx,qy,qz], ik(poses, arm=None, seed=None) accepts "
            "those poses or [x,y,z,yaw_deg] and returns joints (NaN on failure). wrist_camera_pose(joints, "
            "arm=None) returns C,R (right/down/forward). All accept one row or a batch. Omit gripper values. "
            "No collision checks. All run calls, including failures and sandbox startup, count toward the "
            "script budget via independent replay on the reference machine. Local timings can differ. "
            "Exceeding the budget invalidates the episode. "
            f"At {POLICY['limit_n']:g} N on any wrist the whole robot stops and attempts to retrace its last "
            f"{POLICY['history_ms']} ms of arm motion together, holding jaw openings. Protection consumes time. "
            "Release the objects and leave the result stable. Use clock() for evaluation time."
        )
        meta = dict(
            host_timing=2,
            physics_hz=CONTROL_HZ,
            camera_hz=CAMERA_HZ,
            simulator="newton",
            renderer=RENDERER,
            deployment=DEPLOYMENT,
            time_limit_s=t.time_limit_s,
        )
        self.spec = TaskSpec(
            t.id,
            note,
            robot_spec(prepared),
            prepared.images["initial"],
            CAMERA_HZ,
            tuple(
                Goal(k, prepared.images[k], prepared.cameras[k], prepared.wrist_images.get(k))
                for k in t.goals
            ),
            metadata=meta,
            tools=self.embodiment.tools,
        )

    def public_state(self, state):
        public = self.embodiment.public_state(state)
        if "safety" in state:
            public["safety"] = state["safety"]
        return public

    def render_sample(self, row):
        world = self.p.sensor.world
        world.place(row["q"], row["poses"])
        rgb, row["wrist_rgb"] = self.p.sensor.capture(self.p.cameras["initial"], settle=row["tick"] == 0)
        return rgb

    def evaluate(self, row, seconds):
        frame = dict(
            tick=row["tick"],
            seconds=seconds,
            step=row["step"],
            moving=row["moving"],
            state=row["state"],
            poses=table_poses(row["poses"]),
            contacts=row["contacts"],
        )
        self.trace.write(json.dumps(frame, separators=(",", ":"), allow_nan=False) + "\n")
        return Evaluation(terminated=seconds >= self.p.task.time_limit_s)


class Driver(TargetDriver):
    @contextmanager
    def open_runtime(self, stop):
        with wp.ScopedDevice("cpu"):
            p = self.env.embodiment.create_controller(self.env.p.folder, self, stop)
        yield Runtime(p, rewindable=False)

    def snapshot(self):
        exposure = super().snapshot()
        row = exposure.row
        poses = row["poses"]
        if not row["tick"]:
            if not np.allclose(row["q"], self.env.p.sensor.world.meta["home"], atol=1e-6, rtol=0):
                raise ValueError("Robot differs from the station home configuration")
            for k, pose in self.env.p.layouts["initial"].items():
                if not np.allclose(poses[k], pose, atol=1e-6, rtol=0):
                    raise ValueError(f"{k} differs from the declared initial state")
        return exposure

    def evaluate(self, exposure, terminal=False):
        if self.frame == 0:
            from pathlib import Path

            from PIL import Image

            from gib.registry import write_json

            folder = Path(self.env.trace.name).parent
            report = compare(self.spec.start, exposure.rgb, rtx=True)
            write_json(folder / "initial_diff.json", report)
            if not report["match"]:
                Image.fromarray(exposure.rgb).save(folder / "actual_initial.png")
                raise ValueError("Actual Newton frame zero differs from submitted initial image")
        return super().evaluate(exposure, terminal)
