"""Inverse kinematics and synchronized waypoints for the stock dual YAM station. Millimetres and degrees."""

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
from yam_arena import ik

HOME = [0.0, 1.0, 1.0, -0.6, 0.0, 0.0]
FRAME = R.from_euler("z", 90, degrees=True)
BASE = {"left": (-305.0, -300.0, 2.5), "right": (305.0, -300.0, 2.5)}
OPEN = 93.9


def down(yaw=0.0, pitch=0.0, roll=0.0):
    """Approach axis down. Jaws close along the table direction `yaw` (0 = x). Pitch tilts about that
    closing axis, roll tilts about the horizontal axis perpendicular to it."""
    return R.from_euler("z", yaw, degrees=True) * R.from_euler("yx", [roll, 180 + pitch], degrees=True)


def solve(side, xyz, rot, near, base=None):
    b = np.asarray(base if base is not None else BASE[side])
    p = FRAME.inv().apply((np.asarray(xyz, float) - b) / 1000)
    r = FRAME.inv() * rot

    def err(q):
        x, m = ik.tcp_pose(q)
        return np.r_[x - p, 0.2 * (r * R.from_matrix(m).inv()).as_rotvec()]

    s = 1 if side == "left" else -1
    seeds = [near, [-s * 0.6, 1.8, 1.6, -1.1, 0, 0], [-s * 0.6, 1.8, 1.6, -1.1, 0, 1.4], [-s * 0.6, 1.8, 1.6, -1.1, 0, -1.4]]
    best = None
    for q0 in seeds:
        q0 = np.clip(q0, ik.LOWER + 1e-6, ik.UPPER - 1e-6)
        sol = least_squares(err, q0, bounds=(ik.LOWER, ik.UPPER), gtol=1e-12, xtol=1e-12)
        if np.linalg.norm(sol.fun) < 2e-5:
            cost = np.abs(sol.x - near).max()
            if best is None or cost < best[0]:
                best = (cost, sol.x)
            if cost < 1.2:
                break
    if best is None:
        raise ValueError(f"{side} cannot reach {np.round(xyz, 1)} {rot.as_matrix().round(2).tolist()}")
    return best[1]


STIFF = np.array([80.0, 80.0, 80.0, 10.0, 10.0, 10.0])  # joint drives, Nm/rad


def carry(q, kg, arm=(0.0, 0.0, 0.0)):
    """Joint offset that holds a payload up against the soft drives. `arm` is its offset in the TCP frame, mm."""
    def point(v):
        x, m = ik.tcp_pose(v)
        return (x + m @ (np.asarray(arm) / 1000))[2]

    grad = np.array([(point(q + d) - point(q - d)) / 2e-5 for d in 1e-5 * np.eye(6)])
    return np.clip(q + grad * kg * 9.81 / STIFF, ik.LOWER, ik.UPPER)


class Duo:
    """Accumulate synchronized waypoints. An arm that is not mentioned holds still."""

    def __init__(self, bases=None):
        self.q = {"left": np.array(HOME), "right": np.array(HOME)}
        self.gap = {"left": OPEN, "right": OPEN}
        self.load = {"left": (0.0, (0, 0, 0)), "right": (0.0, (0, 0, 0))}
        self.points = []
        self.base = bases or BASE

    def row(self):
        out = []
        for s in ("left", "right"):
            q = carry(self.q[s], *self.load[s]) if self.load[s][0] else self.q[s]
            out += [float(v) for v in q] + [float(min(1.0, max(0.0, self.gap[s] / OPEN)))]
        return out

    def to(self, **arms):
        """left=(xyz, rot, gap) or left=gap or left='home'"""
        for side, cmd in arms.items():
            if cmd == "home":
                self.q[side], self.gap[side] = np.array(HOME), OPEN
            elif np.isscalar(cmd):
                self.gap[side] = cmd
            else:
                xyz, rot, gap = cmd
                self.q[side] = solve(side, xyz, rot, self.q[side], self.base[side])
                if gap is not None:
                    self.gap[side] = gap
        self.points.append(self.row())
        return self

    def hold(self, n=1):
        for _ in range(n):
            self.points.append(self.row())
        return self

    def flush(self):
        pts, self.points = self.points, []
        return dict(tool="move_j", points=pts)
