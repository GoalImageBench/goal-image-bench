"""Grade the cairn joint by joint: right partner, right relative pose, load carried down to the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation as R

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.02  # N
JOINTS = {  # stone: (what it stands on, points)
    "neck": ("base", 15),
    "slab": ("neck", 25),
    "weight": ("slab", 20),
    "far": ("slab", 20),
    "cap": ("weight", 20),
}
ALLOWED = {frozenset(("base", "world"))} | {frozenset((k, v[0])) for k, v in JOINTS.items()}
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


def propped(pairs, stone, other):
    """True when `other` can pass load from `stone` to the table or a gripper by another way."""
    todo, done = [other], {stone}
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
    goal = goals["cairn"]
    stones = {"base", *JOINTS}
    seen, disturbed = Counter(), set()
    for f in rows:
        pairs = {frozenset(c["bodies"]) for c in f["contacts"] if c["normal_N"] >= FORCE}
        seen.update(pairs)
        for pair in pairs - ALLOWED:  # a stray stone lying on top does no harm, a prop does
            for k in pair & stones:
                if propped(pairs, k, *(pair - {k})):
                    disturbed.add(k)
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in stones:
        turn = np.degrees((R.from_quat(end[k][3:]) * R.from_quat(begin[k][3:]).inv()).magnitude())
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or turn > 2:
            disturbed.add(k)

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    # The cairn may stand anywhere on the table at any heading, with the base on its pictured underside.
    up = [R.from_quat(x["base"][3:]).inv().apply([0, 0, 1]) for x in (end, goal)]
    level = np.degrees(np.arccos(np.clip(up[0] @ up[1], -1, 1))) < 5
    carried = {"base": bool(level and bears("base", "world") and "base" not in disturbed)}
    errors = {}
    for stone, (under, _) in JOINTS.items():
        carried[stone] = carried[under] and bears(stone, under) and stone not in disturbed
        share, errors[stone] = fit(end, goal, stone, under)
        marks[stone] = share if carried[stone] else 0.0
    total = sum(points * marks[k] for k, (_, points) in JOINTS.items())
    return dict(progress=round(total / 100, 6), components=marks, carried=carried, errors=errors)
