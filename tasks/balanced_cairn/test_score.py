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
ABOVE = {"neck": ["slab", "weight", "far", "cap"], "slab": ["weight", "far", "cap"], "weight": ["cap"], "far": [], "cap": []}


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
every = ["base", *ABOVE["neck"], "neck"]
cases = [  # name, edit, lowest and highest accepted score
    ("finished", None, 1, 1),
    ("whole cairn moved 80 mm and turned 57 degrees", move(every, yaw(57), (70, -40, 0)), 1, 1),
    ("cap turned 180 degrees", move(["cap"], yaw(180)), 0.8, 0.8),
    ("cap upside down", move(["cap"], flip), 0.8, 0.8),
    ("counterweight turned 90 degrees under the cap", move(["weight"], yaw(90)), 0.6, 0.6),
    ("neck turned 180 degrees", move(["neck"], yaw(180)), 0.6, 0.6),
    ("upper cairn turned 180 degrees on the neck", move(["slab", *ABOVE["slab"]], yaw(180), about="neck"), 0.75, 0.75),
    ("slab slid 14 mm", move(["slab", *ABOVE["slab"]], yaw(0), (14, 0, 0)), 0.76, 0.95),
    ("far stone and cap swapped", swap("far", "cap"), 0.6, 0.6),
    ("counterweight and far stone swapped", swap("weight", "far"), 0.4, 0.4),
    ("gripper still on the slab", touch("left_yam_tip_left", "slab"), 0.15, 0.15),
    ("slab propped by a stone from below", touch("slab", "base"), 0, 0.15),
    ("far stone leaning on the counterweight", touch("far", "weight"), 0.4, 0.4),
    ("slab touching the table", touch("slab", "world"), 0.15, 0.15),
    ("no load from slab to neck", lose("slab", "neck"), 0.15, 0.15),
    ("cap still sliding", drift, 0.8, 0.8),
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
