"""Adversarial perturbation test suite for simplified_kiln_shelf's scorer.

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


def swap(a, b):
    """Exchange two vessels completely, including the contacts that carry them."""
    other = {a: b, b: a}

    def edit(f):
        f["poses"][a], f["poses"][b] = copy.deepcopy(f["poses"][b]), copy.deepcopy(f["poses"][a])
        for c in f["contacts"]:
            c["bodies"] = [other.get(n, n) for n in c["bodies"]]

    return edit


def touch(a, b, force=1.0, xyz=(0, 0, 0)):
    return lambda f: f["contacts"].append(dict(bodies=[a, b], normal_N=force, distance_m=0.0, xyz=list(xyz)))


def lose(a, b):
    return lambda f: f.update(contacts=[c for c in f["contacts"] if set(c["bodies"]) != {a, b}])


def drift(name):
    return lambda f: f["poses"][name].__setitem__(0, f["poses"][name][0] + 0.012 * f["seconds"])


cases = [
    ("full kiln, fork back on its cradle", None, 1.0, 1.0),
    ("symmetric vase turned 137 deg about Z", shift(["vase_celadon"], rot_deg=(0, 0, 137)), 1.0, 1.0),
    ("symmetric bowl turned 90 deg about Z", shift(["bowl_cobalt"], rot_deg=(0, 0, 90)), 1.0, 1.0),
    ("symmetric jar turned 215 deg about Z", shift(["jar_ochre"], rot_deg=(0, 0, 215)), 1.0, 1.0),
    ("pitcher spout facing the back wall", shift(["pitcher_terracotta"], rot_deg=(0, 0, 180)), 0.78, 0.79),
    ("mug handle facing the kiln mouth", shift(["mug_charcoal"], rot_deg=(0, 0, 180)), 0.80, 0.82),
    ("vase and jar on each other's pedestals", swap("vase_celadon", "jar_ochre"), 0.59, 0.60),
    ("bowl and pitcher on each other's pedestals", swap("bowl_cobalt", "pitcher_terracotta"), 0.59, 0.60),
    ("pitcher leaning 40 deg", shift(["pitcher_terracotta"], rot_deg=(40, 0, 0)), 0.78, 0.79),
    ("bowl touching the shelf floor", touch("bowl_cobalt", "world", xyz=(-0.28, -0.02, 0.024)), 0.35, 0.35),
    ("mug resting against the back wall", touch("mug_charcoal", "world", xyz=(-0.42, 0.032, 0.06)), 0.35, 0.35),
    ("fork still touching the pitcher", touch("peel", "pitcher_terracotta"), 0.35, 0.35),
    ("gripper still holding the fork", touch("panda_leftfinger", "peel"), 0.55, 0.55),
    ("fork left inside the kiln", touch("peel", "world", xyz=(-0.31, 0.02, 0.024)), 0.55, 0.55),
    ("vase not resting on its pedestal", lose("vase_celadon", "world"), 0.35, 0.35),
    ("jar still sliding at the end", drift("jar_ochre"), 0.35, 0.35),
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
