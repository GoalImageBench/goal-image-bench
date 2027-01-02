"""Grade the bridge joint by joint: right partner, right relative pose, load carried down to the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation as R

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.02  # N
JOINTS = {  # stone: (what it stands on, points)
    "base_r": (("base_l",), 5),
    "neck_l": (("base_l",), 5),
    "neck_r": (("base_r",), 5),
    "slab_l": (("neck_l",), 10),
    "slab_r": (("neck_r",), 10),
    "weight_l": (("slab_l",), 10),
    "weight_r": (("slab_r",), 10),
    "span": (("slab_l", "slab_r"), 27),
    "cap": (("span",), 18),
}
BASES = ("base_l", "base_r")
ALLOWED = {frozenset((k, "world")) for k in BASES} | {
    frozenset((k, u)) for k, v in JOINTS.items() for u in v[0] if k not in BASES
}
FULL, ZERO = (8.0, 10.0), (20.0, 25.0)  # mm, degrees


def relative(poses, stone, under):
    p, q = np.array(poses[stone][:3]), R.from_quat(poses[stone][3:])
    a, b = np.array(poses[under][:3]), R.from_quat(poses[under][3:])
    return b.inv().apply(p - a) * 1000, b.inv() * q


def fit(now, goal, stone, under):
    """1 within the FULL error, falling to 0 at ZERO. The worse of distance and angle counts."""
    (p, q), (a, b) = relative(now, stone, under), relative(goal, stone, under)
    error = (float(np.linalg.norm(p - a)), float(np.degrees((q * b.inv()).magnitude())))
    share = min((z - e) / (z - f) for e, f, z in zip(error, FULL, ZERO))
    return float(np.clip(share, 0, 1)), [round(e, 1) for e in error]


def propped(pairs, stone, other, on_top):
    """True when `other` can pass load from `stone` to the table or a gripper by another way.

    The span joins the two halves, so no way leads through it. For the halves themselves, a stone that lies on top
    is a load and no prop, even when it touches both slabs.
    """
    done = {stone} | ({"span"} - {other})
    if on_top and stone not in ("span", "cap"):
        done |= {"slab_l", "slab_r"} - {other}
    todo = [other]
    while todo:
        k = todo.pop()
        if k == "world" or k.startswith(("left_", "right_")):
            return True
        done.add(k)
        todo += [n for p in pairs if k in p for n in p - {k} if n not in done]
    return False


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(JOINTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    goal = goals["bridge"]
    stones = {*BASES, *JOINTS}
    seen, disturbed = Counter(), set()
    for f in rows:
        pairs = {frozenset(c["bodies"]) for c in f["contacts"] if c["normal_N"] >= FORCE}
        seen.update(pairs)
        for pair in pairs - ALLOWED:  # a stray stone lying on top does no harm, a prop does
            for k in pair & stones:
                other = next(iter(pair - {k}))
                if k in BASES and other in stones:
                    continue  # a base stands on the table, no stone can hold it up
                on_top = other in f["poses"] and f["poses"][other][2] > f["poses"][k][2]
                if propped(pairs, k, other, on_top):
                    disturbed.add(k)
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in stones:
        turn = np.degrees((R.from_quat(end[k][3:]) * R.from_quat(begin[k][3:]).inv()).magnitude())
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or turn > 2:
            disturbed.add(k)

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    # The bridge may stand anywhere on the table at any heading, with each base on its pictured underside.
    carried = {}
    for k in BASES:
        up = [R.from_quat(x[k][3:]).inv().apply([0, 0, 1]) for x in (end, goal)]
        level = np.degrees(np.arccos(np.clip(up[0] @ up[1], -1, 1))) < 5
        carried[k] = bool(level and bears(k, "world") and k not in disturbed)
    errors = {}
    for stone, (below, _) in JOINTS.items():
        if stone not in BASES:  # both bases stand on the table, the second one is judged by its place beside the first
            carried[stone] = all(carried[u] and bears(stone, u) for u in below) and stone not in disturbed
        fits = [fit(end, goal, stone, u) for u in below]
        share, errors[stone] = min(fits, key=lambda f: f[0])
        marks[stone] = share if carried[stone] else 0.0
    total = sum(points * marks[k] for k, (_, points) in JOINTS.items())
    return dict(progress=round(total / 100, 6), components=marks, carried=carried, errors=errors)
