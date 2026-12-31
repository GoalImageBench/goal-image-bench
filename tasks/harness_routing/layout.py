"""Shared measurements in metres, table frame."""

from pathlib import Path

import numpy as np

BOARD = (0.480, 0.330, 0.006)
BOARD_XY = (0.0, -0.067)
TOP = BOARD[2]
PEG_R, PEG_H = 0.014, 0.045
PEGS = {"west": (-0.140, -0.030), "east": (0.140, -0.030), "north": (0.0, 0.004)}
CLAMP = (0.0, -0.205)

RADIUS, STEP = 0.005, 0.0125  # 10 mm braided cable, one node every 12.5 mm
DENSITY = 0.12  # kg/m, as for a light three-core flex
HALF = {"west": 47, "east": 59}  # segments from the clamp to each end
MID = HALF["west"]  # node held in the middle of the clamp
PINNED = [MID - 1, MID, MID + 1]


def chain(path, count, step=STEP):
    """`count` equal chords along a dense polyline."""
    path = np.asarray(path, float)
    out, i = [path[0]], 1
    while len(out) <= count:
        if i >= len(path):
            raise ValueError("Path too short for the cable")
        if np.linalg.norm(path[i] - out[-1]) < step:
            i += 1
            continue
        a, b, lo, hi = path[i - 1], path[i], 0.0, 1.0
        for _ in range(50):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if np.linalg.norm(a + (b - a) * m - out[-1]) < step else (lo, m)
        out.append(a + (b - a) * hi)
        path = np.vstack([path[: i], out[-1], path[i:]])
        i += 1
    return np.array(out)


def slack(sign, count):
    """Half of the cable laid out in rows, from the clamp towards the pegs."""
    pitch, far, near = 0.030, 0.134, 0.028
    t = np.linspace(-np.pi / 2, np.pi / 2, 100)[1:]
    path = [np.c_[np.linspace(0, far, 300), np.zeros(300)]]
    for row in range(5):
        end, side = (far, 1) if row % 2 == 0 else (near, -1)
        path.append(np.c_[end + side * pitch / 2 * np.cos(t), pitch * (row + 0.5) + pitch / 2 * np.sin(t)])
        path.append(np.c_[np.linspace(end, near if side > 0 else far, 300)[1:], np.full(299, pitch * (row + 1))])
    x, y = np.concatenate(path).T
    return chain(np.c_[sign * x + CLAMP[0], y + CLAMP[1]], count)


def start():
    a, b = slack(-1, HALF["west"]), slack(1, HALF["east"])
    xy = np.r_[a[::-1], b[1:]]
    return np.c_[xy, np.full(len(xy), TOP + RADIUS)]


def goal():
    """Rest shape of the cable at the end of a physics run of the reference."""
    return np.loadtxt(Path(__file__).with_name("assets") / "routed.csv", delimiter=",")
