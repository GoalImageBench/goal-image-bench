"""Open-loop reference. Millimetres and degrees. Public move_j actions only."""

from itertools import zip_longest

import layout as L
import numpy as np
from arms import Duo, down

Z = L.TOP * 1000 + 14.0  # pad tips 1 mm above the board, below the middle of the wire
GRIP, FREE = 0.0, 30.0
CARRY = 32.0  # clears two wires on top of each other
HOVER = 32.0
SLACK = 4.0  # left in every side wire
X, Y = [1000 * v for v in L.COLUMNS], [1000 * v for v in L.ROWS]
STEP, FRONT, LOOP = 1000 * L.STEP, 1000 * L.FRONT, 1000 * L.NARROW
INSET = 7.0  # the pads hold the wire this far from its end
PARKED = 1000 * L.start()["red"][-1, 1] - INSET
FAR = FRONT + L.LONG * STEP - INSET  # where a front wire is held when it lies straight
PARKED_SIDE = 1000 * L.start()["brown"][-1, 0] + INSET
OUT = L.WIDE * STEP - 1000 * L.SIDE - INSET  # the same for a side wire

# A front wire is folded back with about half a turn of the wrist into the free strip on the side of the middle, so that its
# end lies in line with the wire that leads to it. The hand can then take it again near the tip.
TAKEN = [0.0, 1.5, 5.5, 9.0, 12.5]  # length that 0 to 4 crossings have taken up
# Distance of the pads from the tip when they fold the wire and when they take it again. Folded with a longer end, the last
# bit of wire hangs down and can buckle when it lands. Taken again closer to the tip, it can slip out.
HOLD, AGAIN = 10.0, 16.0
RECOIL = 3.0  # the end springs back by this much when it is let go
LAID = {1: -318.0, 2: -170.0}  # where the pads put it down, along y, by the side wire in front of which it is folded
TURN = {(1, 2): 172}  # half a turn is out of reach here


def turn(c, row):
    """The left wrist turns clockwise, the right one the other way."""
    return TURN.get((c, row), 180) * (-1 if c < 3 else 1)


def aside(c):
    """From a front wire to the middle of the free strip next to it, on the side of the middle. Orange leans into its strip."""
    return (X[c + 1] - X[c] if c < 3 else X[c - 1] - X[c]) / 2 + 7 * (c == 1)


def end(crossed):
    """Height of the wire end along y when the wire lies straight."""
    return FRONT + L.LONG * STEP - TAKEN[crossed]


def carry(yaw, *path, gap=FREE, leave=FREE, settle=False, over=False):
    """Take the wire at the first point, move it along the path and put it down at the last.

    Points are x, y, height above the grasp and yaw. `yaw` is the default. Jaws close along the yaw direction.
    `gap` and `leave` are the openings before the grasp and after the release. With `settle` the hand stops once more just
    above the wires, because it swings sideways by up to 11 mm on the way down. With `over` it comes straight down at the
    end and lets go 12 mm up, so that neither the wire nor the pads push the last side wire along.
    """
    pts = [(np.array(p[:2], float), CARRY if len(p) < 3 else p[2], yaw if len(p) < 4 else p[3]) for p in path]
    (a, _, first), (b, _, last) = pts[0], pts[-1]
    at = lambda p, z, w, gap: ((*p, Z + z), down(w), gap)
    yield from [at(a, HOVER, first, gap)] * 2  # let the arm settle before the pads go down beside the wire
    if settle:
        yield from [at(a, 13, first, gap)] * 2
    yield from [at(a, 0, first, gap)] * 2
    yield from [at(a, 0, first, GRIP)] * 2
    yield at(a, 20, first, GRIP)
    for p, z, w in pts[1:-1]:
        yield at(p, z, w, GRIP)
    u = b - pts[-2][0]
    u, low = u / np.linalg.norm(u), 12 if over else 3
    # Otherwise it comes down slowly while still pulling, so that no slack piles up under the hand.
    yield at(b + 6 * u, CARRY, last, GRIP) if over else at(b - 11 * u, 13, last, GRIP)
    yield from [at(b, low, last, GRIP)] * 2
    yield at(b, low, last, leave)
    yield at(b, HOVER, last, leave)


def unpark(c):
    x, s = X[c], -np.sign(X[c])  # the loop lies on this side
    return carry(
        0, (x, PARKED), (x + s * (LOOP + 4), FRONT - 10), (x + s * 14, FRONT + 33), (x - s * 5, FRONT + 78), (x - s * 4, 0),
        (x - s * 3, FAR - 35), (x, FAR), gap=26,
    )


def fold(c, row):
    x, y, w, g = X[c], LAID[row], turn(c, row), aside(c)
    return carry(
        0, (x, end(row) - HOLD), (x + 0.6 * g, FAR - 30, CARRY, 0.2 * w), (x + g, (y + FAR) / 2, CARRY, 0.55 * w),
        (x + g, y + 30, CARRY, 0.9 * w), (x + g, y, 0, w),
    )


def unfold(c, row, crossed):
    """Bring the wire over its lane before it crosses the next side wire, so that it does not lean into the free strip."""
    x, y, w, g = X[c], LAID[row], turn(c, row), aside(c)
    out = 6 * np.sign(g)
    along = np.radians(90 + w)  # direction of the end in the pads
    a = np.array([x + g, y]) + (HOLD - AGAIN - RECOIL) * np.array([np.cos(along), np.sin(along)])
    return carry(
        0, (*a, 0, w), (x + 0.6 * g, y + 40, CARRY, 0.6 * w), (x - out, max(y + 65, Y[row] - 25), CARRY, 0.25 * w),
        (x - out / 2, FAR - 35), (x, end(crossed) - AGAIN + 2), gap=24 if c == 1 else FREE, settle=True,
        over=crossed == len(Y),
    )


MEET = (X[2] + X[3]) / 2  # where the second arm takes over, in the middle lane


def near(r):
    s, y, v = L.side(r), Y[r], L.loop(r)
    return carry(
        90 * s, (s * PARKED_SIDE, y), (s * (PARKED_SIDE + 15), y + 46 * v), (s * (1000 * L.SIDE - 18), y + 46 * v), (s * 185, y + 18 * v),
        (MEET + s * 34, y), (MEET - s * 6, y),
    )


def far(r):
    """Take the end behind its tip. It has sprung back by 6 to 11 mm since the other hand let it go."""
    s, y = L.side(r), Y[r]
    return carry(-90 * s, (MEET + s * (6, 8, 6, 8)[r], y), (MEET - s * 47, y), (s * (35 - OUT), y), (s * (SLACK - OUT), y))


def both(d, left=(), right=()):
    """Run two paths side by side. An arm without a path waits at home, out of the way."""
    idle = [k for k, v in (("left", left), ("right", right)) if not v]
    for a, b in zip_longest(left, right):
        now = {k: v for k, v in (("left", a), ("right", b)) if v is not None}
        d.to(**now, **dict.fromkeys(idle, "home"))


def pairs(cols, front=False):
    """Columns that can be worked at the same time. The forearms need 230 mm between the hands.

    They meet over the front edge, so only one arm at a time puts wires down or takes them up there, the right one first.
    """
    if front:
        return [(None, c) for c in cols if c > 2] + [(c, None) for c in cols if c < 3]
    cols, out = sorted(cols), []
    for a in [c for c in cols if c < 3]:
        far = [c for c in cols if c > 2 and X[c] - X[a] > 230]
        b = max(far) if far else None
        cols.remove(a)
        if b is not None:
            cols.remove(b)
        out.append((a, b))
    return out + [(None, b) for b in cols]


def actions():
    d = Duo()
    state = {}  # "in" when the wire lies straight, or the side wire in front of which it is folded back
    rows = len(Y)
    for r in range(rows + 1):
        straight, back = {}, {}
        for c in range(6):
            under = r == rows or not L.OVER[r, c]
            if under and state.get(c) != "in":
                straight[c] = list(unfold(c, state[c], r) if c in state else unpark(c))
                state[c] = "in"
            elif not under and state.get(c) == "in":
                back[c], state[c] = list(fold(c, r)), r
        for jobs in (straight, back):  # first straighten, so that no hand has to work next to a folded end
            for a, b in pairs(jobs, front=r > 1 or jobs is back):
                both(d, jobs.get(a, ()), jobs.get(b, ()))
                yield d.flush()
        if r < rows:
            one, two = ("left", "right") if L.side(r) < 0 else ("right", "left")
            both(d, **{one: list(near(r))})
            both(d, **{two: list(far(r))})
            yield d.flush()
    d.to(left="home", right="home")
    yield d.flush()
