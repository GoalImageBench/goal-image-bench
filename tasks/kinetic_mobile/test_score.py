"""Adversarial perturbation test suite for kinetic_mobile's scorer.

Usage: python test_score.py <reference_run_dir>
"""

import copy
import json
import runpy
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

run = Path(sys.argv[1])
rows = [json.loads(line) for line in (run / "frames.jsonl").open()]
goals = json.loads((run / "goals.json").read_text())
score = runpy.run_path(str(Path(__file__).with_name("score.py")))["score"]
tail = rows[-20:]
YOKE = (-0.062, 0.055, 0.2815)  # left balance-rest pad
HUNG = ("bar_left", "bar_right", "crescent_ceramic", "orb_brass", "ring_slate", "prism_ivory", "drop_copper")


def progress(edit=None, frames=tail):
    frames = copy.deepcopy(frames)
    for f in frames if edit else ():
        edit(f)
    return score(frames, goals)["progress"]


def shift(names, dxyz_mm=(0, 0, 0), rot_deg=(0, 0, 0)):
    rot = R.from_euler("xyz", rot_deg, degrees=True)

    def edit(f):
        for n in names:
            p = f["poses"][n]
            q = (rot * R.from_quat(p[3:])).as_quat()
            f["poses"][n] = [*(np.array(p[:3]) + np.array(dxyz_mm) / 1000.0), *q]

    return edit


def touch(a, b, force=1.0, xyz=(0, 0, 0)):
    return lambda f: f["contacts"].append(dict(bodies=[a, b], normal_N=force, distance_m=0.0, xyz=list(xyz)))


def lose(a, b):
    return lambda f: f.update(contacts=[c for c in f["contacts"] if set(c["bodies"]) != {a, b}])


def mirror(names, about):
    """Swap pieces left to right about a beam's centre. All notches are symmetric, so the result still balances."""

    def edit(f):
        centre = f["poses"][about][0]
        for n in names:
            f["poses"][n][0] = 2 * centre - f["poses"][n][0]

    return edit


def drift(name):
    return lambda f: f["poses"][name].__setitem__(0, f["poses"][name][0] + 0.012 * f["seconds"])


cases = [
    ("finished balanced mobile", None, 1.0, 1.0),
    ("symmetric orb turned 180 deg about Z", shift(["orb_brass"], rot_deg=(0, 0, 180)), 1.0, 1.0),
    ("symmetric ring turned 180 deg about Z", shift(["ring_slate"], rot_deg=(0, 0, 180)), 1.0, 1.0),
    ("asymmetric crescent flipped 180 deg about Z", shift(["crescent_ceramic"], rot_deg=(0, 0, 180)), 0.84, 0.90),
    ("orb moved 1 notch off (24 mm)", shift(["orb_brass"], dxyz_mm=(24, 0, 0)), 0.84, 0.90),
    ("bar_left tilted 18 deg (unbalanced)", shift(["bar_left"], rot_deg=(0, 18, 0)), 0.55, 0.70),
    ("bar_top tilted 20 deg on tilt stop", shift(["bar_top"], rot_deg=(0, 20, 0)), 0.30, 0.40),
    ("gripper still touching bar_left", touch("right_yam_tip_left", "bar_left"), 0.28, 0.34),
    ("drop_copper touching the tabletop", touch("drop_copper", "world"), 0.33, 0.39),
    ("bar_left lost contact with bar_top", lose("bar_left", "bar_top"), 0.28, 0.34),
    ("bar_top lost contact with stand pin", lose("bar_top", "world"), 0.0, 0.0),
    ("bar_top touching tabletop (propped)", touch("bar_top", "world"), 0.0, 0.0),
    ("bar_top leaning on the stand post", touch("bar_top", "world", xyz=(0.0, 0.17, 0.30)), 0.0, 0.0),
    ("bar_top resting on the brass yoke", touch("bar_top", "world", 0.8, xyz=YOKE), 0.52, 0.52),
    ("bar_left propped on the brass yoke", touch("bar_left", "world", 0.8, xyz=YOKE), 0.28, 0.34),
    ("crescent still swinging at end", drift("crescent_ceramic"), 0.36, 0.42),
    ("left sub-mobile mirrored, still balanced", mirror(["crescent_ceramic", "orb_brass"], "bar_left"), 0.70, 0.78),
    ("whole mobile mirrored, still balanced", mirror(HUNG, "bar_top"), 0.03, 0.15),
]

if __name__ == "__main__":
    bad = 0
    for name, edit, lo, hi in cases:
        p = progress(edit)
        ok = lo - 1e-6 <= p <= hi + 1e-6
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {p:.3f}  {name}")
    steps = sorted({f["step"] for f in rows})
    marks = [progress(frames=[f for f in rows if f["step"] <= k][-20:]) for k in steps]
    for k, p in zip(steps, marks):
        print(f"      {p:.3f}  after motion {k}")
    ok = all(a <= b + 1e-6 for a, b in zip(marks, marks[1:]))
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'}        every correct reference motion keeps or raises progress")
    sys.exit(bool(bad))
