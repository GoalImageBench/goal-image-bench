"""Score edited copies of a recorded reference run. usage: test_score.py RUN_DIRECTORY"""

import copy
import json
import sys
from pathlib import Path

import numpy as np
from score import MID, WINDOW, crossings, score

run = Path(sys.argv[1])
rows = [json.loads(line) for line in (run / "frames.jsonl").open()]
goals = json.loads((run / "goals.json").read_text())
last = rows[-WINDOW:]


def check(name, want, edit=None, frames=last):
    frames = copy.deepcopy(frames)
    if edit:
        for k, f in enumerate(frames):
            cable = np.array(f["poses"]["cable"], float)
            out = edit(k, f, cable)
            f["poses"]["cable"] = (cable if out is None else out).tolist()
    got = score(iter(frames), goals)
    ok = abs(got["progress"] - want) < 1e-6
    print("ok  " if ok else "FAIL", f"{got['progress']:.2f}", name, "" if ok else f"expected {want} {got}")
    return ok


def swap(which):
    """Exchange the heights of the two strands near one crossing."""

    def edit(k, f, p):
        a, d = p[:-1, :2], np.diff(p[:, :2], axis=0)
        for i in range(len(d)):
            for j in range(i + 2, len(d)):
                m = np.array([d[i], -d[j]]).T
                if abs(np.linalg.det(m)) < 1e-14:
                    continue
                u, v = np.linalg.solve(m, a[j] - a[i])
                kind = "west" if j < MID else "east" if i >= MID else "both"
                if 0 <= u < 1 and 0 <= v < 1 and which(kind, a[i] + u * d[i]):
                    one, two = slice(i - 1, i + 3), slice(j - 1, j + 3)
                    p[one, 2], p[two, 2] = p[two, 2].mean(), p[one, 2].mean()

    return edit


def straight(p, first, last, heading):
    """Lay the cable from node `first` to an end straight out."""
    step = 1 if last > first else -1
    idx = np.arange(first, last + step, step)
    n = np.arange(len(idx))[:, None]
    p[idx, :2] = p[first, :2] + n * 0.0125 * np.array(heading)
    p[idx, 2] = p[first, 2]


def off_east_peg(k, f, p):
    straight(p, MID + 1, len(p) - 1, (1.0, 0.0))


def off_west_peg(k, f, p):
    straight(p, MID - 1, 0, (-1.0, 0.0))


def unrouted(k, f, p):
    off_east_peg(k, f, p)
    off_west_peg(k, f, p)


def hand(k, f, p):
    f["contacts"].append(dict(bodies=["left_pad", "cable"], normal_N=0.4, distance_m=0.0, xyz=[0, 0, 0]))


results = [
    check("finished", 1.00),
    check("east crossing at the north peg reversed", 0.50, swap(lambda k, x: k == "both" and x[0] > 0)),
    check("west crossing at the north peg reversed", 0.50, swap(lambda k, x: k == "both" and x[0] < 0)),
    check("turn round the east peg passes under instead of over", 0.50, swap(lambda k, x: k == "east")),
    check("mirrored: every crossing reversed", 0.30, swap(lambda k, x: True)),
    check("a gripper still on the cable", 0.0, hand),
    check("cable still moving", 0.0, lambda k, f, p: p + [0.0003 * k, 0, 0]),
    check("west half routed, east half never picked up", 0.12, off_east_peg),
    check("east half routed, west half never picked up", 0.28, off_west_peg),
    check("both halves pulled straight", 0.0, unrouted),
    check("start", 0.0, frames=rows[:WINDOW]),
]
step = {}
for i, f in enumerate(rows):
    step[f["step"]] = i
for n, i in step.items():
    print(f"     {score(iter(rows[max(0, i - WINDOW + 1) : i + 1]), goals)['progress']:.2f}  after motion {n}")
print("crossings", crossings(last[-1]["poses"]["cable"]))
sys.exit(not all(results))
