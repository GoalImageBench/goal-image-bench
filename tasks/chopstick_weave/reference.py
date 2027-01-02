"""Set out the cups. In each storey hold the first chopstick up, lay the others round the ring and lower it onto the last."""

import layout as g
import numpy as np
from arms import HOME, Duo, R, down, solve

GRIP, FREE, PART = 3.0, 36.0, 18.0
DEEP = 12.0  # TCP above the axis of the chopstick, mm, and a little more for a tilted tool
# For each storey: the chopstick that is held up, those laid on it one after the other, the last one pushed in under it
ORDER = (3, 2, 1, 0), (6, 7, 4, 5), (8, 11, 10, 9)
HANDS = ("left", "right"), ("right", "left"), ("left", "right")  # the hand that holds, the hand that lays
RAISE = 8.0, 8.0, 10.0  # degrees, inner end of the held chopstick while the ring is open
ASIDE = 40.0, 30.0, 40.0  # the last chopstick comes in from this far beside its place, mm
CLIMB = 110.0, 150.0, 190.0, 170.0  # above the table on the way to the ring, and with the ivory chopsticks
OVER = 40.0, 35.0, 75.0  # above its place at the ring
AWAY = 0.0, 60.0, 0.0  # a laid chopstick first comes down from this far outside along its own line, clear of the other hand
IN, LAY = (7.0, 12.0, 7.0), -1.0  # height of the last chopstick on its way in, and of every release. The hand stops 2 mm high
# Grasp from the middle towards the banded end
OFF = (-65.0, 50.0, 50.0, 0.0, 102.0, 0.0, 102.0, 102.0, 70.0, 70.0, 70.0, 70.0, -50.0, -50.0)
PITCH = (0, 10, -10, 20, -20)
CUP_Z, CUP_GRIP = 44.0, 44.0
# Horizontal offsets of the drop points, mm. They make up for friction in the joint drives.
CUP_TRIM = (4.0, 6.0), (-5.5, 1.5), (-5.0, 8.0), (3.0, 7.5)
TRIM = (
    *((1.0, -0.5), (0.0, 0.0), (0.5, 0.0), (2.0, 1.5)),
    *((0.0, 0.0), (-1.0, 1.0), (-2.5, 0.0), (-2.0, 2.5)),
    *((0.0, 0.0), (0.0, 3.5), (0.5, -2.0), (-0.5, -2.0)),
)


def raised():
    """Extra angle of every chopstick while the held one of its storey is up. Each lies on the one before it."""
    up = {}
    for s, (held, *laid) in enumerate(ORDER):
        ratio = (g.SEAT[s] - g.RIN[s]) / (g.SEAT[s] + g.RIN[s])
        up |= {k: RAISE[s] * ratio**j for j, k in enumerate((held, *laid))}
    return up


UP = raised()


def about_seat(i, extra):
    """Drop pose of chopstick i with its inner end raised by `extra` degrees about its seat."""
    p, q = g.stick_pose(i)
    d, _ = g.frame(i)
    t = g.SEAT[i // g.N]
    piv = np.array([*g.axis_point(i, t), g.height(i, t)])
    r = R.from_rotvec(np.deg2rad(extra) * np.cross([0, 0, 1], d))
    return piv + r.apply(np.array(p) - piv) + [*TRIM[i], 0], r * q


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
        self.start = s = g.start_pose(i) if i < len(g.START) else g.pair_start(i - len(g.START))

        def path(tool):
            self.tool, self.deep = down(*tool), DEEP + abs(tool[1]) / 10
            return [self.tcp(pose, lift) for pose, lift in ((s, 50), (s, 0), (s, CLIMB[i // g.N]), *targets)]

        path(easiest(side, [(y, b) for b in PITCH for y in (90, -90)], path, f"stick{i}"))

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
        self.go(s, GRIP, CLIMB[self.i // g.N])


def shifted(pose, v):
    return np.asarray(pose[0]) + v, pose[1]


def cup_path(side, k):
    """Take cup k by its foot and set it down in the ring."""
    a, b = np.array([*g.CUPS0[k], CUP_Z]), np.array([*(g.cup(k) + CUP_TRIM[k]), CUP_Z])
    way = (a + [0, 0, 60], a, a + [0, 0, 45], b + [0, 0, 45], b, b + [0, 0, 50])
    tools = [(y, c) for c in (0, 15) for y in range(-180, 180, 45)]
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


def both(duo, *paths):
    paths = [list(p) for p in paths]
    for i in range(max(map(len, paths))):
        now = {}
        for p in paths:
            now |= p[i] if i < len(p) else {}
        duo.to(**now)


def storey(d, s):
    """One closed ring. Yields after every chopstick."""
    (held, *laid), (holds, lays) = ORDER[s], HANDS[s]
    high, *low = (about_seat(held, a * RAISE[s]) for a in (1, 0.6, 0.3, 0.06, 0))
    hold = Hand(d, holds, held, [(high, 45), (high, 2)])
    hold.pick()
    hold.go(high, GRIP, 45)
    hold.go(high, GRIP, 2, 3)
    yield d.flush()

    for k in laid:
        p = about_seat(k, UP[k])
        out = np.array([*g.frame(k)[1], 0]) * (ASIDE[s] if k == laid[-1] else 0)
        near = shifted(p, out)
        far = shifted(near, AWAY[s] * np.array([*g.frame(k)[0], 0]))
        h = Hand(d, lays, k, [(far, OVER[s]), (near, OVER[s]), (near, IN[s]), (p, IN[s]), (p, LAY), (p, OVER[s])])
        h.pick()
        for pose, gap, z, n in (
            (far, GRIP, OVER[s], 0),
            (near, GRIP, OVER[s], 1),
            (near, GRIP, 25, 1),
            (near, GRIP, IN[s], 1),
            (p, GRIP, IN[s], 1),
            (p, GRIP, LAY, 2),
            (p, FREE, LAY, 1),
            (p, FREE, OVER[s], 0),
        ):
            h.go(pose, gap, z, n)
        d.to(**{lays: "home"})
        yield d.flush()

    for p in low:
        hold.go(p, GRIP, LAY)
    d.hold(2)
    hold.go(p, FREE, LAY, 1)
    hold.go(p, FREE, 45)
    d.to(**{holds: "home"})
    yield d.flush()


def actions():
    d = Duo()
    both(d, cup_path("left", 3), cup_path("right", 1))
    both(d, cup_path("left", 0), [dict(right="home")])
    yield d.flush()
    both(d, cup_path("right", 2), [dict(left="home")])
    d.to(right="home")
    yield d.flush()
    for s in range(g.STOREYS):
        yield from storey(d, s)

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
        h = Hand(d, "left", len(g.START) + k, [(p, 25), (p, 1), (p, 25)])
        h.pick()
        for gap, z, n in ((GRIP, 25, 1), (GRIP, 4, 1), (GRIP, 1, 2), (PART, 1, 1), (PART, 25, 0)):
            h.go(p, gap, z, n)
    d.to(left="home")
    yield d.flush()

    a, b = np.array([*g.SAKE0, 24.0]), np.array([*g.CENTER, g.BOWL_Z + g.RIM + g.W + 24.0])
    off = R.from_euler("z", -40, degrees=True).apply([90, 0, 0])  # between the open fingers, towards the arm
    way = (a + [0, 0, 100], a, a + [0, 0, 150], b + [0, 0, 20], b, b + off)
    r = down(*easiest("right", [(50, 0), (-130, 0)], lambda t: [(x, down(*t)) for x in way], "sake"))
    steps = (
        (a + [0, 0, 100], 80, 0),
        (a + [0, 0, 20], 80, 1),
        (a, 80, 3),
        (a, 38, 2),
        (a + [0, 0, 150], 38, 0),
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
