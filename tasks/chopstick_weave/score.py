"""Grade the woven ring by who carries whom. The whole assembly may stand anywhere on the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.01  # N, all contacts of a pair of parts together
HALF = 112.5  # mm, half the length of a chopstick
N = 5
LEVEL = 15.0  # degrees
WEIGHTS = dict(ends=5, crossings=10, closed=20, bowl=25, pair=20, cup=20)
RING, CUPS, PAIR = ([f"{k}{i}" for i in range(n)] for k, n in (("stick", N), ("cup", N), ("pair", 2)))


def turned(pose, v):
    return Rotation.from_quat(pose[3:]).apply(v)


def tilt(pose, axis=(0, 0, 1)):
    """Angle between a local axis and the world vertical, in degrees."""
    return float(np.degrees(np.arccos(np.clip(turned(pose, axis)[2], -1, 1))))


def ends(pose):
    r, c = turned(pose, [1, 0, 0]), np.array(pose[:3]) * 1000
    return c - HALF * r, c + HALF * r  # inner tip, banded end


def rise(upper, lower):
    """How far the axis of one chopstick passes above the other where they cross in plan. None without a
    crossing, or when the lower one points outwards on the wrong side, as in the mirror image."""
    (a, b), (c, d) = ends(upper), ends(lower)
    u, v = (b - a)[:2], (d - c)[:2]
    if u[0] * v[1] - u[1] * v[0] < 1e-6 * np.linalg.norm(u) * np.linalg.norm(v):
        return None
    s, t = np.linalg.solve(np.column_stack((u, -v)), (c - a)[:2])
    if not (0 <= s <= 1 and 0 <= t <= 1):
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

    own = {}  # the cup under the banded end of each chopstick of the ring
    for k in RING:
        tip = ends(end[k])[1][:2]
        near = [c for c in CUPS if bears(k, c) and np.linalg.norm(tip - np.array(end[c][:2]) * 1000) < 35]
        if len(near) == 1 and stands(near[0]) and free(k) and not touches(k, "world"):
            own[k] = near[0]
    shared = Counter(own.values())
    own = {k: c for k, c in own.items() if shared[c] == 1}
    over = []
    for i, k in enumerate(RING):
        below = RING[(i + 1) % N]
        high = rise(end[k], end[below])
        over.append(bool(high is not None and high > 4 and bears(k, below) and k in own and free(below)))
    closed = all(over)
    marks["ends"] = len(own) / N
    marks["crossings"] = sum(over) / N
    marks["closed"] = float(closed)
    bowl = (
        closed
        and free("bowl")
        and tilt(end["bowl"]) < LEVEL
        and sum(bears("bowl", k) for k in RING) >= 2
        and not any(touches("bowl", k) for k in ("world", *CUPS))
    )
    marks["bowl"] = float(bowl)
    laid = [
        bool(bowl)
        and free(k)
        and bears(k, "bowl")
        and bool(abs(tilt(end[k], (1, 0, 0)) - 90) < LEVEL)
        and not any(touches(k, x) for x in ("world", *CUPS, *RING))
        for k in PAIR
    ]
    a, b = (turned(end[k], [1, 0, 0]) for k in PAIR)
    side_by_side = bool(all(laid) and abs(a @ b) > np.cos(np.radians(20)))
    marks["pair"] = (sum(laid) + side_by_side) / 3
    marks["cup"] = float(
        side_by_side
        and free("sake")
        and tilt(end["sake"]) < LEVEL
        and all(bears("sake", k) for k in PAIR)
        and not any(touches("sake", x) for x in ("world", "bowl", *CUPS, *RING))
    )
    total = sum(WEIGHTS[k] * v for k, v in marks.items())
    return dict(progress=float(total / 100), components=marks, on_cup=sorted(own), over=over, laid=laid)
