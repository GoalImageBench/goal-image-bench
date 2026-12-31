"""Grade how the cable is routed: sides and turns at the pegs, then who lies over whom. Positions matter only at the ends."""

from collections import deque

import numpy as np

PEGS = {"west": (-0.140, -0.030), "east": (0.140, -0.030), "north": (0.0, 0.004)}
MID = 47  # node held by the clip; the west half runs towards node 0
PEG_R, CABLE_R = 0.014, 0.005
WINDOW = 15  # samples, half a second
STILL = 0.003  # m
END = 0.045  # m, accepted distance of an end from its pictured place
SWING = 60.0  # degrees, accepted difference in the angle swept round a peg
WEIGHTS = dict(west_peg=6, west_north=6, east_peg=9, east_north=9, turn=10, cross_east=10, cross_west=10, interlock=30, ends=10)
ROUTE = ("west_peg", "west_north", "east_peg", "east_north")


def swept(path, peg):
    """Signed angle in degrees swept round a peg along a path, seen from above."""
    d = np.asarray(path)[:, :2] - PEGS[peg]
    a, b = d[:-1], d[1:]
    return float(np.degrees(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)).sum()))


def halves(nodes):
    p = np.asarray(nodes, float)
    return dict(west=p[MID::-1], east=p[MID:])


def crossings(nodes):
    """Crossings of the cable with itself in plan.

    Each one is identified by the closed loop that the cable makes there: from one strand along the cable to the
    other. `loop` counts its turns round each peg. Loops round no peg are slack curls and are left out, and two
    crossings that undo each other (same loop, same strand on top, opposite sense) cancel.
    """
    p = np.asarray(nodes, float)
    a, d = p[:-1], np.diff(p, axis=0)
    i, j = np.triu_indices(len(d), 2)
    cut = d[i, 0] * d[j, 1] - d[i, 1] * d[j, 0]
    ok = np.abs(cut) > 1e-14
    i, j, cut = i[ok], j[ok], cut[ok]
    g = a[j] - a[i]
    u = (g[:, 0] * d[j, 1] - g[:, 1] * d[j, 0]) / cut
    v = (g[:, 0] * d[i, 1] - g[:, 1] * d[i, 0]) / cut
    found = {}
    for k in np.flatnonzero((u >= 0) & (u < 1) & (v >= 0) & (v < 1)):
        x, y = a[i[k]] + u[k] * d[i[k]], a[j[k]] + v[k] * d[j[k]]
        path = np.vstack([x, p[i[k] + 1 : j[k] + 1], y])
        loop = tuple(round(swept(path, peg) / 360) for peg in PEGS)
        if not any(loop):
            continue
        rise = x[2] - y[2]
        top = "first" if rise > CABLE_R else "second" if rise < -CABLE_R else "unclear"
        kind = "west" if j[k] < MID else "east" if i[k] >= MID else "both"
        sense = 1 if cut[k] > 0 else -1
        same = found.setdefault((kind, loop), [])
        if (top, -sense) in same:
            same.remove((top, -sense))
        else:
            same.append((top, sense))
    return {k: v for k, v in found.items() if v}


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    goal = np.asarray(goals["routed"]["cable"], float)
    now = np.asarray(rows[-1]["poses"]["cable"], float)
    moved = max(np.linalg.norm(now - np.asarray(f["poses"]["cable"]), axis=1).max() for f in rows)
    held = any(
        "cable" in c["bodies"] and any(b.startswith(("left_", "right_")) for b in c["bodies"]) and c["normal_N"] > 0
        for f in rows
        for c in f["contacts"]
    )
    state = dict(released=not held, still=bool(moved < STILL))
    if held or not state["still"]:
        return dict(progress=0.0, components=marks, **state)

    # Sides and turns, peg by peg along each half. A strand lying across the head of a peg passes on no side.
    want, have = halves(goal), halves(now)
    for name, order in (("west", ("west", "north")), ("east", ("east", "north"))):
        ends = [np.linalg.norm(have[name][:, :2] - xy, axis=1).min() for xy in PEGS.values()]
        good = min(ends) > 0.8 * PEG_R
        for peg in order:
            good = good and abs(swept(have[name], peg) - swept(want[name], peg)) < SWING
            marks[f"{name}_{'north' if peg == 'north' else 'peg'}"] = float(good)

    target, actual = crossings(goal), crossings(now)
    right = {k: actual.get(k) == v for k, v in target.items()}
    both = sorted((k for k in target if k[0] == "both"), key=lambda k: abs(k[1][2]))
    own = [k for k in target if k[0] != "both"]
    marks["turn"] = float(bool(own) and all(right[k] for k in own) and marks["east_peg"] > 0)
    for name, k in zip(("cross_east", "cross_west"), both, strict=True):
        marks[name] = float(right[k])
    marks["interlock"] = float(actual == target and all(marks[k] for k in ROUTE))
    gap = max(np.linalg.norm(now[k, :2] - goal[k, :2]) for k in (0, -1))
    marks["ends"] = float(marks["interlock"] > 0 and gap < END)
    total = sum(WEIGHTS[k] * v for k, v in marks.items()) / 100
    return dict(progress=total, components=marks, **state)
