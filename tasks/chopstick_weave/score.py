"""Grade the two woven rings by who carries whom. The whole assembly may stand anywhere on the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.01  # N, all contacts of a pair of parts together
HALF = 112.5  # mm, half the length of a chopstick
REACH = 8.0  # mm, width of a chopstick. A tip can lie on another one although their axes just miss each other
N = 4
LEVEL = 15.0  # degrees
WEIGHTS = dict(ends=4, lower=4, square=10, upper=4, closed=28, bowl=20, pair=15, cup=15)
LOWER, UPPER = [f"stick{i}" for i in range(N)], [f"stick{i}" for i in range(N, 2 * N)]
CUPS, PAIR = [f"cup{i}" for i in range(N)], ["pair0", "pair1"]


def turned(pose, v):
    return Rotation.from_quat(pose[3:]).apply(v)


def tilt(pose, axis=(0, 0, 1)):
    """Angle between a local axis and the world vertical, in degrees."""
    return float(np.degrees(np.arccos(np.clip(turned(pose, axis)[2], -1, 1))))


def ends(pose):
    r, c = turned(pose, [1, 0, 0]), np.array(pose[:3]) * 1000
    return c - HALF * r, c + HALF * r  # inner tip, banded end


def rise(upper, lower, side):
    """How far the axis of one chopstick passes above the other where they cross in plan. None when they miss each
    other by more than a width, or when the lower one does not point outwards to the given side: 1 left, -1 right of
    the upper one."""
    (a, b), (c, d) = ends(upper), ends(lower)
    u, v = (b - a)[:2], (d - c)[:2]
    if side * (u[0] * v[1] - u[1] * v[0]) < 1e-6 * np.linalg.norm(u) * np.linalg.norm(v):
        return None
    s, t = np.linalg.solve(np.column_stack((u, -v)), (c - a)[:2])
    m = REACH / (2 * HALF)
    if not (-m <= s <= 1 + m and -m <= t <= 1 + m):
        return None
    return (a + s * (b - a))[2] - (c + t * (d - c))[2]


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    seen, busy = Counter(), set()
    for f in rows:
        load = Counter()
        for c in f["contacts"]:
            load[frozenset(c["bodies"])] += c["normal_N"]
        for pair, newton in load.items():
            if newton >= FORCE:
                seen[pair] += 1
                if any(k.startswith(("left_", "right_")) for k in pair):
                    busy |= pair
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in end:
        dot = abs(float(np.dot(end[k][3:], begin[k][3:])))
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or dot < 0.9998:
            busy.add(k)

    def touches(a, b):
        return seen[frozenset((a, b))] > 0

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    def free(*names):
        return not busy.intersection(names)

    def stands(cup):
        return tilt(end[cup]) < 3 and abs(end[cup][2]) < 0.003 and free(cup)

    def clear(name, *others):
        return not any(touches(name, k) for k in others)

    def lies(k, below, side):
        """Chopstick k rests on another one, with the right one on top and turned the right way."""
        high = rise(end[k], end[below], side)
        return bool(high is not None and high > 4 and bears(k, below) and free(k, below))

    own = {}  # the cup under the banded end of each lower chopstick
    for k in LOWER:
        tip = ends(end[k])[1][:2]
        near = [c for c in CUPS if bears(k, c) and np.linalg.norm(tip - np.array(end[c][:2]) * 1000) < 35]
        if len(near) == 1 and stands(near[0]) and free(k) and clear(k, "world"):
            own[k] = near[0]
    shared = Counter(own.values())
    own = {k: c for k, c in own.items() if shared[c] == 1}
    lower = [k in own and lies(k, LOWER[(i + 1) % N], 1) for i, k in enumerate(LOWER)]
    square = all(lower)
    # Each upper chopstick rests on its own lower one and on the next upper one, and on nothing else.
    upper = []
    for i, k in enumerate(UPPER):
        others = [x for x in LOWER if x != LOWER[i]] + [UPPER[(i + 2) % N]]
        upper.append(
            square and lies(k, LOWER[i], -1) and lies(k, UPPER[i - 1], -1) and clear(k, "world", *CUPS, *PAIR, "sake", *others)
        )
    closed = all(upper)
    bowl = (
        closed
        and free("bowl")
        and tilt(end["bowl"]) < LEVEL
        and sum(bears("bowl", k) for k in UPPER) >= 2
        and clear("bowl", "world", *CUPS, *LOWER)
    )
    laid = [
        bowl
        and free(k)
        and bears(k, "bowl")
        and abs(tilt(end[k], (1, 0, 0)) - 90) < LEVEL
        and clear(k, "world", *CUPS, *LOWER, *UPPER)
        for k in PAIR
    ]
    a, b = (turned(end[k], [1, 0, 0]) for k in PAIR)
    side_by_side = bool(all(laid) and abs(a @ b) > np.cos(np.radians(20)))
    cup = (
        side_by_side
        and free("sake")
        and tilt(end["sake"]) < LEVEL
        and all(bears("sake", k) for k in PAIR)
        and clear("sake", "world", "bowl", *CUPS, *LOWER, *UPPER)
    )
    marks = dict(
        ends=len(own) / N,
        lower=sum(lower) / N,
        square=float(square),
        upper=sum(upper) / N,
        closed=float(closed),
        bowl=float(bowl),
        pair=(sum(laid) + side_by_side) / 3,
        cup=float(cup),
    )
    total = sum(WEIGHTS[k] * v for k, v in marks.items())
    return dict(progress=float(total / 100), components=marks, on_cup=sorted(own))
