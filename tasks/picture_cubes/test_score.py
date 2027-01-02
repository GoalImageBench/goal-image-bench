"""Wrong and equivalent outcomes for the scorer. Optional argument: a recorded reference directory.

Outcomes are written as exact poses. Contacts follow from geometry: a low cube bears on the table and a high
one bears on every cube it overlaps underneath.
"""

import json
import sys
from pathlib import Path

import layout as g
import numpy as np
from scene import printing
from score import score
from scipy.spatial.transform import Rotation as R

GOAL = {f"cube{k}": [*(g.goal_pose(k)[0] / 1000), 0, 0, 0, 1] for k in range(9)}
YAW = {d: R.from_euler("z", d, degrees=True) for d in (57, 90, 180)}


def frames(state, held=(), drift=0.0):
    names, rows = list(state), []
    for i in range(20):
        poses = {k: [*(p + [drift * i, 0, 0]) / 1000, *q.as_quat()] for k, (p, q) in state.items()}
        pairs = [("world", k) for k in names if state[k][0][2] < 30]
        for a in names:
            for b in names:
                d = state[a][0] - state[b][0]
                if abs(d[2] - g.SIDE) < 2 and np.abs(d[:2]).max() < g.SIDE:
                    pairs.append((b, a))
        pairs += [("left_yam_tip_left", k) for k in held]
        contacts = [dict(bodies=list(p), normal_N=0.3, distance_m=0.0, xyz=[0, 0, 0]) for p in pairs]
        rows.append(dict(tick=i, seconds=i / 30, poses=poses, contacts=contacts))
    return rows


def wall(spots=range(9), turn=None):
    """Cube k stands in slot spots[k], turned by turn[k] from its correct orientation."""
    turn = turn or {}
    return {f"cube{k}": (g.slot(s), turn.get(k, R.identity())) for k, s in enumerate(spots)}


def moved(state, q, shift):
    return {k: (q.apply(p) + shift, q * r) for k, (p, r) in state.items()}


def other(picture):
    """The complete wall for one of the five wrong pictures."""
    state = {}
    for k, faces in enumerate(printing()):
        name, (_, slot, quarter) = next((f, v) for f, v in faces.items() if v[0] == picture)
        out, up = (np.array(v, float) for v in g.FACES[name])
        up = R.from_rotvec(out * quarter * np.pi / 2).apply(up)
        here = np.column_stack((out, up, np.cross(out, up)))
        there = np.column_stack(((0, -1, 0), (0, 0, 1), np.cross((0, -1, 0), (0, 0, 1))))
        state[f"cube{k}"] = g.slot(slot), R.from_matrix(there @ here.T)
    return state


def mark(state, **kw):
    return score(frames(state, **kw), dict(picture=GOAL))["progress"]


def main():
    start = {f"cube{k}": g.start_pose(k) for k in range(9)}
    spread = {k: (p + [(int(k[-1]) % 3 - 1) * 20, 0, 0], q) for k, (p, q) in wall().items()}
    offset = {k: (p + [22 * (int(k[-1]) < 3), 0, 0], q) for k, (p, q) in wall().items()}
    lone = {**start, "cube7": wall()["cube7"]}
    pair = {**lone, "cube4": wall()["cube4"]}
    built = {n: mark({**start, **{f"cube{k}": wall()[f"cube{k}"] for k in range(9 - n, 9)}}) for n in (3, 6, 8)}
    flat = {k: (np.array([p[0], p[2], g.SIDE / 2]), g.rolled("above")) for k, (p, _) in wall().items()}
    quarter = [mark(wall(turn={0: R.from_euler("y", a, degrees=True)})) for a in (90, 180, 270)]
    wrong = [mark(wall(turn={7: q})) for q in R.create_group("O") if q.magnitude() > 0.1]
    cases = [
        ("the pictured wall", mark(wall()), 1, 1),
        ("whole wall moved 79, -38 mm and turned 57 deg", mark(moved(wall(), YAW[57], [79, -38, 0])), 1, 1),
        ("start", mark(start), 0, 0),
        ("one cube upright, alone", mark(lone), 0, 0.03),
        ("two cubes joined", mark(pair), 0.03, 0.1),
        ("bottom row complete", built[3], 0.05, 0.12),
        ("two rows complete", built[6], 0.2, 0.32),
        ("eight cubes in place", built[8], 0.3, 0.4),
        ("one top cube turned within the picture, best of 3", max(quarter), 0, 0.45),
        ("one bottom cube in any wrong orientation, best of 23", max(wrong), 0, 0.45),
        ("every cube shows a side face instead", mark(wall(turn=dict.fromkeys(range(9), YAW[90]))), 0, 0.15),
        ("every cube faces backwards", mark(wall(turn=dict.fromkeys(range(9), YAW[180]))), 0, 0.15),
        ("two neighbours swapped", mark(wall([1, 0, 2, 3, 4, 5, 6, 7, 8])), 0, 0.4),
        ("columns in mirror order", mark(wall([2, 1, 0, 5, 4, 3, 8, 7, 6])), 0, 0.3),
        ("upper rows exchanged", mark(wall([3, 4, 5, 0, 1, 2, 6, 7, 8])), 0, 0.3),
        ("20 mm gaps between columns", mark(spread), 0, 0.3),
        ("upper row shifted half a cube", mark(offset), 0, 0.35),
        ("picture laid flat on the table", mark(flat), 0, 0.05),
        ("one cube still held", mark(wall(), held=["cube2"]), 0, 0.45),
        ("wall still sliding", mark(wall(), drift=0.3), 0, 0.05),
        *((f"complete wrong picture {i}", mark(other(i)), 0, 0.25) for i in range(1, 6)),
    ]
    bad = 0
    for name, got, low, high in cases:
        ok = low - 1e-9 <= got <= high + 1e-9
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {got:.3f}  {name}")
    if len(sys.argv) > 1:
        rows = [json.loads(line) for line in (Path(sys.argv[1]) / "frames.jsonl").open()]
        for step in sorted({r["step"] for r in rows}):
            last = max(i for i, r in enumerate(rows) if r["step"] == step)
            got = score(rows[: last + 1], dict(picture=GOAL))["progress"]
            print(f"    {got:.3f}  recorded reference after motion {step}")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
