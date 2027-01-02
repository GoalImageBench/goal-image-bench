"""Offline kinematics in table coordinates. This module also runs inside the agent sandbox."""

import numpy as np
from scipy.spatial.transform import Rotation


def _rows(values, *widths):
    a = np.asarray(values, dtype=float)
    if a.ndim not in (1, 2) or not a.size or a.shape[-1] not in widths or not np.isfinite(a).all():
        raise ValueError(f"Expected one finite vector or a batch with width in {widths}")
    return np.atleast_2d(a), a.ndim == 1


def _apply(r, v):
    return (r @ v[..., None])[..., 0]


class Kinematics:
    """Only robot dimensions and calibration. No simulator or live robot state."""

    def __init__(self, chain, tip, home, limits, bases, cameras, workspace):
        self.offsets, self.rotations, self.axes = map(np.asarray, zip(*chain))
        self.tip_pos, self.tip_rot = map(np.asarray, tip)
        self.home = np.asarray(home)
        self.lower, self.upper = np.asarray(limits).T
        self.bases = {k: tuple(map(np.asarray, v)) for k, v in bases.items()}
        self.cameras = {k: tuple(map(np.asarray, v)) for k, v in cameras.items()}
        self.workspace = workspace

    def _key(self, arm):
        if arm not in self.bases:
            raise ValueError("Omit arm for Franka" if None in self.bases else "Select arm='left' or 'right'")
        return arm

    def _forward(self, q, arm, *, jacobian=False):
        p, r = self.bases[self._key(arm)]
        angles = (np.remainder(q, 2 * np.pi)[..., None] * self.axes).reshape(-1, 3)
        turns = Rotation.from_rotvec(angles).as_matrix().reshape(*q.shape, 3, 3)
        origins, axes = [], []
        for i, axis in enumerate(self.axes):
            p = p + _apply(r, self.offsets[i])
            r = r @ self.rotations[i]
            if jacobian:
                origins.append(np.broadcast_to(p, (len(q), 3)))
                axes.append(np.broadcast_to(r @ axis, (len(q), 3)))
            r = r @ turns[:, i]
        p = p + _apply(r, self.tip_pos)
        r = r @ self.tip_rot
        if not jacobian:
            return p, r
        axes = np.stack(axes, axis=1)
        linear = np.cross(axes, p[:, None] - np.stack(origins, axis=1))
        return p, r, np.concatenate((linear, axes), axis=2).transpose(0, 2, 1)

    def fk(self, joints, arm=None):
        """One arm's angles in radians, excluding gripper. Return [x,y,z,qw,qx,qy,qz] or N such rows."""
        q, single = _rows(joints, len(self.home))
        p, r = self._forward(q, arm)
        poses = np.column_stack((p, Rotation.from_matrix(r).as_quat(scalar_first=True)))
        return poses[0] if single else poses

    def wrist_camera_pose(self, joints, arm=None):
        """Return C, R in table coordinates. Columns of R point right, down and forward."""
        q, single = _rows(joints, len(self.home))
        p, r = self._forward(q, arm)
        offset, rotation = self.cameras[arm]
        c, r = p + _apply(r, offset), r @ rotation
        return (c[0], r[0]) if single else (c, r)

    def _solve(self, positions, rotations, q, arm):
        # Damped least squares with the geometric Jacobian, in the table frame.
        # Converged rows stop independently, so batch composition cannot change a solution.
        active = np.arange(len(q))
        dp, dr = np.empty(len(q)), np.empty(len(q))
        for iteration in range(61):
            p, r, jac = self._forward(q[active], arm, jacobian=True)
            delta = positions[active] - p
            angle = Rotation.from_matrix(rotations[active] @ r.transpose(0, 2, 1)).as_rotvec()
            dp[active] = np.linalg.norm(delta, axis=1)
            dr[active] = np.linalg.norm(angle, axis=1)
            more = (dp[active] > 1e-5) | (dr[active] > 1e-5)
            if not more.any() or iteration == 60:
                break
            active = active[more]
            jac = jac[more]
            jac[:, 3:] *= 0.3
            error = np.column_stack((delta[more], 0.3 * angle[more]))
            jt = jac.transpose(0, 2, 1)
            step = jt @ np.linalg.solve(jac @ jt + 0.01**2 * np.eye(6), error[..., None])
            step = step[..., 0]
            step /= np.maximum(1, np.abs(step).max(axis=1, keepdims=True) / 0.5)
            q[active] = np.clip(q[active] + step, self.lower, self.upper)
        return q, dp, dr

    def ik(self, poses, arm=None, seed=None, *, return_info=False):
        """Solve one or N rows [x,y,z,yaw_deg] or [x,y,z,qw,qx,qy,qz]. No collision checks.

        seed is one joint vector or one per target. Unsolved rows are NaN.
        Set return_info=True for (joints, success, position_error_m, rotation_error_rad).
        """
        target, single = _rows(poses, 4, 7)
        base, _ = self.bases[self._key(arm)]
        xyz = target[:, :3]
        # Reject invalid rows before calling Rotation or doing numerical updates.
        reach = np.linalg.norm(self.offsets, axis=1).sum() + np.linalg.norm(self.tip_pos)
        valid = (np.abs(xyz - base) <= reach + 0.0003).all(axis=1)
        if self.workspace is not None:
            lo, hi = np.asarray(self.workspace).T
            valid &= ((xyz >= lo) & (xyz <= hi)).all(axis=1)
        if target.shape[1] == 4:
            yaw = np.deg2rad(target[:, 3])
            if self.workspace is not None:
                valid &= np.abs(target[:, 3]) <= 180
            zero = np.zeros(len(yaw))
            quat = np.column_stack((zero, np.cos(yaw / 2), np.sin(yaw / 2), zero))
        else:
            quat = target[:, 3:]
            valid &= np.isclose(np.linalg.norm(quat, axis=1), 1, atol=1e-3)

        initial = self.home if seed is None else _rows(seed, len(self.home))[0]
        q = np.broadcast_to(initial, (len(target), len(self.home))).copy()
        if seed is not None:
            valid &= ((q >= self.lower - 1e-6) & (q <= self.upper + 1e-6)).all(axis=1)
        dp, dr = np.full(len(q), np.nan), np.full(len(q), np.nan)
        if valid.any():
            r = Rotation.from_quat(quat[valid], scalar_first=True).as_matrix()
            if seed is None and self.workspace is not None:
                # Franka has a redundant joint. Aim the base at the target and align the wrist.
                q[valid, 0] = np.arctan2(xyz[valid, 0] - base[0], base[1] - xyz[valid, 1])
                heading = np.arctan2(r[:, 1, 0], r[:, 0, 0])
                q[valid, 6] = (q[valid, 0] - np.pi / 4 - heading + np.pi) % (2 * np.pi) - np.pi
            q[valid], dp[valid], dr[valid] = self._solve(
                xyz[valid], r, np.clip(q[valid], self.lower, self.upper), arm
            )
        ok = (dp <= 0.0003) & (dr <= 0.001)
        q[~ok] = np.nan
        if single:
            q, ok, dp, dr = q[0], ok[0], dp[0], dr[0]
        return (q, ok, dp, dr) if return_info else q
