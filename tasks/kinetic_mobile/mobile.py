"""Procedural rigid-body geometry, compound convex hulls, and PBR/wood textures for kinetic_mobile.

All internal construction uses millimetres; exported trimesh objects are scaled to metres.
Every movable piece has its geometric centre of mass aligned to local (x=0, y=0) beneath its
pivot/hook saddle so balanced hangs sit dead level in X-Z and plumb in Y-Z.
"""

from functools import lru_cache

import layout as g
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import ConvexHull


# ---------------------------------------------------------------------------
# Low-level convex mesh helpers (millimetres)
# ---------------------------------------------------------------------------
def box(cx, cy, cz, sx, sy, sz):
    return trimesh.creation.box([sx, sy, sz]).apply_translation((cx, cy, cz))


def prism_xz(profile_xz, thick_y, cy=0.0):
    """Extrude a 2D convex polygon in (x, z) along Y centred at cy."""
    pts = np.array([(x, cy + dy, z) for x, z in profile_xz for dy in (-thick_y / 2, thick_y / 2)], float)
    return trimesh.convex.convex_hull(pts)


def prism_yz(profile_yz, thick_x, cx=0.0):
    """Extrude a 2D convex polygon in (y, z) along X centred at cx."""
    pts = np.array([(cx + dx, y, z) for y, z in profile_yz for dx in (-thick_x / 2, thick_x / 2)], float)
    return trimesh.convex.convex_hull(pts)


# Satin brass for every fitting: linear RGB, roughness, metallic. Fully metallic brass turns olive in the station light.
BRASS = ((0.87, 0.57, 0.28), 0.28, 0.72)


def rgb(hex_str):
    return np.frombuffer(bytes.fromhex(hex_str), dtype=np.uint8) / 255.0


@lru_cache(maxsize=1)
def _wood_grain():
    rng = np.random.default_rng(421)
    shape = (512, 768)

    def smooth(sy, sx):
        a = gaussian_filter(rng.normal(size=shape), [sy, sx], mode="wrap")
        return a / a.std()

    y, x = np.indices(shape)
    radial = y + 4.0 * smooth(36, 90) + 0.5 * smooth(5, 16)
    bands = np.sin(0.36 * radial + 0.25 * np.sin(0.72 * radial))
    late = np.maximum(bands, 0.0) ** 4
    return 0.98 - 0.13 * late + 0.035 * smooth(2.5, 48) + 0.025 * smooth(0.3, 8)


def textured_wood(meshes, base_hex, seed_shift=0):
    """Concatenate convex pieces and apply procedural wood-grain UV texture (input mm -> output m)."""
    mesh = trimesh.util.concatenate(meshes)
    x, y, z = mesh.vertices.T
    u = x + 0.18 * y - 0.07 * z
    v = z + 0.72 * y + 0.04 * x
    u = (u - u.min()) / max(u.max() - u.min(), 1.0) * 0.94 + 0.03
    v = (v - v.min()) / max(v.max() - v.min(), 1.0) * 0.94 + 0.03
    grain = np.roll(_wood_grain(), (73 * seed_shift, 131 * seed_shift), axis=(0, 1))
    img = Image.fromarray(np.clip(grain[:, :, None] * rgb(base_hex) * 255, 0, 255).astype(np.uint8))
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.column_stack([u, v]), image=img)
    return mesh.apply_scale(0.001)


def to_metres(meshes):
    return [m.copy().apply_scale(0.001) for m in meshes]


def sheath(hulls, pad=0.25):
    """Grow each convex piece `pad` mm per side about its own centre so a visual overlay fully encloses it."""
    out = []
    for m in hulls:
        lo, hi = m.bounds
        mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0
        out.append(m.copy().apply_translation(-mid).apply_scale((half + pad) / half).apply_translation(mid))
    return out


# ---------------------------------------------------------------------------
# Beam with crisp V-notches along its top edge (compound convex hulls, mm)
# ---------------------------------------------------------------------------
def beam_body_hulls(length, notches, notch_depth, notch_half_w):
    """Build a beam centred at (0, 0, 0) with V-notches cut into its top edge z = +H/2.

    The lower uncut spine runs from z = -H/2 to z = +H/2 - notch_depth; trapezoidal tooth
    blocks between notches rise to z = +H/2 with crisp angled V-walls.
    """
    h = g.BEAM_HEIGHT_Z
    ty = g.BEAM_THICK_Y
    z_bot = -h / 2.0
    z_top = h / 2.0
    z_floor = z_top - notch_depth
    half_l = length / 2.0

    # Uncut lower beam core
    hulls = [box(0.0, 0.0, (z_bot + z_floor) / 2.0, length, ty, z_floor - z_bot)]

    # Upper teeth between notches (each tooth is a single convex trapezoid in X-Z)
    # Notch i has valley at x = nx (z = z_floor) and top lips at nx - w and nx + w (z = z_top).
    # We leave a tiny 1.0 mm flat valley floor so contacts seat cleanly without razor singularity.
    vf = 0.8
    sorted_n = sorted(notches)
    # Left end cap up to first notch
    segments = [(-half_l, -half_l, sorted_n[0] - notch_half_w, sorted_n[0] - vf)]
    for a, b in zip(sorted_n, sorted_n[1:]):
        segments.append((a + vf, a + notch_half_w, b - notch_half_w, b - vf))
    # Right end cap after last notch
    segments.append((sorted_n[-1] + vf, sorted_n[-1] + notch_half_w, half_l, half_l))

    for x0_bot, x0_top, x1_top, x1_bot in segments:
        if x1_bot - x0_bot < 0.5:
            continue
        prof = [
            (x0_bot, z_floor),
            (x1_bot, z_floor),
            (x1_top, z_top),
            (x0_top, z_top),
        ]
        hulls.append(prism_xz(prof, ty, cy=0.0))
    return hulls


# ---------------------------------------------------------------------------
# Front-open inverted-J brass saddle hook (mm, relative to saddle contact z = 0)
# ---------------------------------------------------------------------------
def j_hook_hulls(saddle_z, stem_bottom_z, hook_width_x=6.0):
    """Build an open inverted-J hook whose bottom contact ridge rests at z = saddle_z.

    Cross-section in Y-Z plane around parent beam (beam Y in [-6, +6], top at saddle_z + 5,
    bottom at saddle_z - 9):
    - Top wedge saddle sits in the parent V-notch at z = saddle_z .. saddle_z + 5, Y in [-8, +8].
    - Back catch lip drops along Y in [+7.8, +11.2], z = saddle_z - 4 .. saddle_z + 6
      (clears parent back face +6 by 1.8 mm; clears parent top during +Y approach at z_off=+14).
    - Front drop leg runs along Y in [-11.4, -7.8], z = saddle_z - 25 .. saddle_z + 6
      (clears parent front face -6 by 1.8 mm and parent bottom -9 by 16 mm).
    - Return elbow brings the stem back to Y = 0 at z = saddle_z - 29 .. saddle_z - 25.
    - Central vertical hanger stem descends along Y in [-2.8, +2.8] down to stem_bottom_z.
    """
    hw = hook_width_x
    hulls = []

    # 1. Saddle bridge (beveled underside to self-center in the V-notch, 19 mm Y throat for +-3.5 mm play!)
    saddle_prof = [
        (-1.2, saddle_z),
        (1.2, saddle_z),
        (hw / 2.0, saddle_z + 2.8),
        (hw / 2.0, saddle_z + 6.2),
        (-hw / 2.0, saddle_z + 6.2),
        (-hw / 2.0, saddle_z + 2.8),
    ]
    hulls.append(prism_xz(saddle_prof, 19.0, cy=0.0))

    # 2. Back catch lip (Y in [+9.5, +12.7], clears +-6 mm beam by 3.5 mm so +Y approach never snags!)
    hulls.append(box(0.0, 11.1, saddle_z + 1.35, hw, 3.2, 9.7))

    # 3. Front drop leg (Y in [-12.9, -9.5], descends to saddle_z - 29 -> generous clearance below parent)
    leg_top = saddle_z + 6.2
    leg_bot = saddle_z - 29.0
    hulls.append(box(0.0, -11.2, (leg_top + leg_bot) / 2.0, hw, 3.4, leg_top - leg_bot))

    # 4. Return elbow from front drop leg back to Y = 0 (z in [saddle_z - 33, saddle_z - 29])
    hulls.append(box(0.0, -5.0, saddle_z - 31.0, hw, 15.8, 4.0))

    # 5. Central hanger stem down to stem_bottom_z
    stem_top = saddle_z - 32.5
    if stem_top > stem_bottom_z + 0.5:
        hulls.append(box(0.0, 0.0, (stem_top + stem_bottom_z) / 2.0, hw, 5.6, stem_top - stem_bottom_z))

    return hulls


# ---------------------------------------------------------------------------
# Fixed Arch Stand (stand, origin at (STAND_X, STAND_Y, 0), mm)
# ---------------------------------------------------------------------------
def build_stand():
    """Heavy dark-walnut arch stand with brass 66-deg knife-ridge suspension pin at (0, 0, STAND_PIN_Z).

    The pin is cantilevered forward from the rear drop neck with a compact front end-cap nib
    so bar_top threads horizontally (+Y) at +11 mm clearance and lowers cleanly onto the ridge.
    """
    dy_post = g.STAND_POST_Y - g.STAND_Y  # +125 mm behind hanging plane
    pz = g.STAND_PIN_Z

    wood_hulls = [
        # Broad base plinth resting solidly on z = 0
        box(0.0, dy_post - 5.0, 8.0, 176.0, 120.0, 16.0),
        # Vertical rear column
        box(0.0, dy_post, (16.0 + pz + 32.0) / 2.0, 22.0, 22.0, (pz + 32.0) - 16.0),
        # Top cantilevered arm extending forward to rear cheek (y >= +10.0 mm -> leaves entire mast zone open!)
        box(0.0, (dy_post + 11.0 + 10.0) / 2.0, pz + 24.0, 22.0, (dy_post + 11.0) - 10.0, 16.0),
        # Drop neck behind the suspension pin (y in [+10.0, +24.0], z from pz-16 to pz+18)
        box(0.0, 17.0, pz + 1.0, 22.0, 14.0, 34.0),
    ]

    # Brass 66-deg (33-deg half-angle) knife-ridge pin at y in [-7.0, +7.0] (14 mm gap for 12 mm mast).
    # Paired with bar_top's 90-deg (45-deg half-angle) mast arch -> rock-solid +-12 deg mechanical tilt stop
    # with 33 deg remaining lock slope on the opposite roof face (impossible to jump off under load)!
    pin_prof = [
        (-0.8, pz),
        (0.8, pz),
        (6.0, pz - 8.0),
        (6.0, pz - 9.0),
        (-6.0, pz - 9.0),
        (-6.0, pz - 8.0),
    ]
    brass_hulls = [
        # Back retaining cheek (y in [+7.0, +10.0])
        box(0.0, 8.5, pz - 4.0, 22.0, 3.0, 24.0),
        # Knife-ridge horizontal pin (y in [-7.0, +7.0])
        prism_xz(pin_prof, 14.0, cy=0.0),
        # Compact front retaining end-cap nib (y in [-9.3, -7.0], z in [pz-9, pz+1], width 6 mm)
        box(0.0, -8.15, pz - 4.0, 6.0, 2.3, 10.0),
        # Classic apothecary/balance-scale brass tilt-rest yoke at x = +-62 mm, z_top = 281.5 mm
        # (13.5 mm below balanced bar_top -> floats completely free at 0 deg, catches +-12.5 deg imbalance)
        box(0.0, (dy_post + 18.0) / 2.0, 276.0, 8.0, dy_post - 18.0, 6.0),   # rear stem from column
        box(0.0, 18.0, 276.0, 130.0, 6.0, 6.0),                            # rear crossbar (x in [-65, +65])
        # Left and right rest pads (y in [-2, +18], z_top=281.5). score.py locates yoke contacts from the same numbers.
        box(-g.YOKE_X, g.YOKE_Y - g.STAND_Y, g.YOKE_TOP_Z - 3.0, 6.0, 20.0, 6.0),
        box(g.YOKE_X, g.YOKE_Y - g.STAND_Y, g.YOKE_TOP_Z - 3.0, 6.0, 20.0, 6.0),
    ]

    visual_wood = textured_wood(wood_hulls, "4a3425", seed_shift=0)
    visual_brass = trimesh.util.concatenate(brass_hulls).apply_scale(0.001)
    # Decorative brass base plaque
    plaque = box(0.0, dy_post - 58.0, 16.4, 52.0, 12.0, 0.8).apply_scale(0.001)
    visual_brass = trimesh.util.concatenate([visual_brass, plaque])

    all_hulls = to_metres(wood_hulls + brass_hulls)
    return dict(
        solid=visual_wood,
        hulls=all_hulls,
        visuals=[(visual_brass, *BRASS)],
        friction=0.45,
    )


# ---------------------------------------------------------------------------
# Upper Main Beam (bar_top, maple, 90-deg inverted-V saddle over stand pin)
# ---------------------------------------------------------------------------
def build_bar_top():
    spec = g.BEAMS["bar_top"]
    wood = beam_body_hulls(spec["length"], spec["notches"], spec["notch_depth"], spec["notch_half_w"])

    # Central upright mast with 90-deg inverted-V arch (45-deg half-angle) over 66-deg brass pin.
    # Split each cheek into a vertical pillar + strictly-convex upper roof trapezoid so convex_hull
    # preserves the full +-14.8 mm open throat below z_apex - 14.0!
    z_top = g.BEAM_HEIGHT_Z / 2.0
    z_apex = z_top + g.BAR_MAST_H
    z_knee = z_apex - 14.0
    arch_top = z_apex + 7.5
    ty = g.BEAM_THICK_Y
    left_pillar = box(-18.4, 0.0, (z_top + z_knee) / 2.0, 7.2, ty, z_knee - z_top)
    right_pillar = box(18.4, 0.0, (z_top + z_knee) / 2.0, 7.2, ty, z_knee - z_top)
    left_roof = prism_xz([
        (-22.0, z_knee),
        (-14.8, z_knee),
        (-0.8, z_apex),
        (-0.8, arch_top),
        (-22.0, arch_top),
    ], ty, cy=0.0)
    right_roof = prism_xz([
        (14.8, z_knee),
        (22.0, z_knee),
        (22.0, arch_top),
        (0.8, arch_top),
        (0.8, z_apex),
    ], ty, cy=0.0)
    cap_bridge = box(0.0, 0.0, arch_top - 2.0, 44.0, ty, 4.0)

    # Lower central grip boss (clean flat grasp target for Dual YAM jaws without hitting any notches!)
    grip_boss = box(0.0, 0.0, -g.BEAM_HEIGHT_Z / 2.0 - 8.0, 26.0, ty, 16.0)

    all_mm = wood + [left_pillar, right_pillar, left_roof, right_roof, cap_bridge, grip_boss]
    solid = textured_wood(all_mm, "d6b484", seed_shift=1)

    # Visual orientation cues: dark walnut notch ticks + brass end-band on LEFT (-x) end only!
    left_band = box(-spec["length"] / 2.0 + 7.0, 0.0, 0.0, 10.0, ty + 0.5, g.BEAM_HEIGHT_Z + 0.5)
    brass_vis = [left_band]
    for nx in spec["notches"]:
        # Contrasting inlay stripe beneath each notch on front/back faces
        brass_vis.append(box(nx, 0.0, 0.0, 2.5, ty + 0.4, g.BEAM_HEIGHT_Z - 3.0))
    vis_brass = trimesh.util.concatenate(brass_vis).apply_scale(0.001)

    return dict(
        solid=solid,
        hulls=to_metres(all_mm),
        visuals=[(vis_brass, *BRASS)],
        mass=spec["mass"],
        friction=0.35,  # holds sub-beams steadily up to 25-deg tilt stop
    )


# ---------------------------------------------------------------------------
# Lower Sub-Beams (bar_left walnut, bar_right cherry) with inverted-J hook
# ---------------------------------------------------------------------------
def build_sub_beam(name):
    spec = g.BEAMS[name]
    _, _, drop = g.SUB_ATTACH[name]
    z_top = g.BEAM_HEIGHT_Z / 2.0
    saddle_z = z_top + drop

    wood = beam_body_hulls(spec["length"], spec["notches"], spec["notch_depth"], spec["notch_half_w"])
    # Central lower grip boss (22 mm wide) for clean bimanual holding while loading ornaments
    grip_boss = box(0.0, 0.0, -g.BEAM_HEIGHT_Z / 2.0 - 7.0, 22.0, g.BEAM_THICK_Y, 14.0)
    wood_all = wood + [grip_boss]

    hook = j_hook_hulls(saddle_z=saddle_z, stem_bottom_z=z_top, hook_width_x=6.0)

    # Counter-shift the beam+boss slightly in +Y (by ~0.4-0.8 mm) so combined CoM has y = 0.0!
    wood_mesh = trimesh.util.concatenate(wood_all)
    hook_mesh = trimesh.util.concatenate(hook)
    # Approximate uniform-density volume-weighted y_cm
    v_w, v_h = wood_mesh.volume, hook_mesh.volume
    y_cm = (v_w * wood_mesh.center_mass[1] + v_h * hook_mesh.center_mass[1]) / (v_w + v_h)
    shift_y = -y_cm * (v_w + v_h) / v_w
    if abs(shift_y) < 3.0:
        wood_all = [m.copy().apply_translation((0.0, shift_y, 0.0)) for m in wood_all]

    color_hex = "5c4030" if name == "bar_left" else "9c4a32"
    seed = 2 if name == "bar_left" else 3
    solid = textured_wood(wood_all + hook, color_hex, seed_shift=seed)

    # Visual brass overlay on hook + notch index lines + left-end brass marker
    brass_parts = sheath(hook)
    brass_parts.append(box(-spec["length"] / 2.0 + 6.0, shift_y, 0.0, 8.0, g.BEAM_THICK_Y + 0.5, g.BEAM_HEIGHT_Z + 0.5))
    for nx in spec["notches"]:
        brass_parts.append(box(nx, shift_y, -1.0, 2.2, g.BEAM_THICK_Y + 0.4, g.BEAM_HEIGHT_Z - 4.0))
    vis_brass = trimesh.util.concatenate(brass_parts).apply_scale(0.001)

    return dict(
        solid=solid,
        hulls=to_metres(wood_all + hook),
        visuals=[(vis_brass, *BRASS)],
        mass=spec["mass"],
        friction=0.20,  # smooth 120-deg shallow V-notches -> dumps uncounterbalanced ornaments at >41 deg!
    )


# ---------------------------------------------------------------------------
# Five Distinct Sculptural Ornaments (mm, body centred at origin)
# ---------------------------------------------------------------------------
def _ornament_body_hulls(name, spec):
    bh, bw, bt = spec["body_h"], spec["body_w"], spec["body_t"]
    if name == "crescent_ceramic":
        # Sculptural cobalt ceramic crescent built from 5 convex wedges (C-arc facing right)
        # Shifted in X so exact geometric CoM sits at x = 0!
        hulls = []
        angles = np.linspace(-118, 118, 6)
        r_out, r_in = bh / 2.0, bh / 2.0 - 11.5
        for a0, a1 in zip(angles, angles[1:]):
            t0, t1 = np.deg2rad(a0), np.deg2rad(a1)
            prof = [
                (-r_out * np.cos(t0), r_out * np.sin(t0)),
                (-r_out * np.cos(t1), r_out * np.sin(t1)),
                (-r_in * np.cos(t1) + 4.0, r_in * np.sin(t1)),
                (-r_in * np.cos(t0) + 4.0, r_in * np.sin(t0)),
            ]
            hulls.append(prism_xz(prof, bt, cy=0.0))
        # Recenter X so CoM is directly beneath the hanger stem!
        cx = trimesh.util.concatenate(hulls).center_mass[0]
        hulls = [m.apply_translation((-cx, 0.0, 0.0)) for m in hulls]
        # Connect top of crescent cleanly to stem attachment at (0, 0, +bh/2)
        hulls.append(box(0.0, 0.0, bh / 2.0 - 3.5, 10.0, bt * 0.7, 7.0))
        return hulls, (0.14, 0.34, 0.68), 0.28, 0.05

    if name == "orb_brass":
        # Faceted brass medallion orb with subtle parallel side grip bezels (+-16.2 mm) and flat front/back faces
        a = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        r = bh / 2.0
        prof = [(float(np.clip(r * np.cos(t), -16.2, 16.2)), float(r * np.sin(t))) for t in a]
        main = prism_xz(prof, bt - 4.0, cy=0.0)
        cap = prism_xz([(0.82 * x, 0.82 * z) for x, z in prof], bt, cy=0.0)
        orb = trimesh.convex.convex_hull(np.vstack([main.vertices, cap.vertices]))
        return [orb], (0.90, 0.59, 0.28), 0.22, 0.78

    if name == "ring_slate":
        # Heavy pierced dark-slate octagonal ring (8 convex wall segments -> real hole in the middle!)
        hulls = []
        r_out, r_in = bh / 2.0, bh / 2.0 - 10.5
        a = np.linspace(0, 2 * np.pi, 9) + np.pi / 8
        for t0, t1 in zip(a, a[1:]):
            prof = [
                (r_out * np.cos(t0), r_out * np.sin(t0)),
                (r_out * np.cos(t1), r_out * np.sin(t1)),
                (r_in * np.cos(t1), r_in * np.sin(t1)),
                (r_in * np.cos(t0), r_in * np.sin(t0)),
            ]
            hulls.append(prism_xz(prof, bt, cy=0.0))
        return hulls, (0.20, 0.22, 0.25), 0.68, 0.05

    if name == "prism_ivory":
        # Crisp elongated ceramic diamond prism with flat side grip facets
        prof = [
            (0.0, bh / 2.0),
            (bw / 2.0, 2.0),
            (bw / 2.0, -4.0),
            (0.0, -bh / 2.0),
            (-bw / 2.0, -4.0),
            (-bw / 2.0, 2.0),
        ]
        return [prism_xz(prof, bt, cy=0.0)], (0.90, 0.87, 0.78), 0.38, 0.02

    if name == "drop_copper":
        # Sleek brushed copper teardrop pendant
        prof = [
            (-3.0, bh / 2.0),
            (3.0, bh / 2.0),
            (bw / 2.0, -3.0),
            (bw * 0.44, -bh * 0.34),
            (bw * 0.22, -bh / 2.0),
            (-bw * 0.22, -bh / 2.0),
            (-bw * 0.44, -bh * 0.34),
            (-bw / 2.0, -3.0),
        ]
        return [prism_xz(prof, bt, cy=0.0)], (0.82, 0.40, 0.27), 0.28, 0.72

    raise KeyError(name)


def build_ornament(name):
    spec = g.ORNAMENTS[name]
    body_hulls, color, roughness, metallic = _ornament_body_hulls(name, spec)
    saddle_z = spec["body_h"] / 2.0 + spec["stem_drop"]
    hook = j_hook_hulls(saddle_z=saddle_z, stem_bottom_z=spec["body_h"] / 2.0 - 2.0, hook_width_x=5.6)

    # Counter-shift body slightly in Y so combined CoM sits at y = 0.0 beneath the hook saddle
    bm = trimesh.util.concatenate(body_hulls)
    hm = trimesh.util.concatenate(hook)
    v_b, v_h = bm.volume, hm.volume
    y_cm = (v_b * bm.center_mass[1] + v_h * hm.center_mass[1]) / (v_b + v_h)
    shift_y = -y_cm * (v_b + v_h) / v_b
    if abs(shift_y) < 3.0:
        body_hulls = [m.copy().apply_translation((0.0, shift_y, 0.0)) for m in body_hulls]

    all_mm = body_hulls + hook
    solid = trimesh.util.concatenate(all_mm).apply_scale(0.001)
    # Render the wire hook in distinct satin brass while body carries its signature material
    vis_hook = trimesh.util.concatenate(sheath(hook)).apply_scale(0.001)
    return dict(
        solid=solid,
        hulls=to_metres(all_mm),
        color=color,
        roughness=roughness,
        metallic=metallic,
        visuals=[(vis_hook, *BRASS)],
        mass=spec["mass"],
        friction=0.22,
    )


@lru_cache(maxsize=None)
def all_parts():
    parts = {
        "stand": build_stand(),
        "bar_top": build_bar_top(),
        "bar_left": build_sub_beam("bar_left"),
        "bar_right": build_sub_beam("bar_right"),
    }
    for name in g.ORNAMENTS:
        parts[name] = build_ornament(name)
    return parts


def flat_rest_pose(name):
    """Exact resting (tilt_x_rad, z_mm) when laid back-side-down near R_x(-90 deg) so drift < 0.3 mm.

    Computes the supporting face of the piece's convex hull directly beneath its centre of mass
    in the Y-Z plane so 3-point flat rests start in exact static equilibrium with zero drop/rock.
    """
    from scipy.spatial.transform import Rotation as R

    part = all_parts()[name]
    verts = np.vstack([h.vertices for h in part["hulls"]]) * 1000.0
    # Rotate near flat: local +Y -> world -Z, local +Z -> world +Y
    r0 = R.from_euler("x", -90.0, degrees=True)
    v0 = r0.apply(verts)
    com0 = r0.apply(part["solid"].center_mass * 1000.0)
    # Project onto (y, z) plane to find the lower hull edge spanning com0[1]
    yz = v0[:, [1, 2]]
    hull2 = ConvexHull(yz)
    best_tilt = 0.0
    for a, b in hull2.simplices:
        p, q = yz[a], yz[b]
        # Outward normal points downward (nz < -0.5)
        e = q - p
        n = np.array([e[1], -e[0]])
        if np.dot(n, p - yz.mean(0)) < 0:
            n = -n
        n /= np.linalg.norm(n)
        if n[1] < -0.7:
            y_lo, y_hi = min(p[0], q[0]), max(p[0], q[0])
            if y_lo - 1e-6 <= com0[1] <= y_hi + 1e-6:
                # Angle to rotate normal n -> (0, -1) about world +X: R_x(t) * (ny, nz) = (ny*c - nz*s, ny*s + nz*c)
                # Want ny*c - nz*s = 0 -> tan(t) = ny / nz = n[0] / n[1] (with n[1] < 0 -> atan2(-n[0], -n[1]))
                best_tilt = float(np.arctan2(-n[0], -n[1]))
                break
    rot = R.from_euler("x", best_tilt) * r0
    v1 = rot.apply(verts)
    z_mm = float(-v1[:, 2].min() + 0.05)
    return rot, z_mm


def flat_rest_z(name):
    return flat_rest_pose(name)[1]
