"""Open-loop reference. Every grasp is defined on the stone and carried to its place in the cairn."""

import layout as g
import numpy as np
import stones as st
from arms import HOME, Duo, R, solve

CLEAR = 10.0  # mm of air on each side before closing
HIGH = 42.0  # mm above the seat, close to the top of the arms' reach
SQUEEZE = 7.0  # mm of commanded overlap, about 17 N per pad

# arm, approach tilt from the stone's own vertical towards local x (degrees), TCP offset from the
# centre of mass along local x and along the approach axis (mm)
GRASP = {
    "neck_l": ("left", -32.0, 0.0, 0.0),
    "slab_l": ("right", 25.0, -42.0, -12.5),
    "weight_l": ("left", -32.0, 0.0, 0.0),
    "neck_r": ("right", 32.0, 0.0, 0.0),
    "slab_r": ("left", -25.0, 42.0, -12.5),
    "weight_r": ("right", 32.0, 0.0, 0.0),
    "base_r": ("right", 0.0, 0.0, -12.0),
    "span": ("left", 10.0, 0.0, -8.5),
    "cap": ("right", 15.0, 0.0, -8.5),
}
# Drop points in mm. They make up for friction in the joint drives.
TRIM = {k: np.zeros(3) for k in GRASP}


def jaw(name):
    a, b = st.facet(name, "a"), st.facet(name, "b")
    c = a[0] - b[0]
    return c / np.linalg.norm(c), a, b


def grasp(name, flip):
    """TCP in the stone frame, width between the flats."""
    _, beta, along, deep = GRASP[name]
    c, a, b = jaw(name)
    t = np.deg2rad(beta)
    z = np.array([np.sin(t), 0, -np.cos(t)])
    z = z - (z @ c) * c
    z /= np.linalg.norm(z)
    x = -c if flip else c
    rot = R.from_matrix(np.column_stack((x, np.cross(z, x), z)))
    com = st.inertia(name)[1]
    q = com + along * np.array([1.0, 0, 0]) + deep * z
    # Centre the jaws between the two flats along the closing axis.
    s = [(h - n @ q) / (n @ c) for n, h in (a, b)]
    return q + c * (s[0] + s[1]) / 2, rot, s[0] - s[1]


def tcp(name, pose, flip):
    p, r, w = grasp(name, flip)
    return np.asarray(pose[0]) + pose[1].apply(p), pose[1] * r, w


class Hands(Duo):
    def __init__(self):
        super().__init__()
        self.start, self.goal = g.opening(), g.bridge()
        self.flip = {}

    def turn(self, name):
        """The half turn of the wrist that needs the least joint travel for the whole move."""
        arm, best = GRASP[name][0], None
        for flip in (False, True):
            q, cost = np.array(HOME), 0.0
            try:
                for pose, lift in ((self.start, 70), (self.start, 0), (self.goal, HIGH), (self.goal, 0)):
                    x, r, _ = tcp(name, pose[name], flip)
                    n = solve(arm, x + [0, 0, lift], r, q)
                    cost, q = cost + np.abs(n - q).max(), n
            except ValueError as e:
                why = e
                continue
            if best is None or cost < best[0]:
                best = (cost, flip)
        if best is None:
            raise ValueError(f"{name}: {why}")
        self.flip[name] = best[1]

    def at(self, name, pose, lift, closed, wait=0, shift=(0, 0, 0)):
        x, r, w = tcp(name, pose[name], self.flip[name])
        gap = w - SQUEEZE if closed else min(93.0, w + 2 * CLEAR)
        self.to(**{GRASP[name][0]: (x + [0, 0, lift] + np.asarray(shift, float), r, gap)})
        self.hold(wait)

    def weigh(self, name, share):
        """Support this share of the stone's weight in the joint targets."""
        arm = GRASP[name][0]
        p, r, _ = grasp(name, self.flip[name])
        kg, com = st.inertia(name)
        self.load[arm] = (kg * share, tuple(r.inv().apply(com - p)))

    def pick(self, name, via=None):
        self.turn(name)
        if via:  # round the counterweight instead of over it
            _, rot, w = tcp(name, self.start[name], self.flip[name])
            self.to(**{GRASP[name][0]: (np.array(via, float), rot, min(93.0, w + 2 * CLEAR))})
        self.at(name, self.start, 90, False)
        self.at(name, self.start, 25, False, 1)
        self.at(name, self.start, 0, False, 2)
        self.at(name, self.start, 0, True, 2)
        self.weigh(name, 1)
        self.at(name, self.start, 25, True, 1)
        self.at(name, self.start, 90, True)

    def place(self, name, high=HIGH):
        t = TRIM[name]
        self.at(name, self.goal, high, True, 2, t)
        self.at(name, self.goal, 10, True, 2, t)
        self.at(name, self.goal, 3, True, 1, t)
        self.at(name, self.goal, 0.3, True, 1, t)

    def leave(self, name, high=HIGH):
        t = TRIM[name]
        for share in (0.5, 0.0):
            self.weigh(name, share)
            self.at(name, self.goal, 0, True, 0, t)
        self.at(name, self.goal, 0, False, 1, t)
        self.at(name, self.goal, high, False, 0, t)


def actions():
    d = Hands()
    d.pick("base_r", via=(200, -150, 170))
    d.place("base_r")
    d.leave("base_r")
    d.to(right="home")
    yield d.flush()
    for k in ("_l", "_r"):
        own = GRASP["neck" + k][0]  # the arm on the outside of this half
        other = GRASP["slab" + k][0]
        d.pick("neck" + k)
        d.place("neck" + k)
        d.leave("neck" + k)
        d.to(**{own: "home"})
        yield d.flush()
        d.pick("slab" + k)
        d.place("slab" + k)
        d.hold(1)
        yield d.flush()
        # The slab tips over by itself. One hand keeps it level until the counterweight is down.
        d.pick("weight" + k)
        d.place("weight" + k)
        d.leave("weight" + k)
        d.to(**{own: "home"})
        yield d.flush()
        d.leave("slab" + k)
        d.to(**{other: "home"})
        yield d.flush()
    for name in ("span", "cap"):
        d.pick(name)
        d.place(name)
        d.leave(name)
        d.to(**{GRASP[name][0]: "home"})
        yield d.flush()
