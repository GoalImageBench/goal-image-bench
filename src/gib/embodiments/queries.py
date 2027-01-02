"""Build the same fixed, public robot model for MCP queries and the offline sandbox."""

from functools import cached_property
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
from yam_arena.urdf import forward_kinematics, parse_joints, rpy_matrix

from gib import kinematics
from gib.embodiments import resolve


def parameters(robot):
    cameras = {}
    for name, mount in robot["wrist_cameras"].items():
        offset = np.subtract(mount["pos"], robot["tcp_offset_m"])
        rotation = Rotation.from_quat(mount["rot_xyzw"]).as_matrix() * [1, -1, -1]
        cameras[None if name == "wrist" else name] = (offset.tolist(), rotation.tolist())

    if robot["robot"] == "Panda":
        from simple_rua_envs.panda.robot import HOME

        from gib.stations.camera import ASSETS

        urdf = ASSETS / "panda.urdf"
        names = [f"panda_joint{i}" for i in range(1, 8)]
        base = robot["arm_base"]
        r = Rotation.from_quat(base["quat_wxyz"], scalar_first=True)
        bases = {None: (base["xyz_m"], r.as_matrix().tolist())}
        tip = forward_kinematics(urdf, {}, root="panda_link7")["panda_hand_tcp"]
        home = HOME[:7].tolist()
        workspace = [robot["workspace"][k] for k in "xyz"]
    elif robot["robot"] == "Dual I2RT YAM":
        from simple_rua_envs.yam import FORWARD
        from yam_arena import YAM_URDF
        from yam_arena.constants import ARM_JOINTS, READY

        urdf, names, home = YAM_URDF, ARM_JOINTS, READY
        bases = {side: (xyz, FORWARD.as_matrix().tolist()) for side, xyz in robot["bases"].items()}
        tip = np.eye(4)
        tip[:3, 3] = robot["tcp_offset_m"]
        workspace = None
    else:
        raise ValueError("Unknown robot kinematics")
    joints = parse_joints(urdf)
    chain = [
        (j.xyz.tolist(), rpy_matrix(j.rpy).tolist(), j.axis.tolist())
        for j in (joints[name] for name in names)
    ]
    return dict(
        chain=chain,
        tip=(tip[:3, 3].tolist(), tip[:3, :3].tolist()),
        home=home,
        limits=robot["joint_limits"],
        bases=bases,
        cameras=cameras,
        workspace=workspace,
    )


def sandbox_module(robot):
    source = Path(kinematics.__file__).read_text()
    return (
        source
        + f"""
_robot = Kinematics(**{parameters(robot)!r})
fk = _robot.fk
ik = _robot.ik
wrist_camera_pose = _robot.wrist_camera_pose
"""
    )


class KinematicQueries:
    @cached_property
    def solver(self):
        robot = resolve(self.station).describe(self.sim.world)
        return kinematics.Kinematics(**parameters(robot))

    def solve_fk_batch(self, joints, arm=None):
        poses = self.solver.fk(joints, arm)
        valid = ((joints >= self.solver.lower) & (joints <= self.solver.upper)).all(axis=1)
        return dict(
            results=[
                dict(xyz=p[:3].tolist(), quat_wxyz=p[3:].tolist(), within_limits=bool(ok))
                for p, ok in zip(poses, valid, strict=True)
            ]
        )

    def solve_fk(self, joints, arm=None):
        return self.solve_fk_batch([joints], arm)["results"][0]

    def solve_ik_batch(self, poses, arm=None, seed=None):
        results = [None] * len(poses)
        seeds = None if seed is None else np.broadcast_to(seed, (len(poses), len(self.solver.home)))
        # MCP can mix yaw and quaternion rows. Solve each shape together, preserving input order.
        for width in (4, 7):
            rows = [i for i, p in enumerate(poses) if len(p) == width]
            if not rows:
                continue
            q, ok, dp, dr = self.solver.ik(
                [poses[i] for i in rows], arm, None if seeds is None else seeds[rows], return_info=True
            )
            for j, i in enumerate(rows):
                row = dict(success=bool(ok[j]))
                if np.isfinite(dp[j]):
                    row.update(position_error_m=float(dp[j]), rotation_error_rad=float(dr[j]))
                if ok[j]:
                    row["joints"] = q[j].tolist()
                else:
                    row["error"] = (
                        "No IK solution" if np.isfinite(dp[j]) else "Check pose, reach and joint seed"
                    )
                results[i] = row
        return dict(results=results)

    def solve_ik(self, x, y, z, yaw=None, quat_wxyz=None, arm=None, seed=None):
        if (yaw is None) == (quat_wxyz is None):
            raise ValueError("Provide either yaw or quat_wxyz")
        pose = [x, y, z, yaw] if yaw is not None else [x, y, z, *quat_wxyz]
        result = self.solve_ik_batch([pose], arm, seed)["results"][0]
        if not result["success"]:
            raise ValueError(result["error"])
        return dict(joints=result["joints"], **({"arm": arm} if arm else {}))
