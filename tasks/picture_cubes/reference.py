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
    0: [("+x", -45, 90, "under"), ("+x", -45, 90, None)],
    1: [("-y", -30, -30, None)],
    2: [("+x", -45, -90, "under"), ("+x", -45, -90, None)],
    3: [("+y", -45, -30, "right"), ("-y", 45, 30, None)],
    4: [("+y", -60, 30, None)],
    5: [("+x", 45, 60, None)],
    6: [("+x", -60, 90, None)],
    7: [("-y", 60, 90, None)],
    8: [("+x", -60, -90, None)],
}
JAWS = {"left": -1, "right": 1}  # which way the wrist faces for the wall
ORDER = [7, 8, 6, 4, 3, 5, 1, 2, 0]  # middle cube of each row first, arms in turn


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
    for lift in (HOVER, 36, 22, 10, 0):  # joint paths bow, so the way down is cut into short pieces
        yield grasp(p, a, h, FREE, lift, SHY + 25 + 0.3 * lift)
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
    h = tool((0, JAWS[side(k)], 0), (0, 0, -1))
    yield from [grasp(p, q, h, FREE, lift=v) for v in (90, 55, 25)]
    yield from [grasp(p, q, h, FREE)] * 2
    yield from [grasp(p, q, h, GRIP)] * 2
    yield grasp(p, q, h, GRIP, lift=100)


def place(k):
    p, q = g.goal_pose(k)
    out = np.array([k % 3 - 1, 0, 0])
    p = p - out * PRESS
    h = tool((0, JAWS[side(k)], 0), (0, 0, -1))
    high = 60 if k > 2 else 34  # the third row is close to the top of the arms' reach
    # Settle above the wall, come down in short pieces outside the neighbour and slide in.
    yield from [grasp(p + 10 * out, q, h, GRIP, lift=high)] * 3
    for aside, lift, n in ((9, 0.6 * high, 1), (7, 12, 1), (5, 5, 2), (3, 0.8, 2)):
        yield from [grasp(p + aside * out, q, h, GRIP, lift=lift)] * n
    yield from [grasp(p, q, h, GRIP, lift=0.4)] * 3
    yield from [grasp(p, q, h, FREE, lift=0.4)] * 2
    yield grasp(p, q, h, FREE, lift=high)


def wait(n):
    yield from [None] * n


# While one arm works close to the middle, the other one stays on the outside.
TURNS = {
    "left": [(3, 0), (3, 1), (0, 0), (0, 1), (1, 0), (6, 0), (7, 0)],
    "right": [(2, 0), (2, 1), (5, 0), (4, 0), (8, 0)],
}


def phases():
    for i in range(7):
        yield {s: [(tip, *t[i])] if i < len(t) else ["home"] for s, t in TURNS.items()}
    first, *rest = ORDER
    yield {side(first): [(pick, first), (place, first)], side(rest[0]): [(pick, rest[0])]}
    for now, after in zip(rest, [*rest[1:], None], strict=True):
        # The arm that has just finished leaves for its next cube while the other one comes in.
        jobs = {side(now): [(wait, 2), (place, now)]}
        other = "right" if side(now) == "left" else "left"
        jobs[other] = ["home"] if after is None else [(pick, after)]
        yield jobs
    yield {"left": ["home"], "right": ["home"]}


def steps(jobs):
    for job in jobs:
        if job == "home":
            yield job
        else:
            yield from job[0](*job[1:])


def actions():
    duo = Duo()
    for jobs in phases():
        a, b = list(steps(jobs["left"])), list(steps(jobs["right"]))
        for i in range(max(len(a), len(b))):
            now = {s: row[i] for s, row in (("left", a), ("right", b)) if i < len(row)}
            duo.to(**{s: step for s, step in now.items() if step is not None})
        yield duo.flush()
