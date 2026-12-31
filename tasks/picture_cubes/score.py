"""Grade nine picture cubes by what the finished wall shows. The wall may stand anywhere on the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation

WINDOW = 15  # samples, half a second
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.01  # N
CUBES = [f"cube{k}" for k in range(9)]
SEAMS = [(k, k + 1) for k in range(9) if k % 3 < 2] + [(k, k + 3) for k in range(6)]  # neighbours in the picture
WEIGHTS = dict(turned=4, seams=42, picture=54)
NEAR, FAR = 5.0, 15.0  # mm, full and zero credit
STRAIGHT, SKEW = 6.0, 20.0  # degrees, full and zero credit


def ramp(value, full, zero):
    return float(np.clip((zero - value) / (zero - full), 0.0, 1.0))


def heading(rotation):
    x, y, _ = rotation.apply([1, 0, 0])
    return np.arctan2(y, x)


def fits(xyz, turn, goal, yaw, here, there):
    """Quality of every cube once the wall is moved back onto the pictured one. Heights stay absolute."""
    back = Rotation.from_euler("z", -yaw)
    moved = back.apply(xyz - [*here, 0]) + [*there, 0]
    out = []
    for p, q, target in zip(moved, turn, goal, strict=True):
        skew = np.degrees((Rotation.from_quat(target[3:]).inv() * back * q).magnitude())
        out.append(min(ramp(np.linalg.norm(p - target[:3]) * 1000, NEAR, FAR), ramp(skew, STRAIGHT, SKEW)))
    return np.array(out)


def seams(fit):
    """A cube earns nothing by itself. Each seam of the picture is as good as its worse side."""
    return np.array([min(fit[a], fit[b]) for a, b in SEAMS])


def register(xyz, turn, goal, usable):
    """Best single position and heading shared by all cubes, seeded by each cube in turn."""
    best = np.zeros(9)
    plan = np.array([t[:2] for t in goal])
    for k in np.flatnonzero(usable):
        fit = fits(xyz, turn, goal, heading(turn[k]), xyz[k, :2], plan[k]) * usable
        tries = [best, fit]
        inside = fit > 0
        if inside.any():
            angles = [heading(turn[i]) for i in np.flatnonzero(inside)]
            yaw = np.arctan2(np.mean(np.sin(angles)), np.mean(np.cos(angles)))
            tries.append(fits(xyz, turn, goal, yaw, xyz[inside, :2].mean(0), plan[inside].mean(0)) * usable)
        best = max(tries, key=lambda f: seams(f).sum())
    return best


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    seen, busy = Counter(), set()
    for f in rows:
        pairs = set()
        for c in f["contacts"]:
            if c["normal_N"] < FORCE:
                continue
            a, b = c["bodies"]
            pairs.add(frozenset((a, b)))
            for x, y in ((a, b), (b, a)):
                if x.startswith(("left_", "right_")):
                    busy.add(y)
        seen.update(pairs)
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in CUBES:
        spin = Rotation.from_quat(begin[k][3:]).inv() * Rotation.from_quat(end[k][3:])
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or np.degrees(spin.magnitude()) > 2:
            busy.add(k)

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    goal = [next(iter(goals.values()))[k] for k in CUBES]
    xyz = np.array([end[k][:3] for k in CUBES])
    turn = [Rotation.from_quat(end[k][3:]) for k in CUBES]
    grounded = [bears(k, "world") for k in CUBES]
    # Tier 1 rests on the table, tier 2 on tier 1, tier 3 on tier 2.
    tier = np.array([1 if g else 0 for g in grounded])
    for level in (2, 3):
        below = [CUBES[j] for j in np.flatnonzero(tier == level - 1)]
        for i in np.flatnonzero(tier == 0):
            if any(bears(CUBES[i], j) and end[CUBES[i]][2] > end[j][2] + 0.03 for j in below):
                tier[i] = level
    supported = tier == [3, 3, 3, 2, 2, 2, 1, 1, 1]
    free = np.array([k not in busy for k in CUBES])
    lean = [np.degrees(np.arccos(np.clip(q.apply([0, 0, 1])[2], -1, 1))) for q in turn]
    upright = np.array([ramp(a, STRAIGHT, SKEW) for a in lean])
    fit = register(xyz, turn, goal, free & supported)
    marks["turned"] = float(np.mean(upright * free * (tier > 0)))
    marks["seams"] = float(np.mean(seams(fit)))
    marks["picture"] = float(fit.min()) if free.all() else 0.0
    total = sum(WEIGHTS[k] * v for k, v in marks.items())
    return dict(progress=total / 100, components=marks, cubes=[round(float(v), 3) for v in fit])
