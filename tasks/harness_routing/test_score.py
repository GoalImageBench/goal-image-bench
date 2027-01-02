"""Score edited copies of a recorded reference run. usage: test_score.py RUN_DIRECTORY"""

import copy
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from score import FRONT, SIDE, WINDOW, score, table

run = Path(sys.argv[1])
rows = [json.loads(line) for line in (run / "frames.jsonl").open()]
goals = json.loads((run / "goals.json").read_text())
last = rows[-WINDOW:]
want = table(goals["routed"])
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
    f["contacts"].append(dict(bodies=["left_pad", "pink"], normal_N=0.4, distance_m=0.0, xyz=[0, 0, 0]))


def creep(k, f, p):
    p["green"][:, 0] += 0.0005 * k


def curl(*names):
    """Loose ends out of place, all crossings as they were: front wires bent aside, side wires bunched up 60 mm short."""

    def edit(k, f, p):
        for n in names:
            if n in FRONT:
                p[n][-2:, 0] -= np.array([0.025, 0.05]) * np.sign(p[n][0, 0])
            else:
                p[n][-5:, :2] = p[n][-5, :2]

    return edit


def short(name):
    """A front wire whose end is bunched up in front of the last side wire."""

    def edit(k, f, p):
        q = p[name]
        n = int(np.argmax(q[:, 1] > p[SIDE[-1]][:, 1].min() - 0.02))
        q[n:] = q[n - 1]

    return edit


pairs = [(a, b) for a in FRONT for b in SIDE]
check("finished", 1, 1)
check("any one loose end out of place", 0.99, 0.99, [curl(n) for n in FRONT + SIDE])
check("three loose ends out of place", 0.97, 0.97, [curl(*c) for c in combinations(FRONT + SIDE, 3)])
check("all loose ends out of place", 0.9, 0.9, curl(*FRONT, *SIDE))
check("any one crossing reversed", 0, 0.45, [reverse(p) for p in pairs])
check("every crossing reversed", 0, 0, reverse(*pairs))
check("two reversed on one side wire", 0, 0.43, [reverse((a, s), (b, s)) for s in SIDE for a, b in zip(FRONT, FRONT[1:], strict=False)])
plain = [(a, b) for i, a in enumerate(FRONT) for j, b in enumerate(SIDE) if want[a, b][0][0] != ((i + j) % 2 == 1)]
check("plain weave", 0, 0.32, reverse(*plain))
# The best of all orders in which every wire is laid once: the side wires in this order, each front wire after so many of them.
order, after = ["black", "teal", "pink", "brown"], dict(red=0, orange=3, yellow=0, green=2, blue=3, violet=1)
once = [(a, b) for a, b in pairs if want[a, b][0][0] != (order.index(b) < after[a])]
check("no wire folded back, best order", 0, 0.27, reverse(*once))
check("front wires all on top, no weave", 0, 0, stack(FRONT))
check("side wires all on top, no weave", 0, 0, stack(SIDE))
check("last side wire missing", 0, 0.3, back(*SIDE[3:]))
check("only the first side wire laid", 0, 0.03, back(*SIDE[1:]))
check("one front wire missing", 0, 0.4, [back(n) for n in FRONT])
check("one front wire too short for the last side wire", 0, 0.45, [short(n) for n in FRONT])
check("a gripper still on a wire", 0, 0, hand)
check("a wire still moving", 0, 0, creep)
check("start", 0, 0, frames=rows[:WINDOW])
step = {}
for i, f in enumerate(rows):
    step[f["step"]] = i
marks = [score(iter(rows[max(0, i - WINDOW + 1) : i + 1]), goals)["progress"] for i in step.values()]
print("at the start and after each motion", " ".join(f"{m:.3f}" for m in marks))
sys.exit(not all(results))
