"""Grade a weave of ten wires crossing by crossing. The shape between the crossings is free."""

from collections import deque

import numpy as np

FRONT = ["red", "orange", "yellow", "green", "blue", "violet"]  # from the left
SIDE = ["black", "brown", "teal", "pink"]  # from the front
WIRES = FRONT + SIDE
WIRE_R = 0.005
WINDOW = 15  # samples, half a second
STILL = 0.005  # m, a limp wire that hangs over others can keep trembling by 1 mm or more
END = 0.045  # m, accepted distance of a loose end from its pictured place
WEIGHTS = dict(woven=24, wires=16, pattern=50, ends=10)


def crossings(p, q):
    """Where wire p crosses wire q in plan, after removing pairs that undo each other: [(p on top?, sense)].

    None on top means that the two lie at almost the same height there.
    """
    a, d = p[:-1], np.diff(p, axis=0)
    b, e = q[:-1], np.diff(q, axis=0)
    cut = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]
    gx, gy = b[None, :, 0] - a[:, None, 0], b[None, :, 1] - a[:, None, 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = (gx * e[None, :, 1] - gy * e[None, :, 0]) / cut
        v = (gx * d[:, None, 1] - gy * d[:, None, 0]) / cut
    hit = (np.abs(cut) > 1e-14) & (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    left = []
    for i, j in sorted(zip(*np.nonzero(hit), strict=True), key=lambda k: k[0] + u[k]):
        rise = a[i, 2] + u[i, j] * d[i, 2] - b[j, 2] - v[i, j] * e[j, 2]
        top = True if rise > WIRE_R else False if rise < -WIRE_R else None
        sense = 1 if cut[i, j] > 0 else -1
        if (top, -sense) in left and top is not None:
            left.remove((top, -sense))
        else:
            left.append((top, sense))
    return left


def table(poses):
    """Every pair of wires with the crossings that remain between them."""
    p = {k: np.asarray(poses[k], float) for k in WIRES}
    return {(a, b): crossings(p[a], p[b]) for i, a in enumerate(WIRES) for b in WIRES[i + 1 :]}


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    goal = {k: np.asarray(goals["routed"][k], float) for k in WIRES}
    now = {k: np.asarray(rows[-1]["poses"][k], float) for k in WIRES}
    moved = max(np.linalg.norm(now[k] - np.asarray(f["poses"][k]), axis=1).max() for f in rows for k in WIRES)
    held = any(
        set(c["bodies"]) & set(WIRES) and any(b.startswith(("left_", "right_")) for b in c["bodies"]) and c["normal_N"] > 0
        for f in rows
        for c in f["contacts"]
    )
    state = dict(released=bool(not held), still=bool(moved < STILL))
    if held or not state["still"]:
        return dict(progress=0.0, components=marks, **state)

    want, have = table(goal), table(now)
    right = np.array([[have[f, s] == want[f, s] for f in FRONT] for s in SIDE])
    # Places where a front wire changes between over and under from one side wire to the next in the picture.
    top = np.array([[want[f, s][0][0] for f in FRONT] for s in SIDE])
    marks["woven"] = float((right[:-1] & right[1:])[top[:-1] != top[1:]].mean())
    clean = {k: all(have[p] == want[p] for p in want if k in p) for k in WIRES}
    home = {k: bool(np.linalg.norm(now[k][-1, :2] - goal[k][-1, :2]) < END) for k in WIRES}
    marks["wires"] = float(np.mean([clean[k] for k in WIRES]))
    marks["pattern"] = float(all(clean.values()))
    marks["ends"] = float(np.mean([clean[k] and home[k] for k in WIRES]))
    total = sum(WEIGHTS[k] * v for k, v in marks.items()) / 100
    picture = ["".join("x" if v else "." for v in r) for r in right[::-1]]
    return dict(progress=float(total), components=marks, right=picture, ends=[k for k in WIRES if home[k]], **state)
