"""Credit the six marked sticks in the released, table-supported final assembly."""

from collections import deque
from itertools import product

import numpy as np
from scipy.spatial.transform import Rotation
from timbers import cuts

POINTS = {"front": 10, "back": 10, "saddle": 15, "left": 15, "right": 15, "key": 35}
POSTS = {"front", "back"}
SIDES = {"left", "right"}
HOLD = 0.5  # seconds
XY_MM, Z_MM, ANGLE_DEG = 8, 4, 6
DRIFT_MM, DRIFT_DEG = 2, 2
FIT_MM = 1.5  # numerical allowance at a milled face, in addition to the actual clearance


def symmetries(boxes):
    """Proper rotations preserving this stick's cuts, without swapping stained sticks."""
    centers = boxes.mean(axis=2)
    radii = boxes[:, :, 1] - centers

    def shape(r):
        return sorted(map(tuple, np.column_stack((centers @ r.T, radii @ abs(r).T)).round(6)))

    original = shape(np.eye(3))
    return np.array([r for r in Rotation.create_group("O").as_matrix().round() if shape(r) == original])


def slot(name, boxes):
    """Two entry planes and rectangular opening in the receiving stick's local frame."""
    axis = 1 if name == "saddle" else 0
    span = boxes[:, axis]
    width = boxes[:, 1 - axis]
    height = boxes[:, 2]

    def gap(intervals):
        return max(hi for _, hi in intervals if hi < 0), min(lo for lo, _ in intervals if lo > 0)

    if name in POSTS:
        rib = width[np.argmax(height[:, 1] - height[:, 0])]
        across = (rib[1], np.inf) if name == "front" else (-np.inf, rib[0])
        up = gap(height)
    else:
        across = gap(width)
        floor = max(h[1] for w, h in zip(width, height, strict=True) if w[0] < 0 < w[1])
        up = (floor, np.inf)
    return axis, (span[:, 0].min(), span[:, 1].max()), np.array([across, up])


BOXES = {k: np.asarray(cuts(k), dtype=float) for k in POINTS}
SYMMETRIES = {k: symmetries(b) for k, b in BOXES.items()}
SLOTS = {k: slot(k, b) for k, b in BOXES.items() if k != "key"}


def fits(poses, moving, receiver):
    """The continuous rib must span both faces and clear the full opening at both."""
    axis, planes, window = SLOTS[receiver]
    beam = max(BOXES[moving], key=lambda box: box[axis, 1] - box[axis, 0])
    p, r = poses[moving]
    q, a = poses[receiver]
    direction = a.T @ r[:, axis]
    if direction[axis] < 0.95:
        return False
    cross = [1 - axis, 2]
    edges = np.zeros((4, 3))
    edges[:, cross] = list(product(*beam[cross]))
    starts = (edges @ r.T + p - q) @ a
    for plane in planes:
        t = (plane - starts[:, axis]) / direction[axis]
        if min(t) < beam[axis, 0] or max(t) > beam[axis, 1]:
            return False
        section = (starts + t[:, None] * direction)[:, cross]
        if (section < window[:, 0] - FIT_MM).any() or (section > window[:, 1] + FIT_MM).any():
            return False
    return True


def pose(v):
    v = np.asarray(v, dtype=float)
    if v.shape != (7,) or not np.isfinite(v).all() or abs(np.linalg.norm(v[3:]) - 1) > 1e-4:
        raise ValueError("Invalid rigid pose")
    return v[:3] * 1000, Rotation.from_quat(v[3:]).as_matrix()


def registered(name, value, target, final):
    p, r = pose(value)
    q, a = target
    end, b = final
    if np.linalg.norm(p - end) > DRIFT_MM or np.trace(b.T @ r) < 1 + 2 * np.cos(np.deg2rad(DRIFT_DEG)):
        return None
    if np.linalg.norm((p - q)[:2]) > XY_MM or abs(p[2] - q[2]) > Z_MM:
        return None
    group = SYMMETRIES[name]
    traces = np.einsum("ij,kij->k", a.T @ r, group)
    i = traces.argmax()
    if traces[i] < 1 + 2 * np.cos(np.deg2rad(ANGLE_DEG)):
        return None
    return p, r @ group[i].T


def supported(contacts, placed):
    """Any load-bearing contact path to a seated post, with neither arm touching the scored wood."""
    roots, held, edges = set(), set(), []
    for c in contacts:
        pair = set(c["bodies"])
        if pair - POINTS.keys() - {"world"}:
            held.update(pair & placed)
        elif c["normal_N"] > 0:
            if "world" in pair and abs(c["xyz"][2]) <= 0.002:
                roots.update(pair & POSTS)
            elif pair <= placed:
                edges.append(pair)
    seated = (roots & placed) - held
    while True:
        following = seated.copy()
        for pair in edges:
            if pair & seated:
                following.update(pair - held - POSTS)
        if following == seated:
            return seated
        seated = following


def score(record, goals):
    cutoff = record.last["seconds"] - HOLD
    tail = deque()
    for frame in record:
        tail.append(frame)
        while len(tail) > 1 and tail[1]["seconds"] <= cutoff:
            tail.popleft()
    target = {k: pose(goals["assembled"][k]) for k in POINTS}
    final = {k: pose(tail[-1]["poses"][k]) for k in POINTS}
    valid = set(POINTS) if tail[0]["seconds"] <= cutoff else set()
    for frame in tail:
        poses = {k: registered(k, frame["poses"][k], target[k], final[k]) for k in valid}
        valid &= supported(frame["contacts"], {k for k, v in poses.items() if v is not None})
        # These are geometric dependencies in one frame, independent of the order of motions.
        if not (POSTS | {"saddle"} <= valid) or not all(fits(poses, "saddle", k) for k in POSTS):
            valid &= POSTS
        for k in SIDES & valid:
            if not fits(poses, k, "saddle"):
                valid.remove(k)
        if len(valid) < len(POINTS) or not all(fits(poses, "key", k) for k in POSTS | SIDES):
            valid.discard("key")
    points = {k: value if k in valid else 0 for k, value in POINTS.items()}
    return {"progress": sum(points.values()) / 100, "points": points}
