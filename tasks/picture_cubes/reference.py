"""Tip every cube upright with a slanted grasp, then stack the wall from above. Public move_j actions only."""

import layout as g
import numpy as np
from arms import Duo, R

GRIP, FREE = 38.0, 80.0
AXES = {"+x": (1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0)}
PRESS = 1.5  # outer columns slide this far past their slot to close the gap
HOVER = 50.0  # travel height between jobs
SHY = 8.0  # slanted fingers stop this far short of the cube centre, clear of the table

# Cube: list of tips. Closing axis in the cube frame, approach angle about it, new yaw and new tip.
TIPS = {
    0: [("-y", 30, 30, None)],
    1: [("+y", 60, -30, None)],
    2: [("+x", 300, -90, None)],
    3: [("+x", 330, 90, None)],
    4: [("+x", 315, 90, "under"), ("+x", 330, -90, None)],
    5: [("+x", 45, 30, None)],
}
JAWS = {0: -1, 1: -1, 2: 1, 3: -1, 4: 1, 5: 1}  # which way the wrist faces for the wall


def side(k):
    return "left" if g.START[k][0][0] < 0 else "right"


def tool(closing, approach):
    c, a = np.array(closing, float), np.array(approach, float)
    return R.from_matrix(np.column_stack((c, np.cross(a, c), a)))


def pose(k, n):
    """Cube pose after its first n tips."""
    p, q = g.start_pose(k)
    if n:
        _, _, yaw, tip = TIPS[k][n - 1]
        q = R.from_euler("z", yaw, degrees=True) * (g.rolled(tip) if tip else R.identity())
    return p, q


def grasp(p, q, t, gap, lift=0.0, back=0.0):
    w = q * t
    return np.asarray(p) + [0, 0, lift] - back * w.apply([0, 0, 1]), w, gap


def tip(k, n=0):
    (p, a), (_, b) = pose(k, n), pose(k, n + 1)
    name, angle, _, _ = TIPS[k][n]
    c, up, t = np.array(AXES[name], float), a.inv().apply([0, 0, 1]), np.radians(angle)
    h = tool(c, -np.cos(t) * up + np.sin(t) * np.cross(c, up))
    for back, lift in ((SHY + 40, HOVER), (SHY + 60, 0), (SHY + 25, 0)):
        yield grasp(p, a, h, FREE, lift, back)
    for gap in (FREE, GRIP):
        yield from [grasp(p, a, h, gap, back=SHY)] * 2
    yield grasp(p, a, h, GRIP, lift=60, back=SHY)
    yield grasp(p, b, h, GRIP, lift=60, back=SHY)
    yield grasp(p, b, h, GRIP, lift=8, back=SHY)
    yield from [grasp(p, b, h, GRIP, lift=0.5, back=SHY)] * 3
    yield from [grasp(p, b, h, FREE, lift=0.5, back=SHY)] * 2
    for back, lift in ((SHY + 25, 0), (SHY + 60, 0), (SHY + 40, HOVER)):
        yield grasp(p, b, h, FREE, lift, back)


def pick(k):
    p, q = pose(k, len(TIPS[k]))
    h = tool((0, JAWS[k], 0), (0, 0, -1))
    yield grasp(p, q, h, FREE, lift=90)
    yield from [grasp(p, q, h, FREE)] * 2
    yield from [grasp(p, q, h, GRIP)] * 2
    yield grasp(p, q, h, GRIP, lift=100)


def place(k):
    p, q = g.goal_pose(k)
    out = np.array([k % 3 - 1, 0, 0])
    p = p - out * PRESS
    h = tool((0, JAWS[k], 0), (0, 0, -1))
    # Settle above the wall, come down slightly outside the neighbour and slide in.
    yield from [grasp(p + 3 * out, q, h, GRIP, lift=60)] * 3
    yield from [grasp(p + 3 * out, q, h, GRIP, lift=6)] * 2
    yield from [grasp(p + 3 * out, q, h, GRIP, lift=0.8)] * 2
    yield from [grasp(p, q, h, GRIP, lift=0.4)] * 3
    yield from [grasp(p, q, h, FREE, lift=0.4)] * 2
    yield grasp(p, q, h, FREE, lift=70)


def wait(n):
    yield from [None] * n


PHASES = [
    ([(tip, 3)], [(tip, 4, 0)]),
    ([(tip, 0)], [(tip, 4, 1)]),
    (["home", (tip, 1)], [(tip, 5)]),
    ([(pick, 3)], [(pick, 4), (place, 4)]),
    ([(wait, 2), (place, 3)], [(tip, 2)]),
    ([(pick, 1)], [(pick, 5), (place, 5)]),
    ([(wait, 2), (place, 1)], [(pick, 2)]),
    ([(pick, 0), (place, 0)], []),
    (["home"], [(wait, 1), (place, 2), "home"]),
]


def steps(jobs):
    for job in jobs:
        if job == "home":
            yield job
        else:
            yield from job[0](*job[1:])


def actions():
    duo = Duo()
    for left, right in PHASES:
        a, b = list(steps(left)), list(steps(right))
        for i in range(max(len(a), len(b))):
            now = {s: row[i] for s, row in (("left", a), ("right", b)) if i < len(row)}
            duo.to(**{s: step for s, step in now.items() if step is not None})
        yield duo.flush()
