"""Check the scorer on copies of a finished reference record.

python test_score.py DIR, where DIR holds frames.jsonl and goals.json of a full reference run.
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
ABOVE = {"slab_l": ["weight_l", "span", "cap"], "slab_r": ["weight_r", "span", "cap"], "span": ["cap"]}
BASES = ("base_l", "base_r")


def progress(edit=None, frames=tail):
    frames = copy.deepcopy(frames)
    for f in frames if edit else ():
        edit(f)
    return score(frames, goals)["progress"]


def move(names, turn, shift=(0, 0, 0), about=None):
    """Turn (world axes) and shift some stones rigidly about one stone. Contacts are kept as recorded."""

    def edit(f):
        c = np.array(f["poses"][about or names[0]][:3])
        for n in names:
            p = f["poses"][n]
            f["poses"][n] = [*(c + turn.apply(np.array(p[:3]) - c) + np.array(shift) / 1000), *(turn * R.from_quat(p[3:])).as_quat()]

    return edit


def touch(a, b):
    return lambda f: f["contacts"].append(dict(bodies=[a, b], normal_N=1.0, distance_m=0.0, xyz=[0, 0, 0]))


def lose(a, b):
    return lambda f: f.update(contacts=[c for c in f["contacts"] if set(c["bodies"]) != {a, b}])


def swap(a, b):
    m = {a: b, b: a}

    def edit(f):
        f["poses"] = {m.get(k, k): v for k, v in f["poses"].items()}
        for c in f["contacts"]:
            c["bodies"] = [m.get(k, k) for k in c["bodies"]]

    return edit


def drift(f):
    f["poses"]["cap"][0] += 0.004 * f["seconds"]


yaw = lambda d: R.from_euler("z", d, degrees=True)
flip = R.from_euler("x", 180, degrees=True)
every = [*BASES, *score(tail, goals)["components"]]
every = list(dict.fromkeys(every))
right = ["base_r", "neck_r", "slab_r", "weight_r"]
cases = [  # name, edit, lowest and highest accepted score
    ("finished", None, 1, 1),
    ("whole bridge moved 80 mm and turned 57 degrees", move(every, yaw(57), (70, -40, 0)), 1, 1),
    ("cap turned 180 degrees", move(["cap"], yaw(180)), 0.82, 0.82),
    ("cap upside down", move(["cap"], flip), 0.82, 0.82),
    ("span turned 180 degrees under the cap", move(["span"], yaw(180)), 0.55, 0.55),
    ("left counterweight turned 90 degrees", move(["weight_l"], yaw(90)), 0.9, 0.9),
    ("right base turned 180 degrees under the neck", move(["base_r"], yaw(180)), 0.9, 0.9),
    ("right half 14 mm too far out", move(right, yaw(0), (14, 0, 0)), 0.7, 0.9),
    ("right half 25 mm too far out", move(right, yaw(0), (25, 0, 0)), 0.68, 0.68),
    ("the two necks exchanged", swap("neck_l", "neck_r"), 0.05, 0.05),
    ("the two counterweights exchanged", swap("weight_l", "weight_r"), 0.8, 0.8),
    ("span and cap exchanged", swap("span", "cap"), 0.55, 0.55),
    ("span resting on the left half only", lose("span", "slab_r"), 0.55, 0.55),
    ("span leaning on a counterweight", touch("span", "weight_l"), 0.4, 0.55),
    ("gripper still on the left slab", touch("right_yam_tip_left", "slab_l"), 0.35, 0.35),
    ("left slab propped by a stone from below", touch("slab_l", "base_l"), 0, 0.35),
    ("left slab touching the table", touch("slab_l", "world"), 0.35, 0.35),
    ("no load from left slab to neck", lose("slab_l", "neck_l"), 0.35, 0.35),
    ("cap still sliding", drift, 0.82, 0.82),
]
if __name__ == "__main__":
    bad = 0
    for name, edit, low, high in cases:
        p = progress(edit)
        ok = low - 1e-6 <= p <= high + 1e-6
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {p:.2f}  {name}")
    steps = sorted({f["step"] for f in rows})
    for k in steps:
        print(f"      {progress(frames=[f for f in rows if f['step'] <= k][-20:]):.2f}  after motion {k}")
    sys.exit(bool(bad))
