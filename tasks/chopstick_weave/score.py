"""Grade the three woven rings by who carries whom. The whole assembly may stand anywhere on the table."""

from collections import Counter, deque

import numpy as np
from scipy.spatial.transform import Rotation

WINDOW = 15  # samples, half a second
ARMS = "left_", "right_"
SHARE = 0.7  # a bearing must be present in this share of the window
FORCE = 0.01  # N, all contacts of a pair of parts together
HALF = 115.0  # mm, half the length of a chopstick
REACH = 8.0  # mm, width of a chopstick. A tip can lie on another one although their axes just miss each other
N = 4
LEVEL = 15.0  # degrees
WEIGHTS = dict(
    ends=3, low=3, low_ring=7, middle=3, middle_ring=14, top=4, top_ring=26, bowl=15, pair=10, cup=15
)
RINGS = [[f"stick{N * s + i}" for i in range(N)] for s in range(3)]  # from the lowest storey to the top one
CUPS, PAIR = [f"cup{i}" for i in range(N)], ["pair0", "pair1"]
ORDER = [*RINGS, ["bowl"], PAIR, ["sake"]]  # every stage stands on the one before it


def turned(pose, v):
    return Rotation.from_quat(pose[3:]).apply(v)


def tilt(pose, axis=(0, 0, 1)):
    """Angle between a local axis and the world vertical, in degrees."""
    return float(np.degrees(np.arccos(np.clip(turned(pose, axis)[2], -1, 1))))


def ends(pose):
    r, c = turned(pose, [1, 0, 0]), np.array(pose[:3]) * 1000
    return c - HALF * r, c + HALF * r  # inner tip, banded end


def rise(upper, lower, side):
    """How far the axis of one chopstick passes above the other where they cross in plan. None when they miss each
    other by more than a width, or when the lower one does not point outwards to the given side: 1 left, -1 right of
    the upper one."""
    (a, b), (c, d) = ends(upper), ends(lower)
    u, v = (b - a)[:2], (d - c)[:2]
    if side * (u[0] * v[1] - u[1] * v[0]) < 1e-6 * np.linalg.norm(u) * np.linalg.norm(v):
        return None
    s, t = np.linalg.solve(np.column_stack((u, -v)), (c - a)[:2])
    m = REACH / (2 * HALF)
    if not (-m <= s <= 1 + m and -m <= t <= 1 + m):
        return None
    return (a + s * (b - a))[2] - (c + t * (d - c))[2]


def beneath(pose, point, name):
    """Whether a contact lies on the lower side of a part: more than 3 mm below the axis of a chopstick or below the
    middle of the bowl."""
    c, p = np.array(pose[:3]) * 1000, np.array(point) * 1000
    if name == "bowl":
        return bool(p[2] < (c + turned(pose, [0, 0, 18]))[2] - 3)
    r = turned(pose, [1, 0, 0])
    return bool(p[2] < (c + ((p - c) @ r) * r)[2] - 3)


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)
    marks = dict.fromkeys(WEIGHTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, components=marks)
    seen, force, push, busy = Counter(), Counter(), Counter(), set()
    for f in rows:
        load = Counter()
        for c in f["contacts"]:
            load[frozenset(c["bodies"])] += c["normal_N"]
            for k, other in (c["bodies"], c["bodies"][::-1]):
                if k.startswith(("stick", "pair", "bowl")) and beneath(f["poses"][k], c["xyz"], k):
                    push[other, k] += c["normal_N"]
        force += load
        for pair, newton in load.items():
            if newton >= FORCE:
                seen[pair] += 1
                if any(k.startswith(ARMS) for k in pair):
                    busy |= pair
    end, begin = rows[-1]["poses"], rows[0]["poses"]
    for k in end:
        dot = abs(float(np.dot(end[k][3:], begin[k][3:])))
        if np.linalg.norm(np.subtract(end[k][:3], begin[k][:3])) > 0.0015 or dot < 0.9998:
            busy.add(k)

    def touches(a, b):
        return seen[frozenset((a, b))] > 0

    def bears(a, b):
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    def free(*names):
        return not busy.intersection(names)

    def stands(cup):
        return tilt(end[cup]) < 3 and abs(end[cup][2]) < 0.003 and free(cup)

    def clear(name, *others):
        return not any(touches(name, k) for k in others)

    def propped(name, *supports):
        """Whether parts of a later stage, or the other ivory chopstick, hold this one up from the table, a cup or a hand
        with more force than its proper supports. A part that has only fallen onto the assembly, or leans against it,
        takes nothing away from what still stands."""
        at = next(i for i, stage in enumerate(ORDER) if name in stage)
        later = [k for stage in ORDER[at + (name not in PAIR) :] for k in stage if k != name]
        ground, last = {"world", *CUPS, *(k for pair in seen for k in pair if k.startswith(ARMS))}, 0
        while last != len(ground):
            last = len(ground)
            ground |= {k for k in later if any(touches(k, g) for g in ground)}
        return sum(push[k, name] for k in later if k in ground) > sum(
            force[frozenset((name, k))] for k in supports
        )

    def lies(k, below, side):
        """Chopstick k rests on another one, with the right one on top and turned the right way."""
        high = rise(end[k], end[below], side)
        return bool(high is not None and high > 4 and bears(k, below) and free(k, below))

    own = {}  # the cup under the banded end of each chopstick of the lowest storey
    for i, k in enumerate(RINGS[0]):
        tip = ends(end[k])[1][:2]
        near = [c for c in CUPS if bears(k, c) and np.linalg.norm(tip - np.array(end[c][:2]) * 1000) < 35]
        if len(near) == 1 and stands(near[0]) and free(k) and not propped(k, RINGS[0][(i + 1) % N]):
            if clear(k, "world", *(c for c in CUPS if c != near[0])):
                own[k] = near[0]
    shared = Counter(own.values())
    own = {k: c for k, c in own.items() if shared[c] == 1}
    low = [
        k in own and lies(k, RINGS[0][(i + 1) % N], 1) and clear(k, RINGS[0][(i + 2) % N])
        for i, k in enumerate(RINGS[0])
    ]
    built = [low]
    for s in (1, 2):
        # Each chopstick rests on its own one of the storey below and on the next one of its storey, which lies on the
        # other side than below. It touches no second chopstick below, not the opposite one and no cup.
        below, ring, side = RINGS[s - 1], RINGS[s], (-1) ** s
        built.append(
            [
                all(built[-1])
                and lies(k, below[i], side)
                and lies(k, ring[(i + side) % N], side)
                and clear(k, "world", *CUPS, *(x for x in below if x != below[i]), ring[(i + 2) % N])
                and not propped(k, ring[(i + side) % N])
                for i, k in enumerate(ring)
            ]
        )
    _, middle, top = built
    bowl = (
        all(top)
        and free("bowl")
        and tilt(end["bowl"]) < LEVEL
        and sum(bears("bowl", k) for k in RINGS[2]) >= 2
        and clear("bowl", "world", *CUPS, *RINGS[0], *RINGS[1])
        and not propped("bowl", *RINGS[2])
    )
    laid = [
        bowl
        and free(k)
        and bears(k, "bowl")
        and abs(tilt(end[k], (1, 0, 0)) - 90) < LEVEL
        and clear(k, "world", *CUPS, *sum(RINGS, []))
        and not propped(k, "bowl")
        for k in PAIR
    ]
    a, b = (turned(end[k], [1, 0, 0]) for k in PAIR)
    side_by_side = bool(all(laid) and abs(a @ b) > np.cos(np.radians(20)))
    cup = (
        side_by_side
        and free("sake")
        and tilt(end["sake"]) < LEVEL
        and all(bears("sake", k) for k in PAIR)
        and clear("sake", "world", "bowl", *CUPS, *sum(RINGS, []))
    )
    marks = dict(
        ends=len(own) / N,
        low=sum(low) / N,
        low_ring=float(all(low)),
        middle=sum(middle) / N,
        middle_ring=float(all(middle)),
        top=sum(top) / N,
        top_ring=float(all(top)),
        bowl=float(bowl),
        pair=(sum(laid) + side_by_side) / 3,
        cup=float(cup),
    )
    total = sum(WEIGHTS[k] * v for k, v in marks.items())
    return dict(progress=float(total / 100), components=marks, on_cup=sorted(own))
