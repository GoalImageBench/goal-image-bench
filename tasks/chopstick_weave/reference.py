"""Set out the cups, hold the first chopstick up, lay the others round the ring and close it underneath."""

import layout as g
import numpy as np
from arms import HOME, Duo, R, down, solve

GRIP, FREE = 3.0, 36.0
DEEP = 11.0  # TCP above the axis of the chopstick, mm, and a little more for a tilted tool
RAISE = 9.0  # degrees, inner end of the first chopstick while the ring is open
HELD, LAST = 0, 1
RIGHT = (4, 3, 2)  # laid on the held chopstick one after the other
OFF = {0: 56.0, 1: 50.0, 2: 42.0, 3: 42.0, 4: 30.0, 5: 0.0, 6: 0.0}  # grasp from the middle towards the banded end
CUPS = dict(left=(4, 0), right=(3, 2, 1))
CUP_Z, CUP_GRIP = 44.0, 44.0
# Horizontal offsets of the drop points, mm. They make up for friction in the joint drives.
CUP_TRIM = {0: (5.0, 4.0), 1: (-1.5, 0.0), 2: (-1.5, 1.5), 3: (-5.5, 5.5), 4: (5.5, 5.5)}
TRIM = {1: (-1.0, 0.0), 2: (-2.5, -2.5), 3: (-1.0, -4.0), 4: (3.0, -4.0)}


def raised():
    """Extra angle of every chopstick while the first one is held up. Each lies on the next one."""
    ratio = (g.T_OUT - g.CROSS) / (g.T_OUT + g.CROSS)
    up = {HELD: RAISE}
    for k, below in zip((*RIGHT, LAST), (HELD, *RIGHT), strict=True):
        up[k] = up[below] * ratio
    return up


UP = raised()


def about_cup(i, extra):
    """Goal pose of chopstick i with its inner end raised by `extra` degrees about its banded end."""
    p, q = g.stick_pose(i)
    d, _ = g.frame(i)
    piv = np.array([*g.axis_point(i, g.T_OUT), g.CUP_H + g.W / 2])
    r = R.from_rotvec(np.deg2rad(extra) * np.cross([0, 0, 1], d))
    return piv + r.apply(np.array(p) - piv), r * q


def easiest(side, tools, path, name):
    """The tool rotation whose whole path needs the least joint travel. path(tool) lists TCP poses."""
    best = None
    for tool in tools:
        q, cost = np.array(HOME), 0.0
        try:
            for x, r in path(tool):
                n = solve(side, x, r, q)
                cost, q = cost + np.abs(n - q).max(), n
        except ValueError as e:
            why = e
            continue
        cost += abs(tool[1]) / 20  # an upright tool keeps the finger tips off the table
        if best is None or cost < best[0]:
            best = cost, tool
    if best is None:
        raise ValueError(f"{name} {side}: {why}")
    return best[1]


class Hand:
    """One arm with a chopstick: how it is held and where the hand goes for a pose of the chopstick."""

    def __init__(self, duo, side, i, targets):
        self.duo, self.side, self.i = duo, side, i
        self.start = s = g.start_pose(i) if i < g.N else g.pair_start(i - g.N)

        def path(tool):
            self.tool, self.deep = down(*tool), DEEP + abs(tool[1]) / 10
            return [self.tcp(pose, lift) for pose, lift in ((s, 50), (s, 0), (s, CLIMB[i]), *targets)]

        path(easiest(side, [(y, b) for b in PITCH[i] for y in (90, -90)], path, f"stick{i}"))

    def tcp(self, pose, lift=0.0):
        p, q = np.asarray(pose[0], float), pose[1]
        return p + q.apply([OFF[self.i], 0, self.deep]) + [0, 0, lift], q * self.tool

    def go(self, pose, gap, lift=0.0, wait=0):
        self.duo.to(**{self.side: (*self.tcp(pose, lift), gap)})
        self.duo.hold(wait)

    def pick(self):
        s = self.start
        self.go(s, FREE, 50)
        self.go(s, FREE, 25, 1)
        self.go(s, FREE, 0, 2)
        self.go(s, GRIP, 0, 1)
        self.go(s, GRIP, CLIMB[self.i])


PITCH = dict.fromkeys(range(7), (0, 10, -10, 20, -20))
CLIMB = {0: 110, 1: 170, 2: 110, 3: 50, 4: 110, 5: 110, 6: 110}  # mm above the table on the way to the ring
LIFT = {4: 25.0}  # the back left is close to the end of the right arm's reach


def shifted(pose, v):
    return np.asarray(pose[0]) + v, pose[1]


CUP_PITCH = {4: (15,), 3: (0, 15)}


def cup_path(side, k):
    """Take cup k by its foot and set it down in the ring."""
    a, b = np.array([*g.CUPS0[k], CUP_Z]), np.array([*(g.cup(k) + CUP_TRIM[k]), CUP_Z])
    way = (a + [0, 0, 60], a, a + [0, 0, 45], b + [0, 0, 45], b, b + [0, 0, 50])
    tools = [(y, c) for c in CUP_PITCH.get(k, (0,)) for y in CUP_YAW[k]]
    r = down(*easiest(side, tools, lambda t: [(x, down(*t)) for x in way], f"cup{k}"))
    steps = (
        (a + [0, 0, 60], 93, 1),
        (a, 93, 4),
        (a, CUP_GRIP, 2),
        (a + [0, 0, 45], CUP_GRIP, 1),
        (b + [0, 0, 45], CUP_GRIP, 1),
        (b + [0, 0, 1], CUP_GRIP, 4),
        (b, 93, 2),
        (b + [0, 0, 50], 93, 1),
    )
    for x, w, n in steps:
        yield from [{side: (x, r, w)}] * n


CUP_YAW = {0: (90, -90), 1: (0, 180, 45, -135), 2: (0, 180), 3: (0, 180), 4: (-45, 135)}


def both(duo, *paths):
    paths = [list(p) for p in paths]
    for i in range(max(map(len, paths))):
        now = {}
        for p in paths:
            now |= p[i] if i < len(p) else {}
        duo.to(**now)


def actions():
    d = Duo()
    both(d, cup_path("left", 4), cup_path("right", 2))
    both(d, cup_path("left", 0), [dict(right="home")])
    yield d.flush()
    both(d, cup_path("right", 3), [dict(left="home")])
    both(d, cup_path("right", 1))
    d.to(right="home")
    yield d.flush()

    high = about_cup(HELD, UP[HELD])
    hold = Hand(d, "left", HELD, [(high, 45), (high, 2)])
    hold.pick()
    hold.go(high, GRIP, 45)
    hold.go(high, GRIP, 2, 3)
    yield d.flush()

    for k in RIGHT:
        p, up = shifted(about_cup(k, UP[k]), [*TRIM[k], 0]), LIFT.get(k, 40.0)
        h = Hand(d, "right", k, [(p, up), (p, 1), (p, up)])
        h.pick()
        h.go(p, GRIP, up, 1)
        h.go(p, GRIP, 8, 1)
        h.go(p, GRIP, 0.8, 2)
        h.go(p, FREE, 0.8, 1)
        h.go(p, FREE, up)
        yield d.flush()

    p = shifted(about_cup(LAST, UP[LAST] + 1.5), [*TRIM[LAST], 0])
    out = p[1].apply([92, 0, 0])  # slides in along its own axis, from outside the raised chopstick
    h = Hand(d, "right", LAST, [(shifted(p, out), 60), (shifted(p, out), 4), (p, 4), (p, 40)])
    h.pick()
    for s, z, n in ((1, 60, 1), (1, 4, 2), (0.6, 4, 0), (0.25, 4, 0), (0, 4, 2), (0, 0.5, 1)):
        h.go(shifted(p, out * s), GRIP, z, n)
    h.go(p, FREE, 0.5, 1)
    h.go(p, FREE, 40)
    h.go(shifted(p, out), FREE, 60)
    d.to(right="home")
    yield d.flush()

    for a, z in ((0.6, 1.5), (0.3, 1.0), (0.06, 0.6), (0.0, 0.6)):
        hold.go(about_cup(HELD, a * RAISE), GRIP, z)
    d.hold(2)
    low = about_cup(HELD, 0.0)
    hold.go(low, FREE, 0.6, 1)
    hold.go(low, FREE, 45)
    yield d.flush()

    a, b = np.array([*g.BOWL0, 31.0]), np.array([*g.CENTER, g.BOWL_Z + 31.0])
    way = (a + [0, 0, 60], a, a + [0, 0, 90], b + [0, 0, 28], b)
    tools = [(y, c) for c in (0, 10, -10) for y in range(-180, 180, 30)]
    r = down(*easiest("left", tools, lambda t: [(x, down(*t)) for x in way], "bowl"))
    steps = (
        (a + [0, 0, 60], 93, 2),
        (a + [0, 0, 28], 93, 1),
        (a + [0, 0, 12], 93, 1),
        (a, 93, 3),
        (a, 72, 2),
        (a + [0, 0, 90], 72, 0),
        (b + [0, 0, 28], 72, 2),
        (b + [0, 0, 5], 72, 1),
        (b + [0, 0, 0.5], 72, 2),
        (b + [0, 0, 0.5], 93, 1),
        (b + [0, 0, 28], 93, 0),
    )
    for x, w, n in steps:
        d.to(left=(x, r, w))
        d.hold(n)
    for k in range(2):
        p = g.pair_pose(k)
        h = Hand(d, "left", g.N + k, [(p, 25), (p, 1), (p, 25)])
        h.pick()
        for gap, z, n in ((GRIP, 25, 1), (GRIP, 4, 1), (GRIP, 1, 2), (FREE, 1, 1), (FREE, 25, 0)):
            h.go(p, gap, z, n)
    d.to(left="home")
    yield d.flush()

    a, b = np.array([*g.SAKE0, 24.0]), np.array([*g.CENTER, g.BOWL_Z + g.RIM + g.W + 24.0])
    off = R.from_euler("z", -40, degrees=True).apply([90, 0, 0])  # between the open fingers, towards the arm
    way = (a + [0, 0, 60], a, a + [0, 0, 170], b + [0, 0, 20], b, b + off)
    r = down(*easiest("right", [(50, 0), (-130, 0)], lambda t: [(x, down(*t)) for x in way], "sake"))
    steps = (
        (a + [0, 0, 60], 80, 0),
        (a, 80, 3),
        (a, 38, 2),
        (a + [0, 0, 170], 38, 0),
        (b + [0, 0, 20], 38, 2),
        (b + [0, 0, 4], 38, 1),
        (b + [0, 0, 0.5], 38, 2),
        (b + [0, 0, 0.5], 80, 1),
        (b + off + [0, 0, 4], 80, 0),
    )
    for x, w, n in steps:
        d.to(right=(x, r, w))
        d.hold(n)
    d.to(right="home")
    yield d.flush()
