"""Measure registration of the three permanent facelets on each moving corner."""

from itertools import product

import numpy as np
from scipy.spatial.transform import Rotation


def corners(poses):
    # Every body uses the hub as its local origin. Compare the painted surfaces
    # as well as the rotations so a loose piece cannot count by facing the right way.
    names = [f"piece{i}" for i in range(1, 8)]
    data = np.array([poses[name] for name in names])
    axes = np.array(list(product([-1, 1], repeat=3)))[1:]
    local = axes[:, None] * (19.1 + 18.9 * np.eye(3))
    rotation = Rotation.from_quat(data[:, 3:])
    centers = data[:, None, :3] * 1000 + local @ rotation.as_matrix().transpose(0, 2, 1)
    return centers, rotation, data[:, :3] * 1000


def score(record, goals):
    target, wanted, hub = corners(goals["pattern"])
    worst = np.zeros(7)
    degrees = np.zeros(7)
    start = record.last["seconds"] - 0.5
    released = True
    for frame in record:
        if frame["seconds"] < start:
            continue
        current, orientation, pivots = corners(frame["poses"])
        # A popped corner has lost its bearing. The goal is an intact puzzle.
        if np.linalg.norm(pivots - hub, axis=1).max() > 16.5:
            return dict(progress=0.0, intact=False)
        if any("yam" in b for c in frame["contacts"] if c["normal_N"] > 0 for b in c["bodies"]):
            released = False
        worst = np.maximum(worst, np.linalg.norm(current - target, axis=2).max(axis=1))
        degrees = np.maximum(degrees, np.rad2deg((orientation * wanted.inv()).magnitude()))

    # A little play under the caps is normal. Nearby but skew corners get less credit.
    errors = np.maximum((worst - 5.5) / 12, (degrees - 7) / 23)
    fractions = np.clip(1 - errors, 0, 1)
    return dict(
        progress=float(np.mean(fractions)) if released else 0.0,
        intact=True,
        released=released,
        corner_credit=fractions.tolist(),
        sticker_error_mm=worst.tolist(),
        rotation_error_deg=degrees.tolist(),
    )
