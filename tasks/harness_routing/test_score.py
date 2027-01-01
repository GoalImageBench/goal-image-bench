"""Score edited copies of a recorded reference run. usage: test_score.py RUN_DIRECTORY"""

import copy
import json
import sys
from pathlib import Path

import numpy as np
from score import FRONT, SIDE, WINDOW, score

run = Path(sys.argv[1])
rows = [json.loads(line) for line in (run / "frames.jsonl").open()]
goals = json.loads((run / "goals.json").read_text())
last = rows[-WINDOW:]
results = []


def grade(edit=None, frames=last):
    frames = copy.deepcopy(frames)
    for k, f in enumerate(frames if edit else ()):
        p = {n: np.array(f["poses"][n], float) for n in FRONT + SIDE}
        edit(k, f, p)
        f["poses"].update({n: v.tolist() for n, v in p.items()})
    return score(iter(frames), goals)


def check(name, low, high, edit=None, frames=last):
    got = [grade(e, frames) for e in (edit if isinstance(edit, list) else [edit])]
    marks = [g["progress"] for g in got]
    ok = low - 1e-6 <= min(marks) and max(marks) <= high + 1e-6
    span = f"{min(marks):.3f}" + (f" to {max(marks):.3f} in {len(marks)} cases" if len(marks) > 1 else "")
    print("ok  " if ok else "FAIL", name, span, "" if ok else f"expected {low} to {high}")
    results.append(ok)


def reverse(*pairs):
    """Exchange the heights of a front and a side wire where they cross."""

    def edit(k, f, p):
        for a, b in pairs:
            d = np.linalg.norm(p[a][:, None, :2] - p[b][None, :, :2], axis=2)
            i, j = np.unravel_index(d.argmin(), d.shape)
            one, two = slice(max(i - 2, 0), i + 3), slice(max(j - 2, 0), j + 3)
            p[a][one, 2], p[b][two, 2] = p[b][two, 2].mean(), p[a][one, 2].mean()

    return edit


def stack(top):
    """All wires of one family lie across the other family."""

    def edit(k, f, p):
        for n in FRONT + SIDE:
            p[n][:, 2] = 0.022 if n in top else 0.011

    return edit


def back(*names, keep=2):
    """Lay wires straight away from the weave, from node `keep` on."""

    def edit(k, f, p):
        for n in names:
            a = p[n][keep].copy()
            u = np.array([0, -1.0]) if n in FRONT else np.array([np.sign(p[n][0, 0]), 0.0])
            m = np.arange(len(p[n]) - keep)[:, None]
            p[n][keep:, :2], p[n][keep:, 2] = a[:2] + 0.015 * m * u, a[2]

    return edit


def hand(k, f, p):
    f["contacts"].append(dict(bodies=["left_pad", "teal"], normal_N=0.4, distance_m=0.0, xyz=[0, 0, 0]))


def creep(k, f, p):
    p["green"][:, 0] += 0.0005 * k


def short(k, f, p):
    """The last wire crosses everything, but its end is bunched up 60 mm short."""
    p["teal"][-5:, :2] = p["teal"][-5, :2]


pairs = [(a, b) for a in FRONT for b in SIDE]
check("finished", 1, 1)
check("any one crossing reversed", 0, 0.38, [reverse(p) for p in pairs])
check("every crossing reversed", 0, 0, reverse(*pairs))
check("two reversed on one side wire", 0, 0.35, [reverse((a, s), (b, s)) for s in SIDE for a, b in zip(FRONT, FRONT[1:], strict=False)])
check("plain weave, blue and violet like the others", 0, 0.35, reverse(("blue", "teal"), ("violet", "teal")))
check("front wires all on top, no weave", 0, 0, stack(FRONT))
check("side wires all on top, no weave", 0, 0, stack(SIDE))
check("last side wire missing", 0, 0.25, back(*SIDE[2:]))
check("only the first side wire laid", 0, 0.02, back(*SIDE[1:]))
check("one front wire missing", 0, 0.31, [back(n) for n in FRONT])
check("one end bunched up short", 0, 0.39, short)
check("a gripper still on a wire", 0, 0, hand)
check("a wire still moving", 0, 0, creep)
check("start", 0, 0, frames=rows[:WINDOW])
step = {}
for i, f in enumerate(rows):
    step[f["step"]] = i
marks = [score(iter(rows[max(0, i - WINDOW + 1) : i + 1]), goals)["progress"] for i in step.values()]
print("after each motion", " ".join(f"{m:.3f}" for m in marks))
sys.exit(not all(results))
