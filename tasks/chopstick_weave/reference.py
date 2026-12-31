import numpy as np
import layout as g
from arms import HOME, Duo, R, down, solve

GRIP, FREE = 3.0, 40.0
OFF = 32.0                              # grasp this far from the middle, towards the cup end
G_POS = np.array([OFF, 0.0, 11.0])

def grasp(pose, flip, lift=0.0):
    p, q = np.asarray(pose[0], float), pose[1]
    r = q * down(-90 if flip else 90)
    return p + q.apply(G_POS) + [0, 0, lift], r

def about_cup(i, extra):
    """Goal pose of stick i with its inner end raised by `extra` degrees about the cup edge."""
    p, q = g.stick_pose(i)
    d, _ = g.frame(i)
    piv = np.array([*g.axis_point(i, g.T_CUP - g.CUP_TOP), g.CUP_H + g.W / 2])
    k = np.cross([0, 0, 1], d)          # +angle about k lowers the outer end
    r = R.from_rotvec(np.deg2rad(extra) * k)
    return piv + r.apply(np.array(p) - piv), r * q

def shifted(pose, v):
    return np.asarray(pose[0]) + v, pose[1]

def pick(duo, side, i, flip):
    s = g.start_pose(i)
    def at(lift, gap):
        x, r = grasp(s, flip, lift); duo.to(**{side: (x, r, gap)})
    at(120, FREE); at(30, FREE); duo.hold(1); at(0, FREE); duo.hold(1); at(0, GRIP); duo.hold(1); at(60, GRIP); at(150, GRIP)

def go(duo, side, pose, flip, gap, lift=0.0):
    x, r = grasp(pose, flip, lift); duo.to(**{side: (x, r, gap)})

def flip_for(side, i, poses):
    """Use one wrist orientation for the pick and every later pose of a stick."""
    best = None
    for flip in (False, True):
        q = np.array(HOME); cost = 0
        try:
            for pose, lift in ((g.start_pose(i), 120), (g.start_pose(i), 0), *poses):
                x, r = grasp(pose, flip, lift); n = solve(side, x, r, q); cost += np.abs(n - q).max(); q = n
        except ValueError as e:
            why = e; continue
        if best is None or cost < best[0]: best = (cost, flip)
    if best is None: raise ValueError(f"stick {i} {side}: {why}")
    return best[1]

HELD, FAR, LAST = 0, 2, 1
BOWL_YAW = 0.0

def actions():
    d = Duo()
    high = about_cup(HELD, 8.0)
    f = flip_for("left", HELD, [(high, 60), (high, 3)])
    pick(d, "left", HELD, f)
    go(d, "left", high, f, GRIP, 60); go(d, "left", high, f, GRIP, 3.0); d.hold(2)
    yield d.flush()
    p = about_cup(FAR, 5.0)
    k = flip_for("right", FAR, [(p, 60), (p, 1)])
    pick(d, "right", FAR, k)
    for gap, z, n in ((GRIP, 60, 1), (GRIP, 12, 1), (GRIP, 1, 2), (FREE, 1, 0), (FREE, 60, 0)): go(d, "right", p, k, gap, z); d.hold(n)
    yield d.flush()
    p = about_cup(LAST, 3.5)
    out = np.array([*g.frame(LAST)[0], 0]) * 85
    k = flip_for("right", LAST, [(shifted(p, out), 60), (p, 5)])
    pick(d, "right", LAST, k)
    for s, z, n in ((1, 60, 1), (1, 5, 2), (0.45, 5, 0), (0, 5, 2), (0, 0.5, 1)): go(d, "right", shifted(p, out * s), k, GRIP, z); d.hold(n)
    go(d, "right", p, k, FREE, 0.5); go(d, "right", p, k, FREE, 60); d.to(right="home")
    yield d.flush()
    for a, z in ((5.0, 2.0), (2.5, 1.0), (0.5, 0.5), (0.0, 1.0)): go(d, "left", about_cup(HELD, a), f, GRIP, z)
    d.hold(2)
    low = about_cup(HELD, 0.0)
    go(d, "left", low, f, FREE, 1.0); go(d, "left", low, f, FREE, 60)
    yield d.flush()
    b0 = np.array([*g.BOWL0, 31.0]); top = g.CUP_H + g.W + g.SLOPE * (g.T_CUP - g.CUP_TOP) + 4.0
    b1 = np.array([*g.CENTER, 31.0 + top])
    r = down(BOWL_YAW)
    for x, w, n in ((b0 + [0, 0, 60], 93, 2), (b0, 93, 2), (b0, 74, 2), (b0 + [0, 0, 100], 74, 1), (b1 + [0, 0, 40], 74, 2),
                    (b1 + [0, 0, 6], 74, 1), (b1, 74, 2), (b1, 93, 1), (b1 + [0, 0, 50], 93, 0)):
        d.to(left=(x, r, w)); d.hold(n)
    d.to(left="home")
    yield d.flush()
