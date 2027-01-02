"""Dual I2RT YAM in Newton. Mount the calibrated RoboCurve rig in tabletop coordinates."""

import json
import time
from hashlib import sha256

import mujoco
import newton as nt
import numpy as np
import warp as wp
from scipy.spatial.transform import Rotation
from simple_rua.environment import MotionResult
from simple_rua_envs import yam
from simple_rua_envs.panda.robot import PHYSICS_HZ
from simple_rua_envs.yam import FORWARD, HOME, OPEN, SIDES
from yam_arena import YAM_URDF, station
from yam_arena import constants as c
from yam_arena.analysis import read_stl

from gib.embodiments.queries import KinematicQueries

from .control import MotionController
from .dynamics import Dynamics
from .world import World, xf


def robot_digest():
    """The robot and hulls come from outside the hashed OrganizeIt export."""
    digest = sha256(YAM_URDF.read_bytes())
    for path in sorted((YAM_URDF.parent / "collision").rglob("*.stl")):
        digest.update(path.relative_to(YAM_URDF.parent).as_posix().encode() + b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def gripper_surfaces(link, mesh):
    """Separate the 4310 CAD faces for rendering, without displacing contact surfaces."""
    vertices = mesh.vertices.reshape(-1, 3)
    faces = mesh.indices.reshape(-1, 3)
    # Coordinates below are millimetres in the original I2RT STL files.
    tri = vertices[faces] * 1000
    if link == "gripper":
        # The two exposed 9 mm steel guides straddle the motor centre line.
        x, y, z = np.moveaxis(tri, -1, 0)
        rail = (np.abs(np.abs(x - 14) - 22.5) <= 4.51) & (np.abs(y - 46.4) < 45.5)
        detail = (rail & (z <= -123.89) & (z >= -130.41)).all(axis=1)
        base = (0.19, 0.195, 0.2)
        accent = (0.79, 0.79, 0.78)
        material = dict(roughness=0.31, metallic=0.75)
    else:
        # The inside of each triangular jaw has a tapered grip face and a flat tip.
        inward = 1 if link == "tip_left" else -1
        edge = 46.917 if inward == 1 else 45.881
        depth = inward * (edge - tri[:, :, 1])
        height = -tri[:, :, 2]
        taper = (203.45 - height) * 0.0605
        detail = ((height >= 146) & (np.abs(depth - np.maximum(taper, 0)) < 0.04)).all(axis=1)
        base = (0.262, 0.267, 0.275)
        accent = (1.0, 1.0, 1.0)
        # Fine diamond tread in surface coordinates. The contact mesh stays flat.
        a, b = np.indices((128, 128))
        ridge = np.minimum((a + b) % 32, (a - b) % 32)
        tread = np.where(ridge < 4, 32, np.where(ridge < 8, 77, 54)).astype(np.uint8)
        material = dict(
            roughness=0.73,
            metallic=0.0,
            texture=np.repeat(tread[:, :, None], 3, axis=2),
            uvs=vertices[:, [0, 2]] / 0.008,
        )
    if not detail.any() or detail.all():
        raise ValueError(f"Unexpected I2RT gripper surface on {link}")
    body = nt.Mesh(
        vertices,
        faces[~detail].ravel(),
        color=base,
        roughness=0.49,
        metallic=0.22 if link == "gripper" else 0.04,
        compute_inertia=False,
    )
    insert = nt.Mesh(vertices, faces[detail].ravel(), color=accent, compute_inertia=False, **material)
    return body, insert


def covers(b, links):
    """Apply the station covers and gripper finishes to visuals only."""
    cfg = b.ShapeConfig(density=0, has_shape_collision=False, has_particle_collision=False)
    for link in ("gripper", "tip_left", "tip_right"):
        ids = [links[side + "/" + link] for side in SIDES]
        shapes = [
            i
            for i, body in enumerate(b.shape_body)
            if body in ids and b.shape_flags[i] & nt.ShapeFlags.VISIBLE
        ]
        if len(shapes) != len(ids):
            raise ValueError(f"Expected one visual per YAM {link}")
        body, insert = gripper_surfaces(link, b.shape_source[shapes[0]])
        for i in shapes:
            if b.shape_flags[i] != nt.ShapeFlags.VISIBLE:
                raise ValueError("Cannot replace a collision mesh")
            b.shape_source[i], b.shape_color[i] = body, body.color
            b.add_shape_mesh(
                b.shape_body[i], xform=b.shape_transform[i], mesh=insert, color=insert.color, cfg=cfg
            )
    for link, parts in station.ARM_PARTS.items():
        ids = [links[side + "/" + link] for side in SIDES]
        for i, body in enumerate(b.shape_body):
            if body in ids:
                b.shape_flags[i] &= ~nt.ShapeFlags.VISIBLE
        for color, path in parts.items():
            vertices = read_stl(path).reshape(-1, 3) @ station.ARM_PART_ROT.T + station.ARM_PART_POS[link]
            rgb = station.ARM_COLORS[color]
            mesh = nt.Mesh(vertices, np.arange(len(vertices)), color=rgb, compute_inertia=False)
            for body in ids:
                b.add_shape_mesh(body, mesh=mesh, color=rgb, cfg=cfg)


class YamWorld(World):
    base_links = tuple(side + "/base" for side in SIDES)
    finger_bodies = tuple(f"{side}_yam_tip_{tip}" for side in SIDES for tip in SIDES)

    def add_robot(self, b, bodies, render):
        self.table = json.loads((self.folder / "rig.json").read_text())["table"]
        # Align the station tabletop with the export. Keep 5 cm from mount axis to near edge.
        self.shift = np.array([0.0, 0.05 - self.table["width"] / 2, self.table["height"] - station.TABLE_TOP])
        self.bases = {s: self.shift + FORWARD.apply(station.BASES[s]) for s in SIDES}
        self.links = {}
        for name in list(bodies):
            if name.startswith("panda_") or name in ("pedestal", "camera_link"):
                del bodies[name]
        for side, pos in self.bases.items():
            first = len(b.body_label)
            b.add_urdf(
                str(YAM_URDF),
                xform=xf(np.r_[pos, FORWARD.as_quat()]),
                floating=False,
                enable_self_collisions=False,
            )
            for i in range(first, len(b.body_label)):
                self.links[side + "/" + b.body_label[i].split("/")[-1]] = i
            for labels in (b.articulation_label, b.body_label, b.joint_label, b.shape_label):
                for i, label in enumerate(labels):
                    if label.startswith("yam"):
                        labels[i] = side + "_" + label
        if render:
            covers(b, self.links)
        if [name.split("/")[-1] for name in b.joint_label] != (["fixed_base"] + c.ALL_JOINTS) * 2:
            raise ValueError("Unexpected YAM joint ordering")
        # Robot-only collision exclusions are local to each URDF. The arms can hit one another.
        b.custom_attributes["mujoco:gravcomp"].values.update(dict.fromkeys(self.links.values(), 1.0))
        self.meta["home"] = HOME
        b.joint_q[:] = b.joint_target_q[:] = HOME
        drives = ([c.SHOULDER] * 3 + [c.WRIST] * 3 + [c.GRIPPER] * 2) * 2
        b.joint_target_ke[:] = [d["stiffness"] for d in drives]
        b.joint_target_kd[:] = [d["damping"] for d in drives]
        b.joint_effort_limit[:] = [d["effort"] for d in drives]
        b.joint_velocity_limit[:] = [d["velocity"] for d in drives]
        b.joint_friction[:] = [d.get("friction", 0.0) for d in drives]
        b.joint_target_mode[:] = [int(nt.JointTargetMode.POSITION)] * len(HOME)


def load(folder):
    with wp.ScopedDevice("cpu"):
        return Dynamics(folder, world=YamWorld)


class YamController(KinematicQueries, MotionController):
    """One clock, one synchronized pair of targets and a shared contact solver."""

    station = "dual_yam"

    def __init__(self, sim, output, stop):
        self.sim = sim
        self.model = m = sim.solver.mj_model
        self.data = sim.solver.mj_data
        self.fingers = {m.body(f"{side}_yam_tip_{tip}").id: side for side in SIDES for tip in SIDES}
        self.origin = np.array([0.0, 0.0, sim.world.table["height"]])
        wrists = {side: m.body(f"{side}_yam_gripper").id for side in SIDES}
        self.initialize(output, stop, wrists, [*range(6), *range(8, 14)])

    def validate_actions(self, actions):
        with self.lock:
            start = self.target.copy()
        ticks = 0
        for action in actions:
            if action["tool"] != "move_j":
                raise ValueError("YAM expects synchronized move_j targets")
            path, _ = yam.path(start, action["points"], PHYSICS_HZ)
            start = path[-1]
            ticks += len(path) + PHYSICS_HZ // 2
        if ticks > PHYSICS_HZ * 85:
            raise ValueError("Sequence exceeds the tool timeout. Split the actions.")

    def submit(self, tool, args):
        if tool != "move_j":
            raise ValueError("YAM expects synchronized move_j targets")
        with self.lock:
            if self.job is not None or self.stop.is_set():
                raise RuntimeError("YAM is busy or stopped")
            begin = time.monotonic_ns()
            path, ends = yam.path(self.target, args["points"], PHYSICS_HZ)
            self.step += 1
            self.job = dict(start=self.tick, path=path, ends=ends, index=0, tool=tool)
            self.mark(
                "motion.begin",
                step=self.step,
                tool=tool,
                points=args["points"],
                end_offsets=ends,
                plan_start_ns=begin,
                plan_end_ns=time.monotonic_ns(),
            )
            return self.job

    def plan_retreat(self, history):
        # A common time parametrization preserves coordination even when only one wrist hit.
        speed = np.tile(np.minimum(yam.SPEED[:6], 1.5), 2)
        span = len(history) - 1
        delta = np.abs(np.diff(history, axis=0))
        n = max(2, int(np.ceil(1.5 * span * PHYSICS_HZ * (delta / speed).max())))
        if n > 85 * PHYSICS_HZ:
            raise ValueError("Retreat exceeds the YAM motion window")
        t = np.arange(1, n + 1) / n
        u = (t * t * (3 - 2 * t) * span)[:, None]
        i = np.minimum(u[:, 0].astype(int), span - 1)
        path = history[i] + (u - i[:, None]) * (history[i + 1] - history[i])
        limits = np.tile(yam.LIMITS, (2, 1))
        if np.any(path < limits[:, 0] - 1e-6) or np.any(path > limits[:, 1] + 1e-6):
            raise ValueError("Retreat outside YAM joint range")
        return path, None

    def prepare_motion(self, elapsed):
        job = self.job
        self.target[:] = job["path"][min(elapsed, len(job["path"])) - 1]

    def finish_motion(self, elapsed):
        job = self.job
        if elapsed < job["ends"][job["index"]]:
            return
        index = job["index"] + 1
        final = index == len(job["ends"])
        if final and elapsed < len(job["path"]) + PHYSICS_HZ // 2:
            return
        error = abs(self.sim.snapshot()[:16] - self.target).reshape(2, 8)[:, :6].max()
        motion = "stalled" if final and error > 0.06 else "completed"
        measured = self.measure()
        self.mark("motion.waypoint", step=self.step, index=index, measured=measured, motion=motion)
        if not final:
            job["index"] = index
            return
        if motion == "stalled":
            self.target[:] = self.sim.snapshot()[:16]
        job["result"] = MotionResult(self.step, self.tick, motion, index)
        self.mark("motion.end", step=self.step, motion=motion, measured=measured)
        self.job = None

    def touching(self):
        touched = set()
        wrench = np.empty(6)
        for i, pair in enumerate(self.data.contact.geom):
            for body in self.model.geom_bodyid[pair[pair >= 0]]:
                if body in self.fingers:
                    mujoco.mj_contactForce(self.model, self.data, i, wrench)
                    if wrench[0] > 0:
                        touched.add(self.fingers[body])
        return touched

    def measure(self):
        q = self.sim.a.joint_q.numpy()[:16]
        state = dict(joint_pos=yam.joint_pos(q))
        hands = self.sim.a.body_q.numpy()
        for side in SIDES:
            pose = hands[self.sim.world.links[side + "/gripper"]]
            r = Rotation.from_quat(pose[3:])
            xyz = pose[:3] + r.apply(c.TCP_OFFSET) - self.origin
            state[side] = dict(
                xyz=xyz.round(6).tolist(), quat_wxyz=r.as_quat(scalar_first=True).round(7).tolist()
            )
        contacts = self.touching()
        state.update(
            width=min(state["joint_pos"][6::7]) * OPEN,
            left_contact="left" in contacts,
            right_contact="right" in contacts,
        )
        return state
