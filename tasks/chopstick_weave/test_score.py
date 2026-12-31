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


def move(name, d, every=0.0):
    def edit(f, i):
        f["poses"][name][:3] = (np.array(f["poses"][name][:3]) + np.array(d) + i * every).tolist()
    return edit


def turn(name, axis, deg):
    def edit(f, i):
        p = f["poses"][name]
        p[3:] = (R.from_quat(p[3:]) * R.from_euler(axis, deg, degrees=True)).as_quat().tolist()
    return edit


def carried(f, i):
    r = R.from_euler("z", 57, degrees=True)
    for p in f["poses"].values():
        p[:3] = (r.apply(p[:3]) + [0.04, 0.03, 0]).tolist()
        p[3:] = (r * R.from_quat(p[3:])).as_quat().tolist()


check("reference", lambda f, i: None, 1, 1)
check("whole assembly moved 50 mm and turned 57 degrees", carried, 1, 1)
check("red and green exchanged, so every crossing is reversed", swap("stick0", "stick1"), 0, 0.10)
check("green and black exchanged, so every crossing is reversed", swap("stick1", "stick2"), 0, 0.10)
check("one crossing carries no load", drop("stick0", "stick1"), 0, 0.45)
check("one chopstick leans on the table", touch("stick0", "world"), 0, 0.45)
check("one chopstick still held", touch("left_yam_tip_left", "stick0"), 0, 0.45)
check("one chopstick reversed, plain end on its cup", turn("stick0", "z", 180), 0, 0.45)
check("bowl still held", touch("left_yam_tip_left", "bowl"), 0.75, 0.75)
check("bowl off centre by 30 mm", move("bowl", (0.03, 0, 0)), 0.75, 0.75)
check("bowl upside down", turn("bowl", "x", 180), 0.75, 0.75)
check("bowl resting partly on a cup", touch("bowl", "cup0"), 0.75, 0.75)
check("bowl still sliding", move("bowl", (0, 0, 0), 0.0002), 0.75, 0.75)
check("start", lambda f, i: f.update(copy.deepcopy(rows[0])), 0, 0)
sys.exit(bool(bad))
