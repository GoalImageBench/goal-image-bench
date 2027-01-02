"""Shared dimensions, masses, pedestal slots, and opening/goal layouts for simplified_kiln_shelf.

All coordinates are in millimetres relative to the tabletop centre (+x right, +y away, +z up).
Masses are in kilograms. Vessel masses correspond to hollow stoneware with walls of a few millimetres.
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

# ---------------------------------------------------------------------------
# Tabletop ceramic test kiln (fixed on the left side of the table, open mouth facing +X)
# Reduced scale: 240 x 216 x 224 mm outside, with thinner walls than a real test kiln, and two 82 mm firing tiers.
# ---------------------------------------------------------------------------
KILN_X_MIN = -460.0
KILN_X_MAX = -220.0     # open loading mouth faces +X
KILN_Y_MIN = -108.0     # camera-facing side closed by steel-framed quartz viewing window (solid collider)
KILN_Y_MAX = 108.0      # rear refractory firebrick wall
KILN_BASE_Z = 24.0      # lower firing shelf floor Z
KILN_MID_BOT = 106.0    # underside of middle cordierite kiln shelf (82 mm clear lower tier)
KILN_MID_TOP = 116.0    # upper firing shelf floor Z (10 mm cordierite slab)
KILN_ROOF_BOT = 198.0   # underside of refractory roof (82 mm clear upper tier)
KILN_ROOF_TOP = 224.0   # exterior top of kiln

# Refractory setter pedestals & wooden tabletop trivets (all 16 mm tall, 22 mm narrow width)
# Twin-tine kiln fork has 28 mm clear inner gap -> straddles every 22 mm pedestal with +-3 mm clearance!
PED_H = 16.0
PED_W = 22.0            # width across the fork straddle axis
PED_L = 24.0            # length along the fork insertion axis

# All named pedestal / trivet slots: (x_mm, y_mm, base_z_mm, yaw_deg)
# yaw_deg = 0 means fork enters along -X (narrow width along Y); yaw_deg = 90 means fork enters along -Y (narrow along X).
SLOTS = {
    # Five refractory setter pedestals inside the two-tier kiln (80 mm & 165 mm past the x=-220 mouth ->
    # even the front pedestals lie strictly beyond Panda's 47 mm bare finger stick-out!).
    # Front and back pedestals share exact Y lanes so empty front pedestals straddle cleanly
    # while occupied front pedestals physically block the +X -> -X corridor to the back!
    "L_back": (-378.0, 32.0, KILN_BASE_Z, 0.0),      # lower back lane (158 mm inside mouth, blocked by L_front!)
    "L_front": (-300.0, 32.0, KILN_BASE_Z, 0.0),     # lower front lane (80 mm inside mouth)
    "U_back": (-385.0, -34.0, KILN_MID_TOP, 0.0),    # upper back lane (165 mm inside mouth, blocked by U_front!)
    "U_front": (-300.0, -34.0, KILN_MID_TOP, 0.0),   # upper front lane (80 mm inside mouth)
    "L_side": (-385.0, -38.0, KILN_BASE_Z, 0.0),     # lower window-side lane (165 mm inside mouth, its own lane)
    # External coaster (holds the mug at the start, in plain view of the station camera)
    "cool_pad": (-55.0, 215.0, 0.0, 0.0),
    # Four tabletop studio prep trivets (center-right workspace, >=25 mm air gap between every fork lane!)
    "prep_vase": (80.0, 130.0, 0.0, 0.0),
    "prep_bowl": (80.0, 35.0, 0.0, 0.0),
    "prep_jar": (80.0, -60.0, 0.0, 0.0),
    "prep_pitcher": (215.0, -155.0, 0.0, 90.0),      # oriented +90 deg -> requires -90 deg midair yaw transfer!
}

# Small inspection lights under the roof and the middle shelf, beside the window and clear of every fork lane:
# (x_mm, y_mm, z_mm) of the mounting face above each light.
LAMPS = {"lamp_upper": (-335.0, -78.0, KILN_ROOF_BOT), "lamp_lower": (-300.0, -78.0, KILN_MID_BOT)}

# Pedestals on each kiln shelf. A shelf counts as full once every one of its pedestals holds a vessel.
SHELVES = {"lower": ("L_back", "L_front", "L_side"), "upper": ("U_back", "U_front")}
KILN_SLOTS = tuple(s for slots in SHELVES.values() for s in slots)

# ---------------------------------------------------------------------------
# Cranked-neck twin-tine kiln fork (`peel`) geometry & cradle
# Origin of `peel` is at its handle grasp centre (TCP target when gripped top-down with yaw=0).
# Tines extend along -X (saddle centre at x = -FORK_REACH); walnut & brass counterbalance butt extends along +X.
# ---------------------------------------------------------------------------
FORK_REACH = 215.0          # mm from grasp centre (x=0) to tine saddle centre (x=-215)
FORK_TINE_INNER_HALF = 14.0 # 28 mm clear inner gap between the two tines
FORK_TINE_W = 8.0           # each tine is 8 mm wide -> outer span 44 mm (y in [-22, +22])
FORK_TINE_T = 4.0           # 4 mm thick stainless steel tines
FORK_CRANK_Z = 36.0         # handle TCP centre sits 36 mm above the tine top surface!
FORK_TINE_TOP_Z = -FORK_CRANK_Z  # local Z of tine top surface (-36 mm)

# Walnut fork cradle at the front-center of the table: holds `peel` dead level & stable at z_tines_bot = 8 mm
CRADLE_XY = (70.0, -175.0)       # world XY of peel's grasp origin when resting on cradle
CRADLE_TINE_BOT_Z = 8.0          # bottom of fork tines rests at z = 8 mm on cradle front bar
PEEL_REST_Z = CRADLE_TINE_BOT_Z + FORK_TINE_T + FORK_CRANK_Z  # = 48.0 mm (world Z of peel grasp origin)

# ---------------------------------------------------------------------------
# Five small glazed stoneware vessels, about two thirds of everyday size
# Foot diameters (44-52 mm) cleanly overhang the 22 mm setter pedestals so the 28 mm fork tines lift them!
# ---------------------------------------------------------------------------
VESSELS = {
    "mug_charcoal": dict(
        foot_w=44.0, height=46.0, mass=0.082, symmetric_z=False,
        start_slot="cool_pad", start_yaw=-90.0,  # handle towards -X, in clear outline from both cameras
        goal_slot="L_side", goal_yaw=-90.0,
    ),
    "vase_celadon": dict(
        foot_w=44.0, height=48.0, mass=0.068, symmetric_z=True,
        start_slot="prep_vase", start_yaw=0.0,
        goal_slot="L_back", goal_yaw=0.0,
    ),
    "bowl_cobalt": dict(
        foot_w=52.0, height=30.0, mass=0.074, symmetric_z=True,
        start_slot="prep_bowl", start_yaw=0.0,
        goal_slot="L_front", goal_yaw=0.0,
    ),
    "jar_ochre": dict(
        foot_w=46.0, height=46.0, mass=0.088, symmetric_z=True,
        start_slot="prep_jar", start_yaw=0.0,
        goal_slot="U_back", goal_yaw=0.0,
    ),
    "pitcher_terracotta": dict(
        foot_w=44.0, height=46.0, mass=0.078, symmetric_z=False,
        start_slot="prep_pitcher", start_yaw=90.0,
        goal_slot="U_front", goal_yaw=0.0,
    ),
}

MOVABLE = ("peel", *VESSELS)


def slot_top_xyz(slot_name):
    x, y, base_z, _ = SLOTS[slot_name]
    return np.array([x, y, base_z + PED_H], float)


def initial_poses():
    """Stable initial poses (xyz_mm, Rotation) in tabletop coordinates."""
    eye = R.identity()
    poses = {
        "kiln": (np.array([0.0, 0.0, 0.0]), eye),
        "peel": (np.array([CRADLE_XY[0], CRADLE_XY[1], PEEL_REST_Z]), eye),
        **{name: (np.array(xyz), eye) for name, xyz in LAMPS.items()},
    }
    for name, spec in VESSELS.items():
        top = slot_top_xyz(spec["start_slot"])
        rot = R.from_euler("z", spec["start_yaw"], degrees=True)
        # Every vessel's local origin sits at its base centre (z = 0 is bottom of foot!)
        poses[name] = (top + [0.0, 0.0, 0.05], rot)
    return poses


def goal_poses():
    """Ideal goal poses (xyz_mm, Rotation) in tabletop coordinates."""
    eye = R.identity()
    poses = {
        "kiln": (np.array([0.0, 0.0, 0.0]), eye),
        "peel": (np.array([CRADLE_XY[0], CRADLE_XY[1], PEEL_REST_Z]), eye),
        **{name: (np.array(xyz), eye) for name, xyz in LAMPS.items()},
    }
    for name, spec in VESSELS.items():
        top = slot_top_xyz(spec["goal_slot"])
        rot = R.from_euler("z", spec["goal_yaw"], degrees=True)
        poses[name] = (top + [0.0, 0.0, 0.05], rot)
    return poses
