"""Synchronous joint paths from the stock station's downward YAM IK."""

import numpy as np
from simple_rua_envs import yam


def move(left, right):
    def path(xbase, points):
        result = []
        for (x, y), z, yaw, gap in points:
            joints = yam.solve((xbase, -0.3, 0.0025), x / 1000, y / 1000, z / 1000, yaw=yaw)
            result.append([*joints, gap / 93.9])
        return result

    lq, rq = path(-0.305, left), path(0.305, right)
    if len(rq) == 1:
        rq *= len(lq)
    return dict(tool="move_j", points=[a + b for a, b in zip(lq, rq, strict=True)])


def roll(x, y, direction, high, thickness, along=0):
    """Straddle the part, catch the upper edge with one pad and let it tip."""
    a = np.deg2rad(direction)
    axis = np.array([np.cos(a), np.sin(a)])
    first = [x, y] + (45 - thickness / 2) * axis + along * np.array([-axis[1], axis[0]])
    sweep = [
        (-20, 165),
        (-20, high + 20),
        (-20, high + 3),
        (-8, high + 3),
        (3, high + 3),
        (13, high + 3),
        (24, high + 3),
        (38, high + 3),
        (45, high + 22),
        (45, 165),
    ]
    return [(first + d * axis, z, (direction + 90) % 180 - 90, 90) for d, z in sweep]


def pack(start, end, width):
    """Pinch across the long flats. Keep the two wrists apart at the back rim."""
    x, y, a = start
    u, v, b = end
    grip = width - 6
    seat = 73 if v > 0 else 68
    return [
        *[((x, y), z, a, 85) for z in (128, 60, 33, 18, 14.4)],
        *[((x, y), z, a, grip) for z in (14.4, 57, 115)],
        (((x + u) / 2, (y + v) / 2), 127, (a + b) / 2, grip),
        *[((u, v), z, b, grip) for z in (105, 73, seat + 1, seat, seat)],
        *[((u, v), z, b, width + 9) for z in (seat, 75, 145)],
    ]


def slide(out):
    """Drive both thumb pieces equally so the drawer remains centred."""
    def sweep(side):
        start, end = (114, 149) if out else (149, 114)
        mid = (start + end) / 2
        approach = [(start, 145, 32)] if out else [(start, z, 44) for z in (145, 119, 99, 86)]
        return [
            ((side * x, -45), z, 0, gap)
            for x, z, gap in [
                *approach, (start, 85, 32), (start, 59, 32), (start, 59, 11),
                (mid, 59, 11), (end, 59, 11), (end, 59, 11),
                (end, 59, 32), (end, 85, 32), (end, 150, 32)
            ]
        ]
    return move(sweep(-1), sweep(1))


def actions():
    yield slide(True)
    yield move(roll(-272, 48, 113, 40, 20), roll(277, 88, -122, 46, 22))
    yield move(pack((-310, 64.5, -67), (-103, 6, -90), 40), pack((282.5, 44.5, 58), (99, 6, 90), 46))
    # The square stands on its stock. Push on the thin blade, then grip the stock.
    yield move(roll(-352, -89, -20, 110, 4, 27), roll(329, -126, 114, 66, 26))
    yield move(pack((-328, -106, -20), (-118, -74, 1.1), 32), pack((310, -84, 24), (95, -70, 0), 68))
    yield slide(False)
    push = [
        (-190, 123),
        (-190, 53),
        (-190, 32),
        (-182, 31),
        *((y, 31) for y in range(-168, 14, 16)),
        (9, 31),
        (7, 31),
        (-23, 36),
        (-54, 90),
        (-54, 135),
    ]
    yield move([((-10, y), z, -90, 5) for y, z in push], [((239, -34), 158, 0, 46)])
    yield move([((-165, -32), 185, -48, 54)], [((258, 8), 185, 0, 54)])
    yield move([((-250, 21), 184, -15, 74)], [((280, 20), 189, 0, 74)])
    yield dict(tool="move_j", points=[yam.joint_pos(yam.HOME)])
