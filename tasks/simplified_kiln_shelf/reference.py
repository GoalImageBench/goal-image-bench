"""Deterministic 6-step tool-mediated reference trajectory for simplified_kiln_shelf (public Franka tools only).

Choreography (progress after each step: 0.05 -> 0.10 -> 0.15 -> 0.35 -> 0.55 -> 1.00):
1. Grasp cranked-neck kiln fork (`peel`) from its walnut cradle, scoop `vase_celadon` from `prep_vase`
   and slide it deep onto `L_back`.
2. Scoop `bowl_cobalt` from `prep_bowl` and place it onto `L_front` (blocks `L_back`).
3. Scoop `jar_ochre` from `prep_jar` and slide it deep onto upper-back pedestal `U_back`.
4. Scoop `pitcher_terracotta` from `prep_pitcher` at yaw=+90 deg, rotate -90 deg in midair so its
   spout faces +X out of the kiln mouth, and place it onto `U_front` (blocks `U_back`).
5. Scoop `mug_charcoal` from its coaster and place it on the window-side pedestal `L_side`.
6. Return `peel` cleanly onto its external walnut cradle and release.
"""

import layout as g
import numpy as np

# Vertical offsets for fork TCP (tine top sits FORK_CRANK_Z = 36 mm below TCP):
# - STRADDLE_OFF: tine top at base_z + 10.5 mm (5.5 mm below vessel foot, 6.5 mm above floor)
# - CARRY_OFF:    tine top at base_z + 29.0 mm (+13 mm commanded lift -> ~6 mm clear under full vessel load!)
STRADDLE_Z_OFF = 10.5 + g.FORK_CRANK_Z   # 46.5 mm above slot base_z
CARRY_Z_OFF = 29.0 + g.FORK_CRANK_Z      # 65.0 mm above slot base_z

# Horizontal approach pullback along the fork's insertion axis (mm)
# Kiln back slots sit up to 165 mm behind mouth x=-220; pulling back 255 mm clears mouth by >50 mm!
TABLE_PULL = 80.0
KILN_PULL = 255.0   # from x=-385 -> x_saddle=-130 (tine tips at -167, 53 mm outside mouth x=-220!)

# Lifting drags the low, wide bowl about 4 mm towards the handle, so it is set down that much deeper.
DRAG = {"prep_bowl": 4.0}

SAFE_TRANSIT_Z = 185.0  # mm TCP height -> tine bottom at 145 mm, well clear of tabletop vessels (top <= 64 mm)


def _fork_dir(yaw_deg):
    """Unit XY direction vector along which the fork tines point (yaw=0 -> -X, yaw=-90 -> +Y)."""
    rad = np.deg2rad(yaw_deg)
    return np.array([-np.cos(rad), -np.sin(rad)], float)


def _tcp_for_slot(slot_name, z_off_mm, pullback_mm=0.0):
    """Return [x_m, y_m, z_m, yaw_deg] for the fork TCP aligned with `slot_name`."""
    sx, sy, base_z, yaw = g.SLOTS[slot_name]
    d = _fork_dir(yaw)
    # Tine saddle sits at slot_xy - pullback * d; TCP sits FORK_REACH behind tine saddle!
    tcp_xy = np.array([sx, sy], float) - (g.FORK_REACH + pullback_mm) * d
    return [float(tcp_xy[0] / 1000.0), float(tcp_xy[1] / 1000.0), float((base_z + z_off_mm) / 1000.0), float(yaw)]


def _is_kiln(slot_name):
    return slot_name.startswith(("L_", "U_"))


def _pull_for(slot_name):
    if slot_name in ("L_back", "L_side", "U_back"):
        return KILN_PULL
    if slot_name in ("L_front", "U_front"):
        return KILN_PULL - 85.0  # same mouth exit plane (x_saddle = -130)!
    return TABLE_PULL


def _loaded(slot_name, start_mm, end_mm, step_mm=70.0):
    """Stops along a straight loaded stroke. Short moves keep the speed low so the vessel does not slide on the tines."""
    n = max(1, int(np.ceil(abs(end_mm - start_mm) / step_mm)))
    return [_tcp_for_slot(slot_name, CARRY_Z_OFF, start_mm + (end_mm - start_mm) * i / n) for i in range(1, n + 1)]


def _scoop(slot_name):
    """Waypoints to approach, straddle pedestal, lift vessel cleanly, and withdraw to clear staging."""
    pull = _pull_for(slot_name)
    p_stage_hi = _tcp_for_slot(slot_name, max(CARRY_Z_OFF + 45.0, SAFE_TRANSIT_Z - g.SLOTS[slot_name][2]), pull)
    p_stage_lo = _tcp_for_slot(slot_name, STRADDLE_Z_OFF, pull)
    p_in_lo = _tcp_for_slot(slot_name, STRADDLE_Z_OFF, 0.0)
    p_in_hi = _tcp_for_slot(slot_name, CARRY_Z_OFF, 0.0)
    return [p_stage_hi, p_stage_lo, p_in_lo, p_in_hi, *_loaded(slot_name, 0.0, pull)]


def _deposit(slot_name, deeper_mm=0.0):
    """Waypoints to enter at carry height, lower vessel onto pedestal, and pull fork cleanly out."""
    pull = _pull_for(slot_name)
    p_in_lo = _tcp_for_slot(slot_name, STRADDLE_Z_OFF, -deeper_mm)
    p_out_lo = _tcp_for_slot(slot_name, STRADDLE_Z_OFF, pull)
    p_out_hi = _tcp_for_slot(slot_name, max(CARRY_Z_OFF + 45.0, SAFE_TRANSIT_Z - g.SLOTS[slot_name][2]), pull)
    p_stage_hi = _tcp_for_slot(slot_name, CARRY_Z_OFF, pull)
    return [p_stage_hi, *_loaded(slot_name, pull, -deeper_mm), p_in_lo, p_out_lo, p_out_hi]


def _transit(src_slot, dst_slot):
    """Safe collision-free transit between src exit point and dst entry point at `SAFE_TRANSIT_Z`."""
    p_src_exit = _tcp_for_slot(src_slot, CARRY_Z_OFF, _pull_for(src_slot))
    p_dst_entry = _tcp_for_slot(dst_slot, CARRY_Z_OFF, _pull_for(dst_slot))
    z_hi = max(SAFE_TRANSIT_Z / 1000.0, p_src_exit[2] + 0.02, p_dst_entry[2] + 0.02)
    pts = [[p_src_exit[0], p_src_exit[1], z_hi, p_src_exit[3]]]
    # If yaw changes (e.g. prep_pitcher +90 deg -> U_front 0 deg), rotate smoothly in open front airspace!
    if abs(p_src_exit[3] - p_dst_entry[3]) > 1.0:
        pts.append([0.10, -0.04, z_hi, p_src_exit[3]])
        pts.append([0.10, -0.04, z_hi, p_dst_entry[3]])
    pts.append([p_dst_entry[0], p_dst_entry[1], z_hi, p_dst_entry[3]])
    return pts


def _transfer(src_slot, dst_slot):
    return _scoop(src_slot) + _transit(src_slot, dst_slot) + _deposit(dst_slot, DRAG.get(src_slot, 0.0))


def actions():
    fx, fy, fz = g.CRADLE_XY[0] / 1000.0, g.CRADLE_XY[1] / 1000.0, g.PEEL_REST_Z / 1000.0

    # Step 1: Grasp `peel`, load `vase_celadon` from `prep_vase` -> deep `L_back` (0.05)
    yield dict(tool="gripper", width=0.078)
    yield dict(tool="move_xyzyaw", points=[
        [fx, fy, fz + 0.11, 0.0],
        [fx, fy, fz, 0.0],
    ])
    yield dict(tool="gripper", width=0.0)
    yield dict(tool="move_xyzyaw", points=[
        [fx, fy, SAFE_TRANSIT_Z / 1000.0, 0.0],
        *_transfer("prep_vase", "L_back"),
    ])

    # Step 2: Load `bowl_cobalt` from `prep_bowl` -> `L_front` (0.10)
    yield dict(tool="move_xyzyaw", points=_transfer("prep_bowl", "L_front"))

    # Step 3: Load `jar_ochre` from `prep_jar` -> deep `U_back` (0.15)
    yield dict(tool="move_xyzyaw", points=_transfer("prep_jar", "U_back"))

    # Step 4: Scoop `pitcher_terracotta` from `prep_pitcher` (+90 deg), turn -90 deg -> `U_front` and fill the upper shelf (0.35)
    yield dict(tool="move_xyzyaw", points=_transfer("prep_pitcher", "U_front"))

    # Step 5: Load `mug_charcoal` from the coaster -> `L_side` and fill the lower shelf (0.55)
    yield dict(tool="move_xyzyaw", points=_transfer("cool_pad", "L_side"))

    # Step 6: Return `peel` onto walnut cradle, release, and retract clear (1.00)
    yield dict(tool="move_xyzyaw", points=[
        [fx, fy, SAFE_TRANSIT_Z / 1000.0, 0.0],
        [fx, fy, fz + 0.04, 0.0],
        [fx, fy, fz + 0.002, 0.0],
    ])
    yield dict(tool="gripper", width=0.078)
    yield dict(tool="move_xyzyaw", points=[
        [fx, fy, fz + 0.14, 0.0],
        [0.10, 0.10, 0.34, 0.0],
    ])
