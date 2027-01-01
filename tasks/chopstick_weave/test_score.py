"""Edit the final half second of a reference recording and score outcomes that look close but are wrong.

usage: python tasks/chopstick_weave/test_score.py REFERENCE_DIR   (a directory that holds frames.jsonl)
"""

import copy
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0, str(Path(__file__).parent))
from score import score

rows = [json.loads(line) for line in open(Path(sys.argv[1]) / "frames.jsonl")]
tail = rows[-20:]
bad = []


def check(name, edit, low, high):
    frames = copy.deepcopy(tail)
    for i, f in enumerate(frames):
        edit(f, i)
    got = score(frames, {})["progress"]
    ok = low - 1e-9 <= got <= high + 1e-9
    print(f"{'ok  ' if ok else 'FAIL'} {got:.2f}  {name}")
    if not ok:
        bad.append(name)


def drop(a, b):
    def edit(f, i):
        f["contacts"] = [c for c in f["contacts"] if set(c["bodies"]) != {a, b}]

    return edit


def touch(a, b, height=0.0):
    """A contact between two parts, at the given height above the middle of the first one (mm), or of the second when the first is a hand."""

    def edit(f, i):
        x, y, z = f["poses"][a if a in f["poses"] else b][:3]
        f["contacts"].append(dict(bodies=[a, b], normal_N=1.0, xyz=[x, y, z + height / 1000]))

    return edit


def swap(a, b):
    m = {a: b, b: a}

    def edit(f, i):
        f["poses"] = {m.get(k, k): v for k, v in f["poses"].items()}
        for c in f["contacts"]:
            c["bodies"] = [m.get(k, k) for k in c["bodies"]]

    return edit


def turn(name, axis, deg):
    def edit(f, i):
        p = f["poses"][name]
        p[3:] = (R.from_quat(p[3:]) * R.from_euler(axis, deg, degrees=True)).as_quat().tolist()

    return edit


def pulled(name, mm):
    """Slide a chopstick outwards along its axis, so that its inner tip reaches less far over the next one."""

    def edit(f, i):
        p = f["poses"][name]
        p[:3] = (np.array(p[:3]) + R.from_quat(p[3:]).apply([mm / 1000, 0, 0])).tolist()

    return edit


def carried(f, i):
    r = R.from_euler("z", 57, degrees=True)
    for p in f["poses"].values():
        p[:3] = (r.apply(p[:3]) + [0.04, 0.03, 0]).tolist()
        p[3:] = (r * R.from_quat(p[3:])).as_quat().tolist()


def both(*edits):
    def edit(f, i):
        for e in edits:
            e(f, i)

    return edit


def reverse(a, b):
    """The other chopstick lies on top at one crossing: exchange their heights there."""

    def edit(f, _):
        f["poses"][a][2] -= 0.009
        f["poses"][b][2] += 0.009

    return edit


def mirrored(f, i):
    """The whole scene seen in a mirror that stands along y."""
    for p in f["poses"].values():
        p[0] = -p[0]
        x, y, z, w = p[3:]
        # Mirror the rotation, then turn the part half a turn about its own vertical so that its +x end
        # stays the banded one.
        p[3:] = (R.from_quat([x, -y, -z, w]) * R.from_euler("z", 180, degrees=True)).as_quat().tolist()


def same_hand(upper):
    """The given storey turns the same way round as the one below: mirror each of its chopsticks across the lower one."""

    def edit(f, _):
        p = f["poses"]
        centre = np.mean([p[k][:2] for k in LOW], axis=0)
        for k, below in zip(RINGS[upper], RINGS[upper - 1]):
            d = R.from_quat(p[below][3:]).apply([1, 0, 0])[:2]
            d /= np.linalg.norm(d)
            axis = R.from_quat(p[k][3:]).apply([1, 0, 0])
            axis[:2] -= 2 * (axis[:2] @ d) * d
            p[k][:2] = (p[k][:2] - 2 * ((p[k][:2] - centre) @ d) * d).tolist()
            p[k][3:] = R.align_vectors([axis], [[1, 0, 0]])[0].as_quat().tolist()

    return edit


def quarter(ring):
    """Every chopstick of a storey in the place of the next one."""
    a, b, c, d = ring
    return both(swap(a, b), swap(b, c), swap(c, d))


def missing(name):
    """The part lies on the table beside the assembly and touches nothing else."""

    def edit(f, i):
        f["poses"][name] = [0.4, 0.2, 0.004, 0, 0, 0, 1]
        f["contacts"] = [c for c in f["contacts"] if name not in c["bodies"]]
        f["contacts"].append(dict(bodies=[name, "world"], normal_N=1.0, xyz=[0.4, 0.2, 0]))

    return edit


def without(*names):
    return both(*(missing(n) for n in names))


def fallen(name, pose, *contacts, drift=0.0):
    """The part lies elsewhere: its pose and its contacts (other part, force in N, point). Lengths in m. The states come
    from simulations in which this part fell from the finished assembly."""

    def edit(f, i):
        f["poses"][name] = [pose[0] + drift * i, *pose[1:]]
        f["contacts"] = [c for c in f["contacts"] if name not in c["bodies"]]
        f["contacts"] += [dict(bodies=[name, b], normal_N=n, xyz=list(x)) for b, n, x in contacts]

    return edit


def prop(name, stick, newton, side=-1):
    """The part stands on the table and pushes a chopstick from below (or presses on it from above)."""

    def edit(f, i):
        x, y, z = f["poses"][stick][:3]
        missing(name)(f, i)
        f["contacts"].append(dict(bodies=[name, stick], normal_N=newton, xyz=[x, y, z + side * 0.004]))

    return edit


LOAD = ("bowl", "pair0", "pair1", "sake")
RINGS = LOW, MIDDLE, TOP = [[f"stick{4 * s + i}" for i in range(4)] for s in range(3)]
NAMES = "lowest", "middle", "top"
HELD = "left_yam_tip_left"
# What is left when something is wrong in the lowest, the middle or the top storey.
RANGE = (0, 0.06), (0.13, 0.16), (0.30, 0.34)
# How far a chopstick of each storey can be pulled out with its tip still on the next one, and how far is too much.
PULL = (19, 29), (17, 27), (32, 42)

check("reference", lambda f, i: None, 1, 1)
check("whole assembly moved 50 mm and turned 57 degrees", carried, 1, 1)
check("the two ivory chopsticks exchanged", swap("pair0", "pair1"), 1, 1)
check("two cups of the ring exchanged", swap("cup0", "cup3"), 1, 1)
check("one top chopstick also brushes the lowest storey", touch("stick8", "stick1"), 1, 1)
check("mirror image of the whole assembly", mirrored, 0, 0.03)
check("middle storey woven the same way round as the lowest one", same_hand(1), 0.13, 0.13)
check("top storey woven the same way round as the middle one", same_hand(2), 0.30, 0.30)
for s, (ring, name, part, pull) in enumerate(zip(RINGS, NAMES, RANGE, PULL)):
    for i, k in enumerate(ring):
        check(f"{name} chopstick {i} with its tip just on the next one", pulled(k, pull[0]), 1, 1)
        check(f"{name} chopstick {i} pulled out too far", pulled(k, pull[1]), *part)
        check(f"{name} crossing {i} reversed", reverse(k, ring[(i + (-1) ** s) % 4]), *part)
        if s:
            check(
                f"{name} chopstick {i} under the one that should carry it",
                reverse(k, RINGS[s - 1][i]),
                0,
                part[1],
            )
    a, b, c, d = ring
    check(f"{name}: two neighbours exchanged", swap(a, b), *part)
    check(f"{name}: two opposite ones exchanged", swap(a, c), *part)
    check(f"{name}: one crossing carries no load", drop(a, ring[(-1) ** s]), *part)
    check(f"{name}: one chopstick missing", missing(c), *part)
    check(f"{name}: one chopstick leans on the table", touch(a, "world"), *part)
    check(f"{name}: one chopstick still held", touch(HELD, d), *part)
    check(f"{name}: one chopstick reversed, banded end inside", turn(a, "z", 180), *part)
    if s:
        check(f"{name}: turned by a quarter", quarter(ring), *part)
        check(f"{name}: one chopstick leans on a cup", touch(a, "cup0"), *part)
        check(
            f"{name}: one chopstick lies on a second one of the storey below",
            touch(a, RINGS[s - 1][2]),
            *part,
        )
        check(
            f"{name}: one chopstick exchanged with the one that carries it",
            swap(a, RINGS[s - 1][0]),
            0,
            RANGE[s - 1][1],
        )
check("lowest chopstick lying on two cups", both(drop("stick0", "stick1"), touch("stick0", "cup1", -4)), *RANGE[0])
check("one cup still held", touch(HELD, "cup2"), 0, 0.06)
check("lowest storey only", without(*MIDDLE, *TOP, *LOAD), 0.13, 0.13)
check("two storeys only", without(*TOP, *LOAD), 0.30, 0.30)
check("three storeys, nothing on them", without(*LOAD), 0.60, 0.60)
check("three storeys and bowl", without(*LOAD[1:]), 0.75, 0.75)
check("one ivory chopstick and the small cup missing", without("pair1", "sake"), 0.783, 0.784)
check("small cup missing", missing("sake"), 0.85, 0.85)
check("small cup still held", touch("right_yam_tip_left", "sake"), 0.85, 0.85)
check("small cup standing in the bowl", touch("sake", "bowl"), 0.85, 0.85)
check("ivory chopsticks crossed at 40 degrees", turn("pair0", "z", 40), 0.816, 0.817)
check("bowl still held", touch(HELD, "bowl"), 0.60, 0.60)
check("bowl upside down", turn("bowl", "x", 180), 0.60, 0.60)
check("bowl resting partly on the middle storey", touch("bowl", "stick4"), 0.60, 0.60)

# A part that has fallen takes away its own stage and the later ones, never the stages that still stand below it.
CUP_A = [0.1276, -0.0506, 0.0892, -0.4178, -0.1542, 0.2457, 0.8610]
ON_A = (
    ("stick10", 0.062, (0.1112, -0.0631, 0.0899)),
    ("stick6", 0.482, (0.1347, -0.0345, 0.0779)),
    ("stick9", 0.194, (0.0873, -0.0306, 0.1025)),
)
CUP_B = [-0.0482, -0.0802, 0.0778, -0.0776, -0.0760, 0.6005, 0.7922]
ON_B = ("stick3", 0.211, (-0.0686, -0.0816, 0.0736)), ("stick4", 0.382, (-0.0453, -0.0792, 0.0786))
check("small cup toppled onto the top and the middle storey", fallen("sake", CUP_A, *ON_A), 0.85, 0.85)
check("small cup toppled onto the lowest and the middle storey", fallen("sake", CUP_B, *ON_B), 0.85, 0.85)
check("the same while it still rolls", fallen("sake", CUP_A, *ON_A, drift=5e-4), 0.85, 0.85)
check("the same while a hand touches it", both(fallen("sake", CUP_B, *ON_B), touch(HELD, "sake")), 0.85, 0.85)
check(
    "small cup on the table, leaning on the bowl",
    both(missing("sake"), touch("bowl", "sake", 30)),
    0.85,
    0.85,
)
IVORY_A = [0.0707, -0.1270, 0.0914, 0.1400, 0.0544, 0.1985, 0.9685]
IVORY_B = [0.1651, -0.0660, 0.0716, -0.1709, 0.2731, 0.3341, 0.8858]
IVORY_C = [-0.0725, -0.0631, 0.0733, -0.4794, -0.3992, 0.0136, 0.7814]
on = ("stick10", 0.026, (0.1565, -0.0918, 0.0821)), ("stick9", 0.078, (0.0426, -0.1389, 0.0890))
check(
    "ivory chopstick slid onto the top storey",
    both(missing("sake"), fallen("pair0", IVORY_A, *on)),
    0.783,
    0.784,
)
on = ("stick10", 0.068, (0.1476, -0.0804, 0.0838)), ("world", 0.031, (0.2331, -0.0085, 0))
check(
    "ivory chopstick from the table to the top storey",
    both(missing("sake"), fallen("pair0", IVORY_B, *on)),
    0.783,
    0.784,
)
on = (
    ("stick3", 0.013, (-0.0663, -0.0627, 0.0723)),
    ("stick8", 0.057, (-0.0560, -0.0522, 0.0838)),
    ("world", 0.029, (-0.1468, -0.1095, 0)),
)
check(
    "ivory chopstick from the table over two storeys",
    both(missing("sake"), fallen("pair1", IVORY_C, *on)),
    0.783,
    0.784,
)
BOWL_A = [0.0853, -0.0465, 0.1039, 0.1362, 0.1419, -0.0416, 0.9796]
BOWL_B = [0.0048, -0.0318, 0.1028, 0.0062, -0.3216, 0.0604, 0.9449]
on = ("stick10", 0.332, (0.1091, -0.0693, 0.0905)), ("stick9", 0.802, (0.0839, -0.0446, 0.1052))
check("bowl tipped off the centre", both(without(*LOAD[1:]), fallen("bowl", BOWL_A, *on)), 0.60, 0.60)
on = (
    ("stick10", 0.389, (0.0109, -0.0210, 0.1085)),
    ("stick11", 0.055, (0.0091, -0.0670, 0.1041)),
    ("stick4", 0.643, (-0.0235, -0.0357, 0.0812)),
)
check("bowl tipped onto the middle storey", both(without(*LOAD[1:]), fallen("bowl", BOWL_B, *on)), 0.60, 0.60)
STICK_A = [0.0881, -0.1530, 0.0828, -0.0318, -0.0347, 0.8276, -0.5594]
STICK_B = [-0.1098, -0.0693, 0.0575, -0.2395, 0.0499, 0.9359, 0.2534]
on = ("stick10", 0.037, (0.1222, -0.0769, 0.0865)), ("stick5", 0.122, (0.0805, -0.1645, 0.0778))
check(
    "top chopstick fallen onto the middle storey",
    both(without(*LOAD), fallen("stick9", STICK_A, *on)),
    *RANGE[2],
)
on = ("stick3", 0.111, (-0.0762, -0.0880, 0.0739)), ("world", 0.032, (-0.1962, -0.0215, 0))
check(
    "top chopstick from the table to the lowest storey",
    both(without(*LOAD), fallen("stick8", STICK_B, *on)),
    *RANGE[2],
)
LYING = [0.0762, -0.0201, 0.0349, -0.5328, 0.3478, -0.0122, 0.7714]
on = ("stick7", 0.020, (0.0734, 0.0168, 0.0736)), ("world", 1.187, (0.0862, -0.0060, 0))
check(
    "bowl fallen through, its rim at a chopstick",
    both(without(*TOP, *LOAD[1:]), fallen("bowl", LYING, *on)),
    0.30,
    0.30,
)

# A part that stands on the table and holds a chopstick up is a prop, and what it holds does not count.
for s, k in enumerate(("stick1", "stick5", "stick9")):
    check(f"{NAMES[s]} chopstick propped by the small cup", prop("sake", k, 2.0), *RANGE[s])
    check(
        f"{NAMES[s]} chopstick propped by the bowl", both(without(*LOAD[1:]), prop("bowl", k, 2.0)), *RANGE[s]
    )
    check(f"{NAMES[s]} chopstick with the small cup pressing on it", prop("sake", k, 2.0, 1), 0.85, 0.85)
check("middle chopstick propped by a top one", both(without(*LOAD), prop("stick9", "stick5", 2.0)), *RANGE[1])
check(
    "the same through a second loose part",
    both(
        prop("sake", "pair0", 0.5, 1),
        fallen(
            "pair0", IVORY_A, ("sake", 0.5, (0.07, -0.127, 0.087)), ("stick5", 2.0, (0.04, -0.145, 0.073))
        ),
    ),
    *RANGE[1],
)
check(
    "bowl propped by the small cup",
    both(missing("sake"), touch("bowl", "sake", -20), *[touch("bowl", "sake", -20)] * 3),
    0.60,
    0.60,
)
check("ivory chopstick propped by the small cup", prop("sake", "pair0", 2.0), 0.783, 0.784)
check(
    "a hand holds the bowl, the bowl holds a chopstick",
    both(
        without(*LOAD[1:]),
        touch(HELD, "bowl"),
        fallen("bowl", BOWL_B, ("stick5", 2.0, (0.04, -0.145, 0.073))),
        touch(HELD, "bowl"),
    ),
    *RANGE[1],
)
check(
    "everything still moving",
    lambda f, i: [p.__setitem__(0, p[0] + 2e-4 * i) for p in f["poses"].values()],
    0,
    0,
)
check("start", lambda f, i: f.update(copy.deepcopy(rows[0])), 0, 0)
sys.exit(bool(bad))
