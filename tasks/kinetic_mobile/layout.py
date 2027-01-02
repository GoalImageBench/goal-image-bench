"""Shared dimensions, masses, torque equilibrium, and opening/goal layouts for kinetic_mobile.

All coordinates are in millimetres relative to the tabletop centre (+x right, +y away, +z up).
Masses are in kilograms.
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

# ---------------------------------------------------------------------------
# Stand and tier elevations (mm)
# ---------------------------------------------------------------------------
STAND_X = 0.0
STAND_Y = 55.0          # hanging plane Y (open space in front; rear post at Y + 125 mm)
STAND_POST_Y = 180.0    # rear pillar Y
STAND_PIN_Z = 335.0     # top ridge of the stand's horizontal brass suspension pin
YOKE_X = 62.0           # the two balance-rest pads are centred at x = +-YOKE_X
YOKE_Y = 63.0           # and y = YOKE_Y
YOKE_TOP_Z = 281.5      # with their tops 13.5 mm below the level bar_top

# Beam cross-sections (mm)
BEAM_THICK_Y = 12.0     # front-to-back thickness
BEAM_HEIGHT_Z = 14.0    # vertical height of the beam body
TOP_NOTCH_DEPTH = 5.0   # 90-degree V-notch on bar_top (holds sub-beams up to tilt stop)
SUB_NOTCH_DEPTH = 4.0   # 120-degree V-notch on lower bars (dumps uncounterbalanced hooks)

# Distance from a beam's own suspension pivot crest down to its top surface (mm)
# Keeps every beam's effective CoM strictly below its pivot AND gives a generous 24 mm vertical
# mast window over the 8 mm brass pin for effortless horizontal +Y threading.
BAR_MAST_H = 26.0       # bar_top: stand pin Z=335 -> bar_top top Z=309, bottom Z=295
SUB_DROP_LEFT = 84.0    # bar_top notch floor (306) -> bar_left top (222), bottom (208)
SUB_DROP_RIGHT = 94.0   # bar_top notch floor (306) -> bar_right top (212), bottom (198)

# Beam specifications: length (mm), mass (kg), notch X positions (mm), color tag
BEAMS = {
    "bar_top": dict(
        length=280.0,
        mass=0.080,
        notches=(-120.0, -80.0, -40.0, 40.0, 80.0, 120.0),
        notch_depth=TOP_NOTCH_DEPTH,
        notch_half_w=6.0,   # ~100 deg V-notch
    ),
    "bar_left": dict(
        length=180.0,
        mass=0.040,
        notches=(-72.0, -48.0, -24.0, 24.0, 48.0, 72.0),
        notch_depth=SUB_NOTCH_DEPTH,
        notch_half_w=7.0,   # ~120 deg shallow V-notch
    ),
    "bar_right": dict(
        length=156.0,
        mass=0.060,
        notches=(-60.0, -30.0, 30.0, 60.0),
        notch_depth=SUB_NOTCH_DEPTH,
        notch_half_w=7.0,   # ~120 deg shallow V-notch
    ),
}

# Target suspension tree: child -> (parent, local_notch_x_mm, mass_kg, stem_drop_mm, shape)
# stem_drop_mm is vertical drop from the parent notch floor to the ornament body's top edge.
ORNAMENTS = {
    "crescent_ceramic": dict(
        parent="bar_left", notch_x=-72.0, mass=0.064, stem_drop=46.0, body_h=44.0, body_w=34.0, body_t=16.0
    ),
    "orb_brass": dict(
        parent="bar_left", notch_x=48.0, mass=0.096, stem_drop=78.0, body_h=34.0, body_w=34.0, body_t=22.0
    ),
    "ring_slate": dict(
        parent="bar_right", notch_x=-60.0, mass=0.105, stem_drop=54.0, body_h=46.0, body_w=42.0, body_t=16.0
    ),
    "prism_ivory": dict(
        parent="bar_right", notch_x=30.0, mass=0.060, stem_drop=48.0, body_h=38.0, body_w=20.0, body_t=18.0
    ),
    "drop_copper": dict(
        parent="bar_right", notch_x=60.0, mass=0.075, stem_drop=76.0, body_h=44.0, body_w=24.0, body_t=18.0
    ),
}

SUB_ATTACH = {
    "bar_left": ("bar_top", -120.0, SUB_DROP_LEFT),
    "bar_right": ("bar_top", 80.0, SUB_DROP_RIGHT),
}

MOVABLE = ("bar_top", "bar_left", "bar_right", *ORNAMENTS)


def verify_equilibrium():
    """Assert exact static torque balance at every tier (within 1e-6 kg*mm)."""
    sub_mass = {}
    for bar in ("bar_left", "bar_right"):
        kids = [(o["notch_x"], o["mass"]) for o in ORNAMENTS.values() if o["parent"] == bar]
        tau = sum(x * m for x, m in kids)
        assert abs(tau) < 1e-9, f"{bar} torque imbalance: {tau}"
        sub_mass[bar] = BEAMS[bar]["mass"] + sum(m for _, m in kids)
    top_tau = sum(nx * sub_mass[b] for b, (_, nx, _) in SUB_ATTACH.items())
    assert abs(top_tau) < 1e-9, f"bar_top torque imbalance: {top_tau}"
    return sub_mass


verify_equilibrium()


def bar_top_z():
    """World Z of bar_top's body origin (centre of its main beam rectangle)."""
    return STAND_PIN_Z - BAR_MAST_H - BEAM_HEIGHT_Z / 2.0


def notch_floor_z(bar_name):
    """World Z of the V-notch valley floor of a level beam in the goal pose."""
    if bar_name == "bar_top":
        top_surface = STAND_PIN_Z - BAR_MAST_H
    else:
        parent, _, drop = SUB_ATTACH[bar_name]
        top_surface = notch_floor_z(parent) - drop
    return top_surface - BEAMS[bar_name]["notch_depth"]


def goal_poses():
    """Ideal balanced upright poses in tabletop coordinates (xyz_mm, Rotation).

    Origin convention for every movable body:
    - stand: origin at (STAND_X, STAND_Y, 0), upright (+z up, +y back).
    - bar_top: origin at centre of main beam rectangle (x=0, y=0, z=0), upright.
      Its top surface is at local z = +BEAM_HEIGHT_Z/2, pivot saddle valley at z = +BEAM_HEIGHT_Z/2 + BAR_MAST_H.
    - bar_left / bar_right: origin at centre of main beam rectangle, upright.
      Its top hook saddle valley is at local z = +BEAM_HEIGHT_Z/2 + SUB_DROP_{LEFT|RIGHT}.
    - ornaments: origin at centre of ornament body, upright.
      Its top hook saddle valley is at local z = +body_h/2 + stem_drop.
    """
    eye = R.identity()
    poses = {"stand": (np.array([STAND_X, STAND_Y, 0.0]), eye)}

    z_top = bar_top_z()
    poses["bar_top"] = (np.array([STAND_X, STAND_Y, z_top]), eye)

    for bname, (parent, nx, drop) in SUB_ATTACH.items():
        p_xyz = poses[parent][0]
        nfz = notch_floor_z(parent)
        bz = nfz - drop - BEAM_HEIGHT_Z / 2.0
        poses[bname] = (np.array([p_xyz[0] + nx, STAND_Y, bz]), eye)

    for oname, spec in ORNAMENTS.items():
        p_xyz = poses[spec["parent"]][0]
        nfz = notch_floor_z(spec["parent"])
        oz = nfz - spec["stem_drop"] - spec["body_h"] / 2.0
        poses[oname] = (np.array([p_xyz[0] + spec["notch_x"], STAND_Y, oz]), eye)

    return poses


def initial_poses(rest_map):
    """Stable tabletop starting poses where every loose piece lies in exact static rest on z = 0.

    `rest_map` maps each movable body name -> (base_rot, z_mm) from `mobile.flat_rest_pose(name)`.
    """
    eye = R.identity()

    def flat(x, y, yaw_deg, name):
        base_rot, z_mm = rest_map[name]
        rot = R.from_euler("z", yaw_deg, degrees=True) * base_rot
        return (np.array([float(x), float(y), float(z_mm)]), rot)

    poses = {"stand": (np.array([STAND_X, STAND_Y, 0.0]), eye)}

    # Three beams & five ornaments spaced with at least 20 mm between any two pieces
    # Under flat_x (R_x(-90 deg)), each piece's hook extends toward +Y (rotated by yaw_deg).
    poses["bar_top"] = flat(0.0, -235.0, 0.0, "bar_top")          # x in [-140, +140], y in [-258, -195]
    poses["bar_left"] = flat(-245.0, -105.0, 0.0, "bar_left")     # x in [-335, -155], y in [-126, -12]
    poses["bar_right"] = flat(235.0, -105.0, 0.0, "bar_right")    # x in [+157, +313], y in [-126, -12]

    # Five ornaments well clear of beams and stand base (stand base is y in [+115, +235], x in [-88, +88])
    poses["crescent_ceramic"] = flat(-235.0, 42.0, 0.0, "crescent_ceramic")
    poses["ring_slate"] = flat(-105.0, -110.0, 0.0, "ring_slate")
    poses["drop_copper"] = flat(0.0, -115.0, 0.0, "drop_copper")
    poses["orb_brass"] = flat(110.0, -110.0, 0.0, "orb_brass")
    poses["prism_ivory"] = flat(235.0, 42.0, 0.0, "prism_ivory")

    return poses
