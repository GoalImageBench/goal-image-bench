"""Grade the woven tripod by who carries whom. The whole assembly may stand anywhere on the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.01  # N
HALF = 112.5  # mm, half the length of a chopstick
CUP_H = 72.0
WEIGHTS = dict(cups=15, crossings=45, closed=15, bowl=25)


def tilt(pose):
    """Angle between the local and the world vertical, in degrees."""
    return float(np.degrees(np.arccos(np.clip(Rotation.from_quat(pose[3:]).apply([0, 0, 1])[2], -1, 1))))


def ends(pose):
    r = Rotation.from_quat(pose[3:]).apply([1, 0, 0])
    c = np.array(pose[:3]) * 1000
    return c - HALF * r, c + HALF * r  # inner tip, banded end


def crossing(upper, lower):
    """Heights of two chopstick axes where they cross in plan, or None outside their length."""
    (a, b), (c, d) = ends(upper), ends(lower)
    m = np.column_stack(((b - a)[:2], (c - d)[:2]))
    if abs(np.linalg.det(m)) < 1e-6:
        return None
    u, v = np.linalg.solve(m, (c - a)[:2])
    if not (0 <= u <= 1 and 0 <= v <= 1):
        return None
    return (a + u * (b - a))[2] - (c + v * (d - c))[2]


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    seen, held = Counter(), set()
    for f in rows:
        pairs = set()
        for c in f["contacts"]:
            a, b = c["bodies"]
            if c["normal_N"] < FORCE:
                continue
            pairs.add(frozenset((a, b)))
            for x, y in ((a, b), (b, a)):
                if x.startswith(("left_", "right_")):
                    held.add(y)
        seen.update(pairs)
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in end:
        dot = abs(float(np.dot(end[k][3:], begin[k][3:])))
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or dot < 0.9998:
            held.add(k)

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    def free(*names):
        return not held.intersection(names)

    sticks = [f"stick{i}" for i in range(3)]
    off_table = [seen[frozenset((k, "world"))] == 0 for k in sticks]
    on_cup = []
    for i, k in enumerate(sticks):
        cup = end[f"cup{i}"]
        upright = tilt(cup) < 3 and abs(cup[2]) < 0.003
        gap = np.linalg.norm(ends(end[k])[1][:2] - np.array(cup[:2]) * 1000)
        on_cup.append(upright and bears(k, f"cup{i}") and gap < 45 and free(k, f"cup{i}"))
    over = []
    for i, k in enumerate(sticks):
        below = sticks[(i + 1) % 3]
        rise = crossing(end[k], end[below])
        over.append(
            rise is not None and rise > 4 and bears(k, below) and on_cup[i] and off_table[i] and free(k, below)
        )
    closed = all(over) and all(on_cup) and all(off_table)
    marks["cups"] = sum(on_cup) / 3
    marks["crossings"] = sum(over) / 3
    marks["closed"] = float(closed)
    bowl = end["bowl"]
    middle = np.mean([np.array(end[f"cup{i}"][:2]) for i in range(3)], axis=0)
    others = ("world", "cup0", "cup1", "cup2")
    if (
        closed
        and free("bowl", *sticks)
        and tilt(bowl) < 10
        and np.linalg.norm(np.array(bowl[:2]) - middle) < 0.022
        and sum(seen[frozenset(("bowl", k))] > 0 for k in sticks) >= 2
        and not any(seen[frozenset(("bowl", k))] for k in others)
    ):
        marks["bowl"] = 1.0
    total = sum(WEIGHTS[k] * v for k, v in marks.items())
    return dict(progress=total / 100, components=marks, on_cup=on_cup, over=over)
