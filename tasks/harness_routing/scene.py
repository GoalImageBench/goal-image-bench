"""A form board with nine loose wires, each held in a clip at one end."""

import layout as L

from gib.sdk import Camera, Scene

BLACK = (0.05, 0.05, 0.05)
GREY = (0.78, 0.80, 0.78)
# From above the front edge of the board. All 18 crossings are in view.
CLOSE = dict(eye=(0.0, -0.34, 0.62), target=(0.0, -0.055, 0.0), fx=1250, fy=1250)


def setup(label):
    s = Scene(camera=Camera(**CLOSE) if label == "routed_close" else None)
    for name, (xy, size) in L.PANELS.items():
        s.box(name, (*size, L.THICK), xyz=(*xy, L.THICK / 2), mass=0.6, fixed=True, color=GREY, friction=0.8)
    wires = L.start() if label == "initial" else L.goal()
    for name, nodes in wires.items():
        s.rope(
            name, nodes, radius=L.RADIUS, node_mass=L.DENSITY * L.STEP, friction=0.5, color=L.COLOR[name], pinned=[0, 1],
        )
    # One saddle clip per wire: a bridge on two feet over the fixed end.
    under, w, foot = 2 * L.RADIUS + 0.0005, L.CLIP, 0.003
    spots = [(n, x, L.FRONT, True) for n, x in zip(L.FRONT_WIRES, L.COLUMNS, strict=True)]
    spots += [(n, L.side(r) * L.SIDE, L.ROWS[r], False) for r, n in enumerate(L.SIDE_WIRES)]
    for name, x, y, along in spots:
        gap = L.RADIUS + 0.0005 + foot / 2
        full = 2 * gap + foot
        s.box(
            f"clip_{name}", (full, w, 0.003) if along else (w, full, 0.003), xyz=(x, y, L.TOP + under + 0.0015),
            mass=0.005, fixed=True, color=BLACK, friction=0.4,
        )
        for k, d in enumerate((-gap, gap)):
            s.box(
                f"clip_{name}_{k}", (foot, w, under) if along else (w, foot, under),
                xyz=(x + d * along, y + d * (not along), L.TOP + under / 2), mass=0.003, fixed=True, color=BLACK, friction=0.4,
            )
    return s
