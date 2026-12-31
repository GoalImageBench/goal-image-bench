"""A harness board with three pegs and one loose cable, clipped down at its middle."""

import layout as L
import numpy as np
import trimesh

from gib.sdk import Camera, Scene

BLACK = (0.05, 0.05, 0.05)
# From above the front edge of the board. All three pegs and every crossing are in view.
CLOSE = dict(eye=(0.0, -0.33, 0.30), target=(0.0, -0.035, 0.01), fx=1250, fy=1250)


def peg():
    """Turned peg with a rounded head."""
    r, h, c = L.PEG_R, L.PEG_H, 0.003
    t = np.linspace(0, np.pi / 2, 7)
    line = [(0, 0), (r, 0), *zip(r - c + c * np.cos(t), h - c + c * np.sin(t), strict=True), (0, h)]
    return trimesh.creation.revolve(np.array(line), sections=40)


def setup(label):
    s = Scene(camera=Camera(**CLOSE) if label == "routed_close" else None)
    s.box(
        "board", L.BOARD, xyz=(*L.BOARD_XY, L.BOARD[2] / 2), mass=0.6, fixed=True,
        color=(0.78, 0.80, 0.78), friction=0.4,
    )
    for name, (x, y) in L.PEGS.items():
        s.mesh(
            f"peg_{name}", peg(), xyz=(x, y, L.TOP), mass=0.05, fixed=True,
            color=(0.02, 0.05, 0.16), friction=0.25, roughness=0.35,
        )
    s.rope(
        "cable", L.start() if label == "initial" else L.goal(), radius=L.RADIUS,
        node_mass=L.DENSITY * L.STEP, friction=0.5, color=(224, 86, 20), pinned=L.PINNED,
    )
    # Saddle clip over the fixed middle of the cable: a bridge on two feet.
    x, y = L.CLAMP
    under = 2 * L.RADIUS + 0.0005
    s.box("clip", (0.022, 0.022, 0.004), xyz=(x, y, L.TOP + under + 0.002), mass=0.01, fixed=True, color=BLACK, friction=0.4)
    for name, side in (("front", -1), ("back", 1)):
        s.box(
            f"clip_{name}", (0.022, 0.004, under), xyz=(x, y + side * 0.009, L.TOP + under / 2),
            mass=0.005, fixed=True, color=BLACK, friction=0.4,
        )
    return s
