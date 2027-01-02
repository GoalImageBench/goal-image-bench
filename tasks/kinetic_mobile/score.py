"""Grade the two-tier hanging mobile: load-bearing suspension graph, exact notches, and level equilibrium."""

from collections import Counter, defaultdict, deque

import layout as g
import numpy as np
from scipy.spatial.transform import Rotation as R

WINDOW = 15       # final 0.5 s at 30 Hz
SHARE = 0.70      # required contact fraction across the tail window
FORCE = 0.04      # N summed normal force per body pair (ignores numerical grazing)

# Position (mm) and orientation (deg) tolerances for notch seating
SEAT_FULL = (6.0, 8.0)
SEAT_ZERO = (18.0, 24.0)

# Beam tilt tolerances from horizontal (deg)
LEVEL_FULL = 3.5
LEVEL_ZERO = 12.0

# Tail stability limits across the 0.5 s window
DRIFT_MM = 3.0
DRIFT_DEG = 2.5

# Parent map of the target suspension hierarchy
PARENT = {
    "bar_top": "stand",
    "bar_left": "bar_top",
    "bar_right": "bar_top",
    **{k: v["parent"] for k, v in g.ORNAMENTS.items()},
}

# Bodies whose shape is 180-deg symmetric about local Z (facing front or back is visually equivalent)
Z_FLIP_SYMMETRIC = {"orb_brass", "ring_slate", "prism_ivory", "drop_copper"}

# Allowed physical load-bearing contacts (note: fixed stand is merged into "world" by Newton!)
ALLOWED_DYNAMIC = {frozenset((child, parent)) for child, parent in PARENT.items() if parent != "stand"}
STAND_PIN_XYZ_M = np.array([g.STAND_X, g.STAND_Y, g.STAND_PIN_Z]) / 1000.0
PIN_RADIUS_M = 0.028  # 28 mm sphere around the stand's overhead brass knife-ridge pin
YOKE_REACH_MM = (8.0, 16.0, 6.0)  # contact box around each balance-rest pad's top centre

# Points breakdown (sums to 100)
SEAT_POINTS = {
    "bar_top": 3.0,
    "bar_left": 4.0,
    "bar_right": 4.0,
    "crescent_ceramic": 4.0,
    "orb_brass": 4.0,
    "ring_slate": 4.0,
    "prism_ivory": 4.0,
    "drop_copper": 4.0,
}
# bar_top's share belongs to the finished mobile: every piece hung, and the whole tree floating level and free.
LEVEL_POINTS = {
    "bar_left": 9.0,
    "bar_right": 12.0,
    "bar_top": 48.0,
}
LEVEL_CHILDREN = {
    "bar_left": ("crescent_ceramic", "orb_brass"),
    "bar_right": ("ring_slate", "prism_ivory", "drop_copper"),
    "bar_top": ("bar_left", "bar_right", "crescent_ceramic", "orb_brass", "ring_slate", "prism_ivory", "drop_copper"),
}


def _ramp(err, full, zero):
    return float(np.clip((zero - err) / (zero - full), 0.0, 1.0))


def _saddle_local_mm(name):
    """Local coordinates (mm) of a piece's top pivot/hook saddle contact point."""
    if name == "bar_top":
        return np.array([0.0, 0.0, g.BEAM_HEIGHT_Z / 2.0 + g.BAR_MAST_H])
    if name in g.SUB_ATTACH:
        return np.array([0.0, 0.0, g.BEAM_HEIGHT_Z / 2.0 + g.SUB_ATTACH[name][2]])
    spec = g.ORNAMENTS[name]
    return np.array([0.0, 0.0, spec["body_h"] / 2.0 + spec["stem_drop"]])


def _seat_fit(end, goal, child, parent):
    """Compare child's hook saddle & orientation in parent's local frame against the goal pose."""
    pc, rc = np.asarray(end[child][:3], float), R.from_quat(end[child][3:])
    gc, grc = np.asarray(goal[child][:3], float), R.from_quat(goal[child][3:])
    if parent == "stand":
        pp, rp = np.array([g.STAND_X, g.STAND_Y, 0.0]) / 1000.0, R.identity()
        gp, grp = pp, rp
    else:
        pp, rp = np.asarray(end[parent][:3], float), R.from_quat(end[parent][3:])
        gp, grp = np.asarray(goal[parent][:3], float), R.from_quat(goal[parent][3:])

    saddle_m = _saddle_local_mm(child) / 1000.0
    now_in_p = rp.inv().apply(pc + rc.apply(saddle_m) - pp) * 1000.0
    goal_in_p = grp.inv().apply(gc + grc.apply(saddle_m) - gp) * 1000.0
    pos_err = float(np.linalg.norm(now_in_p - goal_in_p))

    rel_now = rp.inv() * rc
    rel_goal = grp.inv() * grc
    # Beams hang freely in pitch (X-Z), so compare full orientation against goal (beams are level in goal);
    # symmetric ornaments accept a 180-deg turn about their vertical Z axis.
    candidates = [rel_goal]
    if child in Z_FLIP_SYMMETRIC:
        candidates.append(rel_goal * R.from_euler("z", 180.0, degrees=True))
    ang_err = min(float(np.degrees((rel_now * cand.inv()).magnitude())) for cand in candidates)

    share = min(_ramp(pos_err, SEAT_FULL[0], SEAT_ZERO[0]), _ramp(ang_err, SEAT_FULL[1], SEAT_ZERO[1]))
    return share, [round(pos_err, 1), round(ang_err, 1)]


def _beam_tilt_deg(pose):
    """Angle in degrees between the beam's local +Z axis and world +Z (0 when dead level)."""
    rot = R.from_quat(pose[3:])
    up = rot.apply([0.0, 0.0, 1.0])
    return float(np.degrees(np.arccos(np.clip(up[2], -1.0, 1.0))))


def _on_yoke(xyz_m):
    """True when a contact point lies on one of the stand's two balance-rest pads."""
    x, y, z = np.asarray(xyz_m, float) * 1000.0
    offset = np.abs([abs(x - g.STAND_X) - g.YOKE_X, y - g.YOKE_Y, z - g.YOKE_TOP_Z])
    return bool(np.all(offset <= YOKE_REACH_MM))


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)

    seat_marks = dict.fromkeys(SEAT_POINTS, 0.0)
    level_marks = dict.fromkeys(LEVEL_POINTS, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, seat=seat_marks, level=level_marks)

    goal = goals["mobile"]
    movables = set(g.MOVABLE)

    seen = Counter()
    pin_hits = 0
    on_yoke = False
    disturbed = set()
    for frame in rows:
        # Sum normal force per unordered body pair; classify ("bar_top", "world") by pin location!
        pair_force = defaultdict(float)
        pin_force = 0.0
        bad_top_world = False
        for c in frame["contacts"]:
            fn = float(c["normal_N"])
            pair = frozenset(c["bodies"])
            if pair == frozenset(("bar_top", "world")):
                if fn >= 1e-4:
                    dist_pin = float(np.linalg.norm(np.asarray(c["xyz"], float) - STAND_PIN_XYZ_M))
                    if dist_pin <= PIN_RADIUS_M:
                        pin_force += fn
                    elif fn >= FORCE and _on_yoke(c["xyz"]):
                        # The yoke catches an unfinished, unbalanced mobile. The hung pieces still count.
                        on_yoke = True
                    elif fn >= FORCE:
                        bad_top_world = True
                continue
            pair_force[pair] += fn

        if pin_force >= FORCE:
            pin_hits += 1
        if bad_top_world:
            disturbed.add("bar_top")

        active = {p for p, fn in pair_force.items() if fn >= FORCE}
        seen.update(active)

        # Any robot contact, table/stand-body contact, or non-allowed inter-body prop disqualifies touched pieces.
        for pair in active - ALLOWED_DYNAMIC:
            for k in pair & movables:
                disturbed.add(k)

    # Tail settling check: every suspended piece must be settled, not swinging or falling.
    begin, end = rows[0]["poses"], rows[-1]["poses"]
    for k in movables:
        dp = float(np.linalg.norm(np.subtract(end[k][:3], begin[k][:3]))) * 1000.0
        da = float(np.degrees((R.from_quat(end[k][3:]) * R.from_quat(begin[k][3:]).inv()).magnitude()))
        if dp > DRIFT_MM or da > DRIFT_DEG:
            disturbed.add(k)

    def bears(a, b):
        if b == "stand" and a == "bar_top":
            return pin_hits >= SHARE * WINDOW
        return seen[frozenset((a, b))] >= SHARE * WINDOW

    # Hierarchical suspension verification from stand -> bar_top -> lower bars -> ornaments
    carried = {"stand": True}
    seat_errors = {}
    for name in ("bar_top", "bar_left", "bar_right", *g.ORNAMENTS):
        parent = PARENT[name]
        ok = bool(carried.get(parent, False) and bears(name, parent) and name not in disturbed)
        carried[name] = ok
        share, seat_errors[name] = _seat_fit(end, goal, name, parent)
        seat_marks[name] = share if ok else 0.0

    # Level equilibrium: earned only once every piece below the beam hangs from it, then scaled by how many of
    # them sit where the picture shows, so a balanced but rearranged mobile earns proportionally less.
    tilts = {}
    for bname in ("bar_left", "bar_right", "bar_top"):
        tilt = _beam_tilt_deg(end[bname])
        tilts[bname] = round(tilt, 2)
        family = (bname, *LEVEL_CHILDREN[bname])
        if all(carried[k] for k in family) and not (bname == "bar_top" and on_yoke):
            level_marks[bname] = _ramp(tilt, LEVEL_FULL, LEVEL_ZERO) * float(np.mean([seat_marks[k] for k in family]))

    total = sum(SEAT_POINTS[k] * seat_marks[k] for k in SEAT_POINTS) + sum(
        LEVEL_POINTS[k] * level_marks[k] for k in LEVEL_POINTS
    )
    return dict(
        progress=round(total / 100.0, 6),
        seat=seat_marks,
        level=level_marks,
        carried={k: carried[k] for k in g.MOVABLE},
        on_yoke=on_yoke,
        tilts_deg=tilts,
        errors=seat_errors,
    )
