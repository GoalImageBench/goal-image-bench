"""Public YAM joint motions. One hand steadies the saddle as the other closes the frame."""

from functools import lru_cache

import numpy as np
from scipy.spatial.transform import Rotation
from simple_rua_envs import yam
from timbers import CY, START

BASES = ((-0.305, -0.300, 0.0025), (0.305, -0.300, 0.0025))
L, R = 0, 1


@lru_cache(maxsize=None)
def joints(arm, x, y, z, yaw, lean):
    rot = Rotation.from_euler("YZX", [lean, yaw, 180], degrees=True)
    try:
        return yam.solve(BASES[arm], x / 1000, y / 1000, z / 1000, quat_wxyz=rot.as_quat(scalar_first=True))
    except ValueError as exc:
        raise ValueError((arm, x, y, z, yaw, lean)) from exc


class Plan:
    def __init__(self):
        self.q = np.array(yam.joint_pos(yam.HOME)).reshape(2, 7)
        self.commands = []

    def move(self, arm, *poses):
        points = []
        for x, y, z, yaw, lean, gap in poses:
            self.q[arm, :6] = joints(arm, x, y, z, yaw, lean)
            self.q[arm, 6] = gap / (1000 * yam.OPEN)
            points.append(self.q.flatten().tolist())
        self.commands.append(dict(tool="move_j", points=points))

    def upright(self, arm, name, at):
        x, y, _ = START[name]

        def p(py, z, gap=52):
            return (x - (4 if name == "back" and py < 0 and z < 168 else 0), py, z, 0, 0, gap)

        if name == "front":
            self.move(arm, p(y, 193), p(y, 166), p(y, 141))
        else:
            self.move(arm, p(-53, 181, 68), p(-43, 152, 68), p(-15, 150, 68), p(y, 141))
        self.move(arm, p(y, 141, 22))
        self.move(arm, p(y, 147, 22), p((y + at) / 2, 147, 22), p(at, 147, 22), p(at, 142, 22))
        self.move(arm, p(at, 142))
        self.move(arm, p(at, 164, 62), p(at, 179, 62), (x, at, 193, 0, 19 * (2 * arm - 1), 62))

    def pick_beam(self, arm):
        # Outward lean leaves the other wrist room to work between the posts.
        sign = arm * 2 - 1
        x, y, _ = START["saddle" if arm == L else "key"]
        start = x + sign * 65

        def beam(px, pz, gap=19):
            return (px, y + (4 if arm == L else 2), pz, 90 * sign, 34 * sign, gap)

        self.move(arm, *(beam(start, z, 77) for z in (145, 91, 55, 25)))
        self.move(arm, beam(start, 25, 10))
        if arm == L:
            self.move(L, beam(start, 48), beam(start, 78))
            self.move(L, *(beam(-u, 78) for u in (224, 202, 180, 158, 136, 114, 94, 78, 60)))
        else:
            self.move(R, beam(start, 48), beam(start, 80), beam(start, 108))
            self.move(R, *(beam(px, 108) for px in (226, 207, 193, 184, 178)))
            # Feed in short strokes. Raise the wrist slightly to clear the far shoulder.
            for high in range(178, 58, -20):
                self.move(R, *(beam(px, 108 if px > 133 else 110) for px in range(high - 5, high - 21, -5)))

    def release(self, arm, z):
        sign = arm * 2 - 1

        def p(x, h):
            return (x * sign, CY, h, 90 * sign, 34 * sign, 54)

        self.move(arm, p(60, z + 4))
        self.move(arm, p(60, z + 36), p(94, z + 60), p(188, 156))

    def side(self, arm, name):
        x, y, _ = START[name]
        sign = arm * 2 - 1
        at = sign * 19

        def p(px, py, pz, gap=16):
            return (px, py - 76, pz, 0, 0, gap)

        self.move(arm, p(x, y, 145, 75), p(x, y, 82, 75), p(x, y, 48, 75), p(x, y, 26, 75))
        self.move(arm, p(x, y, 26))
        self.move(arm, p(x, y, 53), p(x, y, 84), p(x, y, 113))
        self.move(arm, *(p(x, ty, 113) for ty in (81, 56, 31, 6, -19, -40, CY - 2)))
        self.move(arm, *(p(sign * tx, CY - 2, 113) for tx in (132, 110, 88, 66, 44, 32, 19)))
        # Release the second rib higher so the inner finger clears its neighbour.
        h = 88 if arm == L else 115
        self.move(arm, p(at, CY - 2, h))
        self.move(arm, p(at, CY - 2, h, 47))
        self.move(arm, p(at, CY - 2, 148, 61), p(at, CY - 2, 187, 61), p(185 * sign, CY, 180, 61))


def actions():
    plan = Plan()
    plan.pick_beam(L)
    plan.upright(R, "front", CY - 24)
    plan.upright(R, "back", CY + 20)
    plan.move(R, (105, 14, 184, 0, 15, 58), (220, 10, 165, 0, 0, 58))
    plan.release(L, 74)
    plan.side(L, "left")
    plan.side(R, "right")
    plan.pick_beam(R)
    plan.release(R, 106)
    plan.commands[0]["delay_s"] = 0.5  # Allow all six sticks to settle on the table.
    return plan.commands
