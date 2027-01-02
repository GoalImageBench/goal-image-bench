"""Fit one common horizontal transform, then count the pictured load paths."""

from collections import Counter, deque
from itertools import product

import numpy as np
from layout import BEAMS, BEARINGS, GOAL
from scipy.spatial.transform import Rotation

NAMES = list(GOAL)
PAIRS = (("sand_a", "sand_b"), ("cream_a", "cream_b"))
BASE_EDGES = [(0, 1), (1, 3), (3, 2), (2, 0)]


def assignments():
    for flags in product((0, 1), repeat=len(PAIRS)):
        mapping = dict(zip(NAMES, NAMES))
        for swap, (a, b) in zip(flags, PAIRS):
            if swap:
                mapping[a], mapping[b] = b, a
        yield mapping


def settled(record):
    last = record.last
    window = deque(maxlen=32)
    for f in record:
        if f["seconds"] >= last["seconds"] - 0.5 - 1e-8:
            window.append(f)
    if not window or last["seconds"] - window[0]["seconds"] < 0.46 or len(window) < 14:
        return set(), set()
    free = set(NAMES)
    tally = Counter()
    for frame in window:
        active = set()
        for c in frame["contacts"]:
            if c["normal_N"] <= 0:
                continue
            a, b = c["bodies"]
            if any(n.startswith("panda_") or n == "camera_link" for n in (a, b)):
                free.difference_update((a, b))
            elif c["normal_N"] >= 0.01:
                active.add(frozenset((a, b)))
        tally.update(active)
        for n in list(free):
            u, v = frame["poses"][n], last["poses"][n]
            if np.linalg.norm(np.subtract(u[:3], v[:3])) > 0.001 or abs(np.dot(u[3:], v[3:])) < np.cos(
                np.deg2rad(0.5)
            ):
                free.remove(n)
    contacts = {pair for pair, count in tally.items() if count >= 0.7 * len(window)}
    return free, contacts


def transform_errors(reference, actual):
    # Each pair suggests one proper rotation + translation. Include a global least-squares fit.
    x, y = reference[:, :2], actual[:, :2]
    i, j = np.triu_indices(len(x), 1)

    def polar(v):
        return np.arctan2(v[:, 1], v[:, 0])

    angles = polar(y[j] - y[i]) - polar(x[j] - x[i])
    u, v = x - x.mean(0), y - y.mean(0)
    angles = np.append(angles, np.arctan2((u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]).sum(), (u * v).sum()))
    c, s = np.cos(angles), np.sin(angles)
    r = np.array([[c, -s], [s, c]]).transpose(2, 0, 1)
    diff = y[None] - np.einsum("kij,nj->kni", r, x)
    k = np.arange(len(i))
    shift = np.vstack(((diff[k, i] + diff[k, j]) / 2, diff[-1].mean(0)))
    dist = np.linalg.norm(diff - shift[:, None], axis=2) * 1000
    z = np.abs(reference[:, 2] - actual[:, 2]) * 1000
    # Signed permutations of cube axes are equivalent. Beam long axes must coincide up to sign.
    a = Rotation.from_quat(reference[:, 3:]).as_matrix()
    b = Rotation.from_quat(actual[:, 3:]).as_matrix()
    planar = Rotation.from_euler("z", angles).as_matrix()
    match = np.abs(np.einsum("nji,kjl,nlm->knim", a, planar.transpose(0, 2, 1), b))
    cosine = match.max(3).min(2)
    for p, n in enumerate(NAMES):
        if n in BEAMS:
            cosine[:, p] = np.minimum(cosine[:, p], match[:, p, 0, 0])
    angle = np.rad2deg(np.arccos(cosine.clip(0, 1)))
    return np.maximum.reduce([dist / 6, np.broadcast_to(z / 3, dist.shape), angle / 6])


def score(record, goals):
    free, contacts = settled(record)
    best = dict(
        progress=0.0,
        base_edges=0,
        bearings=0,
        complete=False,
        released_contact_pairs=0,
        points=dict(base=0, matched_supports=0, whole=0),
        below_full_fit=list(NAMES),
    )
    if len(free) < 2:
        return best
    target = np.array([goals["tower"][n] for n in NAMES])
    # Count persistent released contacts separately from how closely they match the picture.
    # This diagnostic cannot change progress. Matching any one contact graph is insufficient.
    contact_count = 0
    for m in assignments():
        contact_count = max(
            contact_count,
            sum(
                m[n] in free and m[p] in free and frozenset((m[n], m[p])) in contacts
                for n, parents in BEARINGS.items()
                for p in parents
            ),
        )
        actual = np.array([record.last["poses"][m[n]] for n in NAMES])
        fit = np.clip(2 - transform_errors(target, actual), 0, 1)
        eligible = set()
        for n in NAMES:
            parents = BEARINGS.get(n, ("world",))
            if m[n] in free and all(
                (p == "world" or p in eligible) and frozenset((m[n], m.get(p, p))) in contacts
                for p in parents
            ):
                eligible.add(n)
            else:
                fit[:, NAMES.index(n)] = 0
        # Each edge uses the same registration. No mixing of different fits or duplicate assignments.
        edges = np.array([np.minimum(fit[:, i], fit[:, j]) for i, j in BASE_EDGES])
        loads = np.array(
            [
                np.minimum(fit[:, NAMES.index(n)], fit[:, NAMES.index(p)])
                for n, parents in BEARINGS.items()
                for p in parents
            ]
        )
        weakest = fit.min(1)
        values = (10 * edges.mean(0) + 60 * loads.mean(0) + 30 * weakest) / 100
        i = values.argmax()
        if values[i] > best["progress"]:
            best = dict(
                progress=float(values[i]),
                base_edges=float(edges[:, i].sum()),
                bearings=float(loads[:, i].sum()),
                complete=bool(weakest[i] == 1),
                points=dict(
                    base=float(10 * edges[:, i].mean()),
                    matched_supports=float(60 * loads[:, i].mean()),
                    whole=float(30 * weakest[i]),
                ),
                below_full_fit=[n for n, v in zip(NAMES, fit[i]) if v < 1],
            )
    best["released_contact_pairs"] = contact_count
    return best
