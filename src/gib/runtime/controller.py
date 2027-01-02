"""SimpleRUA control ticks with two Newton dynamics steps per tick."""

import json
from types import SimpleNamespace

import mujoco
import numpy as np
from sapien import Pose
from sapien.wrapper.pinocchio_model import PinocchioModel
from scipy.interpolate import CubicSpline
from simple_rua_envs.panda.motion import JOINT_ACCELERATION, JOINT_SPEED, MotionPlanner, segment_ticks
from simple_rua_envs.panda.physics import PandaMotion
from simple_rua_envs.panda.robot import ARM_DAMPING, DEFAULT_GRIPPER, PHYSICS_HZ

from gib.embodiments.queries import KinematicQueries

from .control import MotionController
from .dynamics import DT, Dynamics
from .world import ARMATURE

# Panda limits from libfranka 0.9.2 rate_limiting.h. Keep the benchmark's
# nominal acceleration ceiling and leave headroom for tracking error.
ACCELERATION = np.minimum(JOINT_ACCELERATION, [15.0, 7.5, 10.0, 12.5, 15.0, 20.0, 20.0])
JERK = np.array([7500.0, 3750.0, 5000.0, 6250.0, 7500.0, 10000.0, 10000.0])


# Downward speed targets in m/s for the TCP in the work area and the
# rigid wrist hardware at the table surface. No object poses are used.
APPROACH_SPEED = 0.12
WRIST_APPROACH_SPEED = 0.03
APPROACH_HEIGHT = 0.12
BRAKING_ACCELERATION = 1.0


def substep_velocity(q, ends):
    """Hermite midpoint between each pair of 250 Hz poses, at rest at waypoints."""
    delta = np.diff(q, axis=0)
    tangent = np.zeros_like(q)
    tangent[1:-1] = (delta[1:] + delta[:-1]) * 0.5
    tangent[ends] = 0
    offset = np.diff(tangent, axis=0) / 8
    return np.stack((delta * 0.5 - offset, delta * 0.5 + offset), axis=1).reshape(-1, 7) / DT


def pose(row):
    return Pose(row[:3], row[[6, 3, 4, 5]])


class Arm:
    """Only Pinocchio kinematics and the pose type come from the SAPIEN package."""

    def __init__(self, sim):
        self.sim = sim
        w = sim.world
        self.rig = json.loads((w.folder / "rig.json").read_text())
        self.pose = pose(np.asarray(w.meta["bodies"]["panda_link0"]["pose"]))
        self.qlimits = np.array(self.rig["robot"]["joint_limits"])
        self.table = self.rig["table"]
        self.tip = w.links["panda_hand_tcp"]
        self.tcp = SimpleNamespace(index=0)
        self.read()

    def create_pinocchio_model(self):
        # Newton already compensates gravity on every robot link.
        model = PinocchioModel((self.sim.world.folder / "planner.urdf").read_text(), [0, 0, 0])
        model.set_joint_order(self.rig["joint_order"])
        model.set_link_order([self.rig["tip"]])
        return model

    def read(self):
        state = self.sim.a
        self.qpos = state.joint_q.numpy()[:9]
        self.qvel = state.joint_qd.numpy()[:9]
        self.tcp.entity_pose = pose(state.body_q.numpy()[self.tip])


class Controller(KinematicQueries, PandaMotion, MotionController):
    station = "franka"

    def __init__(self, arm, gripper, output, stop):
        self.gripper = gripper
        self.bind(arm, gripper)
        self.origin = np.array([0, 0, arm.table["height"]])
        self.planner = MotionPlanner(self.arm, self.tcp, self.origin, sample_segment=self.sample_segment)
        self.initialize(output, stop, {"arm": self.wrist}, range(7))

    def approach_ticks(self, curve):
        """Estimate a segment duration from the robot geometry and known table plane."""
        # Probe the normalized path in a private FK buffer. Never inspect the
        # live object state or run collision detection in the planner.
        m, fk = self.model, self.kinematics
        cam, geom = self.camera_body, self.camera_geom
        t = np.linspace(0, 1, 65)
        heights = np.empty((len(t), 3))
        for i, q in enumerate(curve(t * t * (3 - 2 * t))):
            fk.qpos[:7] = q
            mujoco.mj_kinematics(m, fk)
            vertical = fk.xmat[cam, 6:9]
            bottom = fk.xpos[cam, 2] + vertical @ m.geom_pos[geom] - abs(vertical) @ m.geom_size[geom]
            # The sixth link can approach the table even while the TCP rises
            # (e.g. a wrist roll). Bound its descent independently of the camera.
            link_z = fk.xpos[self.link6, 2] + (self.link6_vertices @ fk.xmat[self.link6, 6:9]).min()
            heights[i] = fk.xpos[self.tip_body, 2], bottom, link_z
        heights -= self.origin[2]
        clearance = np.maximum(heights[1:] - [APPROACH_HEIGHT, 0.0, 0.0], 0.0)
        limits = np.array([APPROACH_SPEED, WRIST_APPROACH_SPEED, WRIST_APPROACH_SPEED])
        speed = np.sqrt(limits**2 + 2 * BRAKING_ACCELERATION * clearance)
        seconds = np.max(-np.diff(heights, axis=0) * (len(t) - 1) / speed)
        return int(np.ceil(seconds * PHYSICS_HZ))

    def sample_segment(self, knots, *, retreat=False):
        """Keep waypoint stops, smooth IK knots and bound the sampled joint accelerations."""
        curve = CubicSpline(np.linspace(0, 1, len(knots)), knots, bc_type="natural")
        n = segment_ticks(knots)
        if not retreat:
            n = max(n, self.approach_ticks(curve))
        while n < 89 * PHYSICS_HZ:
            t = np.arange(n + 1) / n
            # Ease acceleration into and out of each stop over four control ticks.
            u = np.convolve(np.pad(t * t * (3 - 2 * t), 4, mode="edge"), np.full(5, 0.2), mode="valid")
            q = curve(u)
            q[-1] = knots[-1]
            v = substep_velocity(q, [-1])
            a = np.diff(v, axis=0, prepend=0.0, append=0.0) / DT
            jerk = np.diff(a, axis=0, prepend=0.0, append=0.0) / DT
            scale = max(
                np.max(abs(v) / (0.99 * JOINT_SPEED)),
                np.sqrt(np.max(abs(a) / (0.95 * ACCELERATION))),
                np.cbrt(np.max(abs(jerk) / JERK)),
            )
            if scale <= 1.0:
                midpoint = q[:-1] + v[::2] * DT
                samples = np.vstack((midpoint, q[1:]))
                lower, upper = self.planner.limits.T
                if np.any(samples < lower) or np.any(samples > upper):
                    raise ValueError("Interpolated path exceeds joint limits. No motion submitted.")
                return q[1:]
            n = max(n + 1, int(np.ceil(n * scale)))
        raise ValueError("Joint acceleration limits require a slower path than the tool timeout allows.")

    def arm_velocity_targets(self, path, ends, current):
        # implicitfast evaluates drive damping at the updated velocity but
        # position error at the start of each 2 ms step. Compensate that lead.
        q = current.copy()
        positions = np.vstack((q[:7], path))
        v = substep_velocity(positions, ends)
        a = np.diff(v, axis=0, prepend=0.0) / DT
        lead = v * DT
        lead[::2] = 0.5 * np.diff(positions, axis=0)
        tau = (
            a * self.armature + v * self.model.dof_damping[:7] - lead * self.model.actuator_gainprm[:14:2, 0]
        )
        dq, ddq = np.zeros(9), np.zeros(9)
        model = self.planner.model
        for i in range(len(v)):
            q[:7] = positions[i // 2]
            if i % 2:
                q[:7] += DT * v[i - 1]
            dq[:7], ddq[:7] = v[i], a[i]
            tau[i] += model.compute_inverse_dynamics(q, dq, ddq)[:7]
        return (v + tau / ARM_DAMPING).reshape(-1, 2, 7)

    def plan_retreat(self, knots):
        path = self.sample_segment(knots, retreat=True)
        return path, self.arm_velocity_targets(path, [len(path)], self.arm.qpos)

    def bind(self, env, gripper):
        if gripper != DEFAULT_GRIPPER or not np.isclose(2 * DT * PHYSICS_HZ, 1):
            raise ValueError("Expected the 80 mm Panda Hand, 250 Hz control and 500 Hz dynamics")
        self.arm, self.tcp = env, env.tcp
        self.sim = env.sim
        self.model = m = self.sim.solver.mj_model
        self.armature = m.dof_armature[:7]
        if not np.allclose(self.armature, ARMATURE) or np.any(m.dof_armature[7:9]):
            raise ValueError("Expected Panda rotor inertia on seven arm joints only")
        if not np.allclose(m.actuator_gainprm[1:14:2, 0], ARM_DAMPING):
            raise ValueError("Unexpected Panda velocity drive gains")
        self.data = self.sim.solver.mj_data
        self.kinematics = mujoco.MjData(m)
        self.tip_body = m.body("panda_panda_hand_tcp").id
        self.link6 = m.body("panda_panda_link6").id
        (shape,) = self.sim.world.meta["bodies"]["panda_link6"]["collision"]
        if not np.allclose(shape["pose"], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]):
            raise ValueError("Expected the sixth link mesh in its link frame")
        with np.load(self.sim.world.folder / "panda_link6.npz") as arrays:
            self.link6_vertices = arrays[shape["vertices"]]
        self.camera_body = m.body("panda_camera_link").id
        (self.camera_geom,) = np.flatnonzero(m.geom_bodyid == self.camera_body)
        if m.geom_type[self.camera_geom] != mujoco.mjtGeom.mjGEOM_BOX or not np.allclose(
            m.geom_quat[self.camera_geom], [1.0, 0.0, 0.0, 0.0]
        ):
            raise ValueError("Expected the wrist camera collision box in its link frame")
        self.wrist = m.body("panda_panda_hand").id
        self.fingers = {
            m.body("panda_" + name).id: name for name in ("panda_leftfinger", "panda_rightfinger")
        }

    def targets(self, fingers, position, velocity):
        sl = slice(7, 9) if fingers else slice(7)
        if position is not None:
            self.target[sl] = position
        if velocity.ndim == 2:
            velocity, self.next_velocity = velocity
        self.sim.qd[sl] = velocity

    def refresh(self):
        self.arm.read()

    def prepare_motion(self, elapsed):
        job = self.job
        if elapsed <= len(job["path"]):
            self.targets(job["tool"] == "gripper", job["path"][elapsed - 1], job["velocity"][elapsed - 1])

    def finish_motion(self, elapsed):
        job = self.job
        if elapsed == len(job["path"]) and job["tool"] != "gripper":
            self.targets(False, None, np.zeros(7))
        if elapsed >= job["ends"][job["index"]]:
            self.waypoint(elapsed)

    def touching(self):
        names = set()
        wrench = np.empty(6)
        for i, pair in enumerate(self.data.contact.geom):
            bodies = self.model.geom_bodyid[pair[pair >= 0]]
            # The stock pads touch on an empty close. Keep their physical
            # contact but report only contact with something outside the hand.
            if len(bodies) == 2 and all(body in self.fingers for body in bodies):
                continue
            for body in bodies:
                if body in self.fingers:
                    mujoco.mj_contactForce(self.model, self.data, i, wrench)
                    if wrench[0] > 0:
                        names.add(self.fingers[body])
        return names


def load(folder):
    return Arm(Dynamics(folder))
