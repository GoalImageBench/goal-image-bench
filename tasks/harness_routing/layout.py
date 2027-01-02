"""Shared measurements in metres, table frame.

Six wires come from the front clips and four from the side clips. Names count from the left and from the front.
"""

from pathlib import Path

import numpy as np

THICK = 0.006
TOP = THICK
# Centre and size in plan of the three panels of the form board.
PANELS = {
    "board": ((0.0, -0.105), (0.530, 0.510)),
    "wing_left": ((-0.3975, -0.0175), (0.265, 0.335)),
    "wing_right": ((0.3975, -0.0175), (0.265, 0.335)),
}
RADIUS, STEP = 0.005, 0.015  # 10 mm braided wire, one node every 15 mm
DENSITY = 0.12  # kg/m, as for a light three-core flex
COLUMNS = [-0.195, -0.120, -0.045, 0.045, 0.120, 0.195]
ROWS = [-0.135, -0.060, 0.015, 0.090]
NARROW, BROAD = 0.032, 0.040  # width of the loop in which a front wire and a side wire lie at the start
FRONT, SIDE = -0.213, 0.281  # clips
LONG, WIDE = 23, 37  # segments of a front wire and of a side wire
CLIP = 0.014

# x where the front wire lies over the side wire. Rows from the front, columns from the left.
OVER = np.array([[mark == "x" for mark in row] for row in (".x.x.x", "x.x.x.", ".x.xx.", ".x..x.")])

FRONT_WIRES = ["red", "orange", "yellow", "green", "blue", "violet"]
SIDE_WIRES = ["black", "brown", "teal", "pink"]
COLOR = dict(
    red=(196, 32, 30), orange=(236, 120, 20), yellow=(240, 200, 30), green=(40, 140, 60), blue=(30, 80, 190),
    violet=(120, 60, 160), black=(36, 36, 40), brown=(110, 66, 36), teal=(20, 150, 160),
    pink=(236, 130, 160),
)


def side(r):
    """Side wires come from the left and from the right in turn. -1 is left."""
    return -1 if r % 2 == 0 else 1


def loop(r):
    """A side wire starts in a loop behind its lane, the last one in front of it. -1 is in front."""
    return -1 if r == len(ROWS) - 1 else 1


def chain(path, count, step=STEP):
    """`count` equal chords along a dense polyline."""
    path = np.asarray(path, float)
    out, i = [path[0]], 1
    while len(out) <= count:
        if i >= len(path):
            raise ValueError("Path too short for the wire")
        if np.linalg.norm(path[i] - out[-1]) < step:
            i += 1
            continue
        a, b, lo, hi = path[i - 1], path[i], 0.0, 1.0
        for _ in range(50):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if np.linalg.norm(a + (b - a) * m - out[-1]) < step else (lo, m)
        out.append(a + (b - a) * hi)
        path = np.vstack([path[:i], out[-1], path[i:]])
        i += 1
    return np.array(out)


def parked(count, back, width):
    """Out of the clip along +u, round to +v, back past the clip and round again behind it."""
    t, r = np.linspace(0, np.pi, 60), width / 2
    out = STEP + 0.0005
    path = np.vstack([
        np.c_[np.linspace(0, out, 40), np.zeros(40)],
        np.c_[out + r * np.sin(t), r - r * np.cos(t)][1:],
        np.c_[np.linspace(out, -back, 300), np.full(300, width)][1:],
        np.c_[-back - r * np.sin(t), r + r * np.cos(t)][1:],
        np.c_[np.linspace(-back, 0.1, 300), np.zeros(300)][1:],
    ])
    return chain(path, count)


def start():
    wires = {}
    for x, name in zip(COLUMNS, FRONT_WIRES, strict=True):
        u, v = parked(LONG, 0.1175, NARROW).T
        wires[name] = np.c_[x - np.sign(x) * v, FRONT + u]  # the loops lie on the side of the middle, clear of the arms
    for r, name in enumerate(SIDE_WIRES):
        u, v = parked(WIDE, 0.216, BROAD).T
        wires[name] = np.c_[side(r) * (SIDE - u), ROWS[r] + loop(r) * v]
    return {k: np.c_[xy, np.full(len(xy), TOP + RADIUS)] for k, xy in wires.items()}


def goal():
    """Rest shape of the wires at the end of a physics run of the reference."""
    rows = np.loadtxt(Path(__file__).with_name("assets") / "routed.csv", delimiter=",")
    out, i = {}, 0
    for k, p in start().items():
        out[k] = rows[i : i + len(p)]
        i += len(p)
    return out
