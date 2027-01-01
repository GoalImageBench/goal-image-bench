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


def touch(a, b):
    def edit(f, i):
        f["contacts"].append(dict(f["contacts"][0], bodies=[a, b], normal_N=1.0))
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


def same_hand(f, i):
    """The upper ring turns the same way round as the lower one: mirror each of its chopsticks across the lower one."""
    p = f["poses"]
    centre = np.mean([p[k][:2] for k in LOWER], axis=0)
    for k, below in zip(UPPER, LOWER):
        d = R.from_quat(p[below][3:]).apply([1, 0, 0])[:2]
        d /= np.linalg.norm(d)
        axis = R.from_quat(p[k][3:]).apply([1, 0, 0])
        axis[:2] -= 2 * (axis[:2] @ d) * d
        p[k][:2] = (p[k][:2] - 2 * ((p[k][:2] - centre) @ d) * d).tolist()
        p[k][3:] = R.align_vectors([axis], [[1, 0, 0]])[0].as_quat().tolist()


def missing(name):
    """The part lies on the table beside the assembly and touches nothing else."""
    def edit(f, i):
        f["poses"][name] = [0.4, 0.2, 0.004, 0, 0, 0, 1]
        f["contacts"] = [c for c in f["contacts"] if name not in c["bodies"]]
        f["contacts"].append(dict(bodies=[name, "world"], normal_N=1.0))
    return edit


def without(*names):
    return both(*(missing(n) for n in names))


LOAD = ("bowl", "pair0", "pair1", "sake")
LOWER, UPPER = [f"stick{i}" for i in range(4)], [f"stick{i}" for i in range(4, 8)]
check("reference", lambda f, i: None, 1, 1)
check("whole assembly moved 50 mm and turned 57 degrees", carried, 1, 1)
check("the two ivory chopsticks exchanged", swap("pair0", "pair1"), 1, 1)
check("two cups of the ring exchanged", swap("cup0", "cup3"), 1, 1)
check("mirror image of the whole assembly", mirrored, 0, 0.04)
check("upper storey woven the same way round as the lower one", same_hand, 0.18, 0.18)
for i in range(4):
    check(f"lower crossing {i} reversed", reverse(LOWER[i], LOWER[(i + 1) % 4]), 0, 0.07)
    check(f"upper crossing {i} reversed", reverse(UPPER[i], UPPER[i - 1]), 0.18, 0.21)
    check(f"upper chopstick {i} under the lower one", reverse(UPPER[i], LOWER[i]), 0, 0.21)
    check(f"lower chopstick {i} with its tip just on the next one", pulled(LOWER[i], 20), 1, 1)
    check(f"lower chopstick {i} pulled out too far", pulled(LOWER[i], 30), 0, 0.07)
check("red and green exchanged", swap("stick0", "stick1"), 0, 0.07)
check("red and black exchanged", swap("stick0", "stick2"), 0, 0.07)
check("orange and pink exchanged", swap("stick4", "stick5"), 0.18, 0.21)
check("orange and turquoise exchanged", swap("stick4", "stick6"), 0.18, 0.21)
check("red and orange exchanged", swap("stick0", "stick4"), 0, 0.07)
check("upper storey turned by a quarter", both(swap("stick4", "stick5"), swap("stick5", "stick6"), swap("stick6", "stick7")), 0.18, 0.18)
check("one lower crossing carries no load", drop("stick0", "stick1"), 0, 0.07)
check("one upper crossing carries no load", drop("stick4", "stick7"), 0.18, 0.21)
check("one lower chopstick missing", missing("stick2"), 0, 0.07)
check("one upper chopstick missing", missing("stick6"), 0.18, 0.21)
check("one lower chopstick leans on the table", touch("stick0", "world"), 0, 0.07)
check("one upper chopstick leans on the table", touch("stick4", "world"), 0.18, 0.21)
check("one upper chopstick leans on a cup", touch("stick4", "cup0"), 0.18, 0.21)
check("one upper chopstick lies on a second lower one", touch("stick4", "stick2"), 0.18, 0.21)
check("one lower chopstick still held", touch("left_yam_tip_left", "stick0"), 0, 0.07)
check("one upper chopstick still held", touch("left_yam_tip_left", "stick7"), 0.18, 0.21)
check("one lower chopstick reversed, plain end on its cup", turn("stick0", "z", 180), 0, 0.07)
check("one upper chopstick reversed, banded end inside", turn("stick4", "z", 180), 0.18, 0.21)
check("one cup still held", touch("left_yam_tip_left", "cup2"), 0, 0.07)
check("lower storey only", without(*UPPER, *LOAD), 0.18, 0.18)
check("both storeys, nothing on them", without(*LOAD), 0.50, 0.50)
check("both storeys and bowl", without(*LOAD[1:]), 0.70, 0.70)
check("one ivory chopstick and the small cup missing", without("pair1", "sake"), 0.75, 0.75)
check("small cup missing", missing("sake"), 0.85, 0.85)
check("small cup still held", touch("right_yam_tip_left", "sake"), 0.85, 0.85)
check("small cup standing in the bowl", touch("sake", "bowl"), 0.85, 0.85)
check("ivory chopsticks crossed at 40 degrees", turn("pair0", "z", 40), 0.80, 0.80)
check("bowl still held", touch("left_yam_tip_left", "bowl"), 0.50, 0.50)
check("bowl upside down", turn("bowl", "x", 180), 0.50, 0.50)
check("bowl resting partly on the lower storey", touch("bowl", "stick0"), 0.50, 0.50)
check("everything still moving", lambda f, i: [p.__setitem__(0, p[0] + 2e-4 * i) for p in f["poses"].values()], 0, 0)
check("start", lambda f, i: f.update(copy.deepcopy(rows[0])), 0, 0)
sys.exit(bool(bad))
