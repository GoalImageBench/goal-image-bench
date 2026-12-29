"""Grade the released desk, its articulated hardware and the fit of the book row."""

from collections import Counter, deque

import numpy as np
from bookends import FOOT, HEIGHT, TOE
from lamp import CUTOFF
from layout import BOOKS, SIZE
from scipy.spatial.transform import Rotation


def pose(row):
    return np.array(row[:3]) * 1000, Rotation.from_quat(row[3:])


def angle(a, b):
    return np.degrees((a.inv() * b).magnitude())


def switched_on(poses):
    # Use the same relative +X twist as the scene light.
    r = pose(poses["lamp"])[1].inv() * pose(poses["switch"])[1]
    x, _, _, w = r.as_quat(canonical=True)
    return 2 * np.arctan2(x, w) > CUTOFF


def score(record, goals):
    last = record.last
    final = {k: pose(p) for k, p in last["poses"].items()}
    target = {k: pose(p) for k, p in goals["desk"].items()}
    labels = (
        "volumes",
        "seams",
        "bookends",
        "middle",
        "compact",
        "coaster",
        "mug",
        "mouse",
        "pods",
        "screen",
        "lamp",
        "switch",
    )
    points = dict.fromkeys(labels, 0)
    # A rising edge must coincide with a real press. The final state
    # still follows the actual rocker after the fingers withdraw.
    on = switched_on(record.first["poses"])
    initially_off = not on
    pressed = False
    last_touch = -1
    frames = deque(maxlen=18)
    for frame in record:
        if frame["seconds"] >= last["seconds"] - 0.5:
            frames.append(frame)
        if any(
            "switch" in c["bodies"] and any("_yam_tip_" in name for name in c["bodies"]) and c["normal_N"] > 0
            for c in frame["contacts"]
        ):
            last_touch = frame["seconds"]
        now = switched_on(frame["poses"])
        if now and not on:
            pressed = frame["seconds"] - last_touch <= 0.1
        on = now
    if last["seconds"] - frames[0]["seconds"] < 0.45:
        return dict(progress=0.0, points=points)

    contacts = Counter()
    released = set(final)
    for frame in frames:
        pairs = set()
        for c in frame["contacts"]:
            if c["normal_N"] < 0.02:
                continue
            a, b = c["bodies"]
            if "_yam_" in a or "_yam_" in b:
                released.difference_update((a, b))
            if b in BOOKS:
                a, b = b, a
            if a in BOOKS and b in ("west", "east"):
                # Distinguish weight on a foot from side pressure on a wall.
                p, r = pose(frame["poses"][b])
                x, y, z = r.inv().apply(np.array(c["xyz"]) * 1000 - p)
                if abs(y) > 35.5:
                    continue
                inward = x if b == "west" else -x
                # The 32 mm tongue terminates in a half circle.
                reach = TOE - 16 + np.sqrt(max(0, 16**2 - y**2))
                if abs(y) <= 16.5 and abs(z - FOOT) < 0.8 and 4 < inward < reach + 0.5:
                    pairs.add(frozenset((a, b, "foot")))
                elif abs(x) <= 1 and 3 < z < HEIGHT + 0.5:
                    pairs.add(frozenset((a, b, "wall")))
            else:
                pairs.add(frozenset((a, b)))
        contacts.update(pairs)
        for name, p in frame["poses"].items():
            xyz, rot = pose(p)
            x, r = final[name]
            if np.linalg.norm(xyz - x) > 1.5 or angle(rot, r) > 2:
                released.discard(name)

    def touching(*keys):
        return contacts[frozenset(keys)] >= 0.8 * len(frames)

    def placed(name, distance=10, degrees=6):
        p, r = final[name]
        q, s = target[name]
        if name == "coaster":
            tilt = r.as_matrix()[2, 2] > np.cos(np.radians(4))
            aligned = tilt and max(abs(r.as_matrix()[0, :2])) >= np.cos(np.radians(degrees))
        elif name == "mouse":
            # The white shell and its two rails have half-turn symmetry.
            aligned = min(angle(r, s), angle(r, s * Rotation.from_euler("z", np.pi))) <= degrees
        else:
            aligned = angle(r, s) <= degrees
        return (
            name in released
            and np.linalg.norm(p[:2] - q[:2]) <= distance
            and abs(p[2] - q[2]) <= 2
            and aligned
        )

    # Feet must carry book edges, and the walls must separately bear
    # against the outer covers. Count each foot and each book only once.
    feet = {}
    for name in ("west", "east"):
        p, r = final[name]
        if abs(p[2]) <= 1.5 and touching(name, "world") and r.as_matrix()[2, 2] >= np.cos(np.radians(5)):
            feet[name] = (p, r)
    standing = set()
    supported = {name: [] for name in feet}
    for k, (_, _, h) in zip(BOOKS, SIZE):
        p, r = final[k]
        if k not in released or abs(r.as_matrix()[2, 2]) < np.cos(np.radians(6)):
            continue
        if abs(p[2] - h / 2) <= 1.5 and touching(k, "world"):
            standing.add(k)
        for name, (x, rot) in feet.items():
            z = rot.inv().apply(p - x)[2]
            if abs(z - h / 2 - FOOT) <= 2 and touching(k, name, "foot"):
                supported[name].append(k)
                standing.add(k)

    # A clamped 60 g exercise book can transfer its entire load through
    # the two opposing faces. Both neighbours must themselves stand.
    def braced(book):
        p, r = final[book]
        sides = {
            np.sign(r.inv().apply(final[k][0] - p)[0]) for k in standing if k != book and touching(k, book)
        }
        return {-1, 1} <= sides

    wb, r = final["workbook"]
    if (
        "workbook" in released
        and abs(wb[2] - SIZE[3][2] / 2) <= 1.5
        and abs(r.as_matrix()[2, 2]) >= np.cos(np.radians(6))
        and braced("workbook")
    ):
        standing.add("workbook")
    middle = [name for name in BOOKS[2:4] if name in standing and braced(name)]
    points["middle"] = 4 * len(middle)

    # Check each title in its absolute slot with the lettering upright.
    # For local seams only, a half-turn about the spine normal preserves
    # the direction of the spine and the shape of the contact surfaces.
    volumes, fronts = [], {}
    flip = Rotation.from_euler("y", np.pi)
    for k in BOOKS:
        if k not in standing:
            continue
        p, r = final[k]
        q, s = target[k]
        if angle(r, s) <= 6 and np.linalg.norm(p[:2] - q[:2]) <= 15:
            volumes.append(k)
        front = r if r.as_matrix()[2, 2] >= 0 else r * flip
        if front.as_matrix()[1, 1] > 1e-6:
            fronts[k] = front
    points["volumes"] = 2 * len(volumes)
    seams = []
    desk_aligned = True
    for a, b in zip(BOOKS, BOOKS[1:]):
        if a not in fronts or b not in fronts:
            continue
        pitch = final[b][0] - final[a][0]
        expected = target[b][0] - target[a][0]
        dx, dy, _ = fronts[a].inv().apply(pitch) - expected
        if pitch[0] > 0 and abs(dx) <= 2.5 and abs(dy) <= 4 and angle(fronts[a], fronts[b]) <= 3:
            seams.append((a, b))
            desk_aligned &= abs(pitch[0] - expected[0]) <= 2.5 and abs(pitch[1] - expected[1]) <= 4
    points["seams"] = 3 * len(seams)

    # The outer two books press on each foot. Score this support even
    # before the wall is tight, independently of title order and slot.
    candidates = []
    for name, (p, r) in feet.items():
        if name not in released or len(supported[name]) < 2:
            continue
        sign = 1 if name == "west" else -1
        role = "west" if sign * r.as_matrix()[0, 0] >= 0 else "east"
        loc = {k: r.inv().apply(final[k][0] - p) for k in supported[name]}
        outer, inner = sorted(loc, key=lambda k: sign * loc[k][0])[:2]
        # A loaded bookend joins the row when force can pass
        # from its two standing volumes to a third one further in.
        if not touching(outer, inner) or not any(
            touching(inner, k) and sign * r.inv().apply(final[k][0] - final[inner][0])[0] > 0
            for k in standing - {outer, inner}
        ):
            continue
        width = SIZE[BOOKS.index(outer)][0]
        dx = sign * loc[outer][0] - (width / 2 + FOOT / 2)
        dy = abs(loc[outer][1]) - abs(target[outer][0][1] - target[role][0][1])
        tight = touching(outer, name, "wall") and abs(dx) <= 2.5 and abs(dy) <= 7
        candidates.append((6 if tight else 3, name, role, outer, inner))

    # Count a side and its books only once if both supports face the same
    # way or a short row bridges two feet.
    seen, pairs, fitted = set(), {}, []
    for value, name, role, outer, inner in sorted(candidates, reverse=True):
        if role in pairs or outer in seen or inner in seen:
            continue
        seen.update((outer, inner))
        pairs[role] = (outer, inner)
        points["bookends"] += value
        if value == 6:
            fitted.append(name)
            p, r = final[name]
            q, s = target[role]
            if role != name:
                s = s * Rotation.from_euler("z", np.pi)
            wall = final[outer][0] - p - (target[outer][0] - q)
            desk_aligned &= angle(r, s) <= 5 and abs(wall[0]) <= 2.5 and abs(wall[1]) <= 7
    if (
        desk_aligned
        and points["middle"] == 8
        and len(volumes) == 6
        and len(seams) == 5
        and len(fitted) == 2
        and all(touching(a, b) for a, b in seams)
        and pairs.get("west") == BOOKS[:2]
        and pairs.get("east") == BOOKS[-2:][::-1]
        and touching("three_body", "world")
    ):
        span = abs(final["east"][0][0] - final["west"][0][0])
        expected = target["east"][0][0] - target["west"][0][0]
        errors = np.array([final[k][0] - target[k][0] for k in BOOKS])
        if (
            abs(span - expected) <= 3
            and np.ptp(errors[:, 1]) <= 5
            and np.max(abs(errors[:, :2])) <= 8
            and np.max(abs(errors[:, 2])) <= 2
        ):
            points["compact"] = 8

    for name, value in (("coaster", 4), ("mouse", 4)):
        if placed(name) and touching(name, "world"):
            points[name] = value
    # The case frame starts at the USB-C end, so measure its centre on the table.
    if "pods" in released and touching("pods", "world"):
        p, r = final["pods"]
        q, s = target["pods"]
        centre = [0, 0, 23.1]
        offset = p + r.apply(centre) - q - s.apply(centre)
        if (
            np.linalg.norm(offset[:2]) <= 10
            and abs(offset[2]) <= 2
            and abs(r.as_matrix()[2, 1]) >= np.cos(np.radians(6))
        ):
            # Either broad face can be on top. Local +Z points from the USB-C port to the lid.
            aligned = (s.inv() * r).as_matrix()[2, 2] >= np.cos(np.radians(6))
            points["pods"] = 4 + 3 * int(aligned)
    # The square flat is 97.8 mm wide. Check the footprint in the
    # coaster frame and centre continuously within the 17.9 mm margin.
    cup, upright = final["mug"]
    pad, mat = final["coaster"]
    offset = mat.inv().apply(cup - pad)
    distance = np.linalg.norm(offset[:2])
    if (
        {"mug", "coaster"} <= released
        and touching("coaster", "world")
        and touching("mug", "coaster")
        and upright.as_matrix()[2, 2] >= np.cos(np.radians(6))
        and abs(offset[2] - 10) <= 2
        and mat.as_matrix()[2, 2] >= np.cos(np.radians(4))
        and max(abs(offset[:2])) <= 17.9
    ):
        centered = float(np.clip((17.9 - distance) / 12.9, 0, 1))
        points["mug"] = 2 + 2 * centered + 2 * int(placed("mug", degrees=10))

    for base, part, label in (
        ("laptop", "screen", "screen"),
        ("lamp", "shade", "lamp"),
        ("lamp", "switch", "switch"),
    ):
        if not (placed(base) and placed(part) and touching(base, "world") and touching(base, part)):
            continue
        p, r = final[base]
        q, s = target[base]
        hinge = r.inv().apply(final[part][0] - p) - s.inv().apply(target[part][0] - q)
        error = angle(r.inv() * final[part][1], s.inv() * target[part][1])
        if label == "switch":
            if (
                initially_off
                and pressed
                and all(switched_on(f["poses"]) for f in frames)
                and np.linalg.norm(hinge) <= 2
                and error <= 7
            ):
                points[label] = 8
        elif np.linalg.norm(hinge) <= 3 and error <= 6:
            points[label] = 10 if label == "screen" else 6
    return dict(
        progress=sum(points.values()) / 100,
        points=points,
        volumes=volumes,
        middle=middle,
        seams=seams,
        fitted=sorted(fitted),
        supported_pairs=pairs,
    )
