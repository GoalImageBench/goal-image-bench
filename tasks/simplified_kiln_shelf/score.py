"""Grade simplified_kiln_shelf: vessels on their pedestals, full shelves, and a kiln left ready to fire."""

from collections import Counter, defaultdict, deque

import layout as g
import numpy as np
from scipy.spatial.transform import Rotation as R

WINDOW = 15       # final 0.5 s at 30 Hz
SHARE = 0.70      # required load-bearing contact fraction across tail window
FORCE = 0.08      # N summed normal force per body pair

# Position (mm) and orientation (deg) tolerances
VESSEL_POS_FULL, VESSEL_POS_ZERO = 7.0, 22.0
VESSEL_ANG_FULL, VESSEL_ANG_ZERO = 10.0, 28.0
VESSEL_TILT_FULL, VESSEL_TILT_ZERO = 6.0, 16.0

PEEL_POS_FULL, PEEL_POS_ZERO = 14.0, 38.0
PEEL_ANG_FULL, PEEL_ANG_ZERO = 8.0, 22.0

# Tail stability limits across the final 0.5 s window
DRIFT_MM = 2.5
DRIFT_DEG = 2.5

# Contact zone around each pedestal top face (mm)
PED_XY_TOL = 18.0
PED_Z_TOL = 6.0

# Points (sum to 100). Each level needs the one before it.
VESSEL_POINTS = 5.0    # for each of the five vessels resting on its pictured pedestal
SHELF_POINTS = 15.0    # for each of the two shelves once every pedestal on it holds a vessel
READY_POINTS = 45.0    # for the full kiln with the fork back on its cradle, ready to fire

OWNER = {spec["goal_slot"]: name for name, spec in g.VESSELS.items()}


def _ramp(err, full, zero):
    return float(np.clip((zero - err) / (zero - full), 0.0, 1.0))


def _pedestal_at(xyz_m):
    """Name of the kiln pedestal whose top face holds this contact point, or None."""
    pt = np.asarray(xyz_m, float) * 1000.0
    for slot in g.KILN_SLOTS:
        top = g.slot_top_xyz(slot)
        if np.linalg.norm(pt[:2] - top[:2]) <= PED_XY_TOL and abs(pt[2] - top[2]) <= PED_Z_TOL:
            return slot
    return None


def _on_cradle(xyz_m):
    """True when a peel-world contact lies on the walnut fork cradle outside the kiln."""
    pt_mm = np.asarray(xyz_m, float) * 1000.0
    fx, fy = g.CRADLE_XY
    return (fx - 260.0 <= pt_mm[0] <= fx + 110.0) and (abs(pt_mm[1] - fy) <= 45.0) and (pt_mm[2] <= 55.0)


def _errors(end_pose, goal_pose, symmetric_z):
    """Position error (mm) and facing error (deg). A vessel symmetric about vertical is checked for tilt only."""
    pe, re = np.asarray(end_pose[:3], float) * 1000.0, R.from_quat(end_pose[3:])
    pg, rg = np.asarray(goal_pose[:3], float) * 1000.0, R.from_quat(goal_pose[3:])
    pos = float(np.linalg.norm(pe - pg))
    if symmetric_z:
        up = re.apply([0.0, 0.0, 1.0])
        return pos, float(np.degrees(np.arccos(np.clip(up[2], -1.0, 1.0))))
    return pos, float(np.degrees((re * rg.inv()).magnitude()))


def score(record, goals):
    rows = deque(maxlen=WINDOW)
    for frame in record:
        rows.append(frame)

    marks = dict.fromkeys(g.VESSELS, 0.0)
    shelves = dict.fromkeys(g.SHELVES, 0.0)
    if len(rows) < WINDOW:
        return dict(progress=0.0, marks=marks, shelves=shelves, ready=0.0)

    goal = goals["kiln"]
    movables = set(g.MOVABLE)
    hits = Counter()
    cradle_hits = 0
    disturbed = set()

    for frame in rows:
        pair_force = defaultdict(float)
        slot_force = defaultdict(float)
        cradle_force = 0.0
        for c in frame["contacts"]:
            fn = float(c["normal_N"])
            pair = frozenset(c["bodies"])
            other = next((b for b in pair if b != "world"), None) if "world" in pair else None
            if other in g.VESSELS:
                # The fixed kiln, trivets and table all report as "world", so the contact point tells them apart.
                slot = _pedestal_at(c["xyz"])
                if slot:
                    slot_force[other, slot] += fn
                elif fn >= FORCE:
                    disturbed.add(other)
            elif other == "peel":
                if _on_cradle(c["xyz"]):
                    cradle_force += fn
                elif fn >= FORCE:
                    disturbed.add("peel")
            else:
                pair_force[pair] += fn
        hits.update(key for key, fn in slot_force.items() if fn >= FORCE)
        cradle_hits += cradle_force >= FORCE
        # A robot, fork or neighbouring vessel touching a piece means it is not yet left in place.
        for pair, fn in pair_force.items():
            if fn >= FORCE:
                disturbed.update(pair & movables)

    begin, end = rows[0]["poses"], rows[-1]["poses"]
    for k in movables:
        dp = float(np.linalg.norm(np.subtract(end[k][:3], begin[k][:3]))) * 1000.0
        da = float(np.degrees((R.from_quat(end[k][3:]) * R.from_quat(begin[k][3:]).inv()).magnitude()))
        if dp > DRIFT_MM or da > DRIFT_DEG:
            disturbed.add(k)

    seated = {v: s for (v, s), n in hits.items() if n >= SHARE * WINDOW and v not in disturbed}
    occupied = set(seated.values())
    errors = {}
    for name, spec in g.VESSELS.items():
        pos, ang = _errors(end[name], goal[name], spec["symmetric_z"])
        errors[name] = [round(pos, 1), round(ang, 1)]
        limits = (VESSEL_TILT_FULL, VESSEL_TILT_ZERO) if spec["symmetric_z"] else (VESSEL_ANG_FULL, VESSEL_ANG_ZERO)
        if seated.get(name) == spec["goal_slot"]:
            marks[name] = min(_ramp(pos, VESSEL_POS_FULL, VESSEL_POS_ZERO), _ramp(ang, *limits))

    # A full shelf or kiln earns its share in proportion to the vessels that match the picture.
    for shelf, slots in g.SHELVES.items():
        if occupied.issuperset(slots):
            shelves[shelf] = float(np.mean([marks[OWNER[s]] for s in slots]))
    pos, ang = _errors(end["peel"], goal["peel"], False)
    errors["peel"] = [round(pos, 1), round(ang, 1)]
    stowed = 0.0
    if cradle_hits >= SHARE * WINDOW and "peel" not in disturbed:
        stowed = min(_ramp(pos, PEEL_POS_FULL, PEEL_POS_ZERO), _ramp(ang, PEEL_ANG_FULL, PEEL_ANG_ZERO))
    ready = stowed * float(np.mean(list(marks.values()))) if occupied.issuperset(g.KILN_SLOTS) else 0.0

    total = VESSEL_POINTS * sum(marks.values()) + SHELF_POINTS * sum(shelves.values()) + READY_POINTS * ready
    return dict(
        progress=round(total / 100.0, 6),
        marks=marks,
        shelves=shelves,
        ready=ready,
        seated=seated,
        fork_stowed=stowed,
        errors=errors,
    )
