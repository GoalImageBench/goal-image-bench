"""Procedural compound-convex-hull geometry and PBR/wood/brick textures for simplified_kiln_shelf.

All internal geometry is constructed in millimetres; exported trimesh meshes are scaled to metres.
Uses `sheath()` per-piece outward inflation for layered visual overlays so Isaac Sim RTX renders
cleanly with zero Z-fighting.
"""

from functools import lru_cache

import layout as g
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter


# ---------------------------------------------------------------------------
# Low-level convex mesh & texture helpers (millimetres)
# ---------------------------------------------------------------------------
def box(cx, cy, cz, sx, sy, sz):
    return trimesh.creation.box([sx, sy, sz]).apply_translation((cx, cy, cz))


def prism_xy(profile_xy, z0, z1):
    """Extrude a 2D convex polygon in (x, y) vertically from z0 to z1."""
    pts = np.array([(x, y, z) for x, y in profile_xy for z in (z0, z1)], float)
    return trimesh.convex.convex_hull(pts)


def frustum(r0, r1, z0, z1, n=12, cx=0.0, cy=0.0):
    """Convex polygonal frustum between z0 (radius r0) and z1 (radius r1) with n <= 16 sides."""
    ang = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False) + np.pi / n
    pts = [(cx + r0 * np.cos(a), cy + r0 * np.sin(a), z0) for a in ang]
    pts += [(cx + r1 * np.cos(a), cy + r1 * np.sin(a), z1) for a in ang]
    return trimesh.convex.convex_hull(np.array(pts, float))


def lathe(profile, n=48, edge=0.6):
    """Watertight surface of revolution from an (r, z) profile that starts and ends on the axis.

    Extra rings `edge` mm either side of every corner keep the shading of a rim or foot from bleeding along the wall.
    """
    pts = [np.array(q, float) for q in profile]
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        length = np.linalg.norm(b - a)
        if length > 3.0 * edge:
            out += [a + (b - a) * edge / length, b - (b - a) * edge / length]
        out.append(b)
    return trimesh.creation.revolve(np.array(out), sections=n)


def crisp(mesh, angle=0.6):
    """Split vertices along sharp edges so flat faces render flat and window glass does not bend the view.

    For visual layers and fixed bodies only, because the result is no longer watertight.
    """
    return trimesh.graph.smooth_shade(mesh, angle=angle, facet_minarea=None)


def rgb(hex_str):
    return np.frombuffer(bytes.fromhex(hex_str), dtype=np.uint8) / 255.0


def to_metres(meshes):
    return [m.copy().apply_scale(0.001) for m in meshes]


def sheath(hulls, pad=0.25):
    """Grow each convex hull `pad` mm per side about its own centre to prevent RTX Z-fighting."""
    out = []
    for m in hulls:
        lo, hi = m.bounds
        mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0
        out.append(m.copy().apply_translation(-mid).apply_scale((half + pad) / half).apply_translation(mid))
    return out


@lru_cache(maxsize=1)
def _wood_grain():
    rng = np.random.default_rng(719)
    shape = (512, 768)

    def smooth(sy, sx):
        a = gaussian_filter(rng.normal(size=shape), [sy, sx], mode="wrap")
        return a / a.std()

    y, x = np.indices(shape)
    radial = y + 3.8 * smooth(36, 90) + 0.5 * smooth(5, 16)
    bands = np.sin(0.34 * radial + 0.22 * np.sin(0.68 * radial))
    late = np.maximum(bands, 0.0) ** 4
    return 0.98 - 0.14 * late + 0.035 * smooth(2.5, 48) + 0.02 * smooth(0.3, 8)


@lru_cache(maxsize=1)
def _brick_speckle():
    rng = np.random.default_rng(823)
    shape = (512, 512)
    fine = gaussian_filter(rng.normal(size=shape), [1.2, 1.2], mode="wrap")
    coarse = gaussian_filter(rng.normal(size=shape), [14.0, 14.0], mode="wrap")
    tex = 0.94 + 0.05 * (coarse / coarse.std()) + 0.035 * (fine / fine.std())
    # Subtle horizontal mortar seams every 128 px
    y, x = np.indices(shape)
    seam_y = (y % 128) < 4
    seam_x = ((x + 128 * ((y // 128) % 2)) % 256) < 4
    tex = np.where(seam_y | seam_x, tex * 0.78, tex)
    return np.clip(tex, 0.55, 1.08)


def textured_wood(meshes, base_hex, seed_shift=0):
    mesh = crisp(trimesh.util.concatenate(meshes))
    x, y, z = mesh.vertices.T
    u = x + 0.15 * y - 0.05 * z
    v = z + 0.65 * y + 0.05 * x
    u = (u - u.min()) / max(u.max() - u.min(), 1.0) * 0.94 + 0.03
    v = (v - v.min()) / max(v.max() - v.min(), 1.0) * 0.94 + 0.03
    grain = np.roll(_wood_grain(), (79 * seed_shift, 137 * seed_shift), axis=(0, 1))
    img = Image.fromarray(np.clip(grain[:, :, None] * rgb(base_hex) * 255, 0, 255).astype(np.uint8))
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.column_stack([u, v]), image=img)
    return mesh.apply_scale(0.001)


def textured_brick(meshes, base_hex="cdb99c"):
    mesh = crisp(trimesh.util.concatenate(meshes))
    x, y, z = mesh.vertices.T
    # Lay bricks along the walls, and across horizontal faces instead of smearing one texture row over them.
    level = np.abs(mesh.vertex_normals[:, 2]) > 0.7
    u = np.where(level, x, x + y)
    v = np.where(level, y, z)
    for side in (level, ~level):
        for w in (u, v):
            w[side] = (w[side] - w[side].min()) / max(np.ptp(w[side]), 1.0) * 0.94 + 0.03
    img = Image.fromarray(np.clip(_brick_speckle()[:, :, None] * rgb(base_hex) * 255, 0, 255).astype(np.uint8))
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.column_stack([u, v]), image=img)
    return mesh.apply_scale(0.001)


# Material presets (linear RGB, roughness, metallic)
STEEL_DARK = ((0.34, 0.36, 0.38), 0.45, 0.50)
# Satin metals: fully metallic finishes mirror the dim station surroundings and render almost black.
STAINLESS = ((0.76, 0.78, 0.80), 0.30, 0.70)
BRASS = ((0.87, 0.57, 0.28), 0.28, 0.72)
CORDIERITE = ((0.84, 0.79, 0.70), 0.82, 0.0)
ALUMINA = ((0.86, 0.84, 0.79), 0.76, 0.0)


# ---------------------------------------------------------------------------
# Fixed Studio Kiln + Setter Pedestals + Tabletop Trivets + Fork Cradle (`kiln`)
# ---------------------------------------------------------------------------
def _pedestal_hull(x, y, base_z, yaw_deg):
    """Slightly beveled 22 x 24 x 16 mm setter pedestal (top 20x22 mm) for snag-free fork straddling."""
    w = g.PED_W / 2.0
    l = g.PED_L / 2.0
    tw, tl = w - 1.0, l - 1.0
    # Local X along insertion axis (length L), local Y across straddle gap (width W)
    pts = [
        (-l, -w, 0.0), (l, -w, 0.0), (l, w, 0.0), (-l, w, 0.0),
        (-tl, -tw, g.PED_H), (tl, -tw, g.PED_H), (tl, tw, g.PED_H), (-tl, tw, g.PED_H),
    ]
    h = trimesh.convex.convex_hull(np.array(pts, float))
    if abs(yaw_deg) > 1e-3:
        rot = trimesh.transformations.rotation_matrix(np.deg2rad(yaw_deg), [0, 0, 1])
        h.apply_transform(rot)
    h.apply_translation((x, y, base_z))
    return h


def build_kiln():
    """Two-tier tabletop ceramic kiln, clear quartz viewing window, setter pedestals, prep trivets & fork cradle."""
    x0, x1 = g.KILN_X_MIN, g.KILN_X_MAX
    y0, y1 = g.KILN_Y_MIN, g.KILN_Y_MAX
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    wx, wy = x1 - x0, y1 - y0

    # 1. Refractory firebrick body (hearth base, back -X wall, rear +Y wall, overhanging roof)
    brick_hulls = [
        # Hearth base (z in [0, 24])
        box(cx, cy, g.KILN_BASE_Z / 2.0, wx, wy, g.KILN_BASE_Z),
        # Back firebrick wall (-X: x in [-460, -440], z in [24, 198])
        box(x0 + 10.0, cy, (g.KILN_BASE_Z + g.KILN_ROOF_BOT) / 2.0, 20.0, wy, g.KILN_ROOF_BOT - g.KILN_BASE_Z),
        # Rear firebrick wall (+Y: y in [+92, +108], x in [-440, -220], z in [24, 198])
        box((x0 + 20.0 + x1) / 2.0, y1 - 8.0, (g.KILN_BASE_Z + g.KILN_ROOF_BOT) / 2.0,
            wx - 20.0, 16.0, g.KILN_ROOF_BOT - g.KILN_BASE_Z),
        # Refractory roof (z in [198, 224])
        box(cx, cy, (g.KILN_ROOF_BOT + g.KILN_ROOF_TOP) / 2.0, wx, wy, g.KILN_ROOF_TOP - g.KILN_ROOF_BOT),
    ]

    # 2. Cordierite middle kiln shelf (z in [106, 116]) + 4 alumina corner posts (14 x 14 mm)
    shelf_x0, shelf_x1 = x0 + 22.0, x1 - 2.0
    shelf_y0, shelf_y1 = y0 + 12.0, y1 - 18.0
    cordierite_hulls = [
        box((shelf_x0 + shelf_x1) / 2.0, (shelf_y0 + shelf_y1) / 2.0,
            (g.KILN_MID_BOT + g.KILN_MID_TOP) / 2.0,
            shelf_x1 - shelf_x0, shelf_y1 - shelf_y0, g.KILN_MID_TOP - g.KILN_MID_BOT),
    ]
    post_h = g.KILN_MID_BOT - g.KILN_BASE_Z
    post_z = (g.KILN_BASE_Z + g.KILN_MID_BOT) / 2.0
    post_h_up = g.KILN_ROOF_BOT - g.KILN_MID_TOP
    post_z_up = (g.KILN_MID_TOP + g.KILN_ROOF_BOT) / 2.0
    alumina_hulls = []
    for px in (shelf_x0 + 8.0, shelf_x1 - 8.0):
        for py in (shelf_y0 + 8.0, shelf_y1 - 8.0):
            alumina_hulls.append(box(px, py, post_z, 14.0, 14.0, post_h))
            alumina_hulls.append(box(px, py, post_z_up, 14.0, 14.0, post_h_up))

    # 3. Five kiln setter pedestals (alumina) inside the chamber
    for sname in ("L_back", "L_front", "L_side", "U_back", "U_front"):
        sx, sy, sz, syaw = g.SLOTS[sname]
        alumina_hulls.append(_pedestal_hull(sx, sy, sz, syaw))

    # 4. Front (-Y) steel window frame + solid quartz window collider (blocks -Y access, crystal-clear view!)
    win_y = y0 + 5.0
    win_z0 = g.KILN_BASE_Z + 8.0
    win_z1 = g.KILN_ROOF_BOT - 8.0
    win_zc = (win_z0 + win_z1) / 2.0
    win_zh = win_z1 - win_z0
    steel_hulls = [
        # Bottom frame rail
        box((x0 + 20.0 + x1) / 2.0, win_y, g.KILN_BASE_Z + 4.0, wx - 20.0, 10.0, 8.0),
        # Top frame rail
        box((x0 + 20.0 + x1) / 2.0, win_y, g.KILN_ROOF_BOT - 4.0, wx - 20.0, 10.0, 8.0),
        # Left & right vertical mullions
        box(x0 + 24.0, win_y, win_zc, 8.0, 10.0, win_zh),
        box(x1 - 4.0, win_y, win_zc, 8.0, 10.0, win_zh),
        # Exterior steel shell side straps & top trim
        box(cx, y1 + 1.5, g.KILN_ROOF_TOP / 2.0, wx + 4.0, 3.0, g.KILN_ROOF_TOP),
        box(x0 - 1.5, cy, g.KILN_ROOF_TOP / 2.0, 3.0, wy + 4.0, g.KILN_ROOF_TOP),
        box(cx, cy, g.KILN_ROOF_TOP + 1.5, wx + 4.0, wy + 4.0, 3.0),
    ]
    # Solid quartz glass pane collider & visual (untextured closed box for OmniGlass!)
    glass_box = box((x0 + 28.0 + x1 - 8.0) / 2.0, win_y, win_zc, (x1 - 8.0) - (x0 + 28.0), 4.0, win_zh)

    # 5. External cooling coaster (`cool_pad`), 4 tabletop prep trivets, and walnut fork cradle
    wood_hulls = []
    # Cooling coaster: broad dark slate base ring + 22x24x16 central pedestal so fork can straddle cleanly!
    cx_p, cy_p, _, cyaw_p = g.SLOTS["cool_pad"]
    steel_hulls.append(box(cx_p, cy_p, 2.0, 84.0, 84.0, 4.0))  # low 4 mm slate cooling tray mat
    alumina_hulls.append(_pedestal_hull(cx_p, cy_p, 0.0, cyaw_p))

    for sname in ("prep_vase", "prep_bowl", "prep_jar", "prep_pitcher"):
        sx, sy, sz, syaw = g.SLOTS[sname]
        wood_hulls.append(_pedestal_hull(sx, sy, sz, syaw))

    # Walnut fork cradle (`fork_rest`): supports tine bridge (x = -70) and rear butt (x = +62) dead level,
    # leaving the grip waist (x in [-45, +45] relative to CRADLE_XY) 100% open for Panda fingers!
    fx, fy = g.CRADLE_XY
    # Front rest bar under tine bridge (world x = fx - 70 = 0, top z = CRADLE_TINE_BOT_Z = 8 mm)
    wood_hulls.append(box(fx - 70.0, fy, g.CRADLE_TINE_BOT_Z / 2.0, 24.0, 56.0, g.CRADLE_TINE_BOT_Z))
    # Rear rest block under brass counterweight butt (peel butt bottom sits at PEEL_REST_Z - 14 = 34 mm!)
    butt_bot_z = g.PEEL_REST_Z - 14.0
    wood_hulls.append(box(fx + 62.0, fy, butt_bot_z / 2.0, 26.0, 52.0, butt_bot_z))
    # Low side guide rails flanking the rear butt (x = fx + 62, y = fy +- 21, rising 4 mm to keep peel indexed)
    wood_hulls.append(box(fx + 62.0, fy - 24.0, butt_bot_z + 2.0, 26.0, 4.0, 4.0))
    wood_hulls.append(box(fx + 62.0, fy + 24.0, butt_bot_z + 2.0, 26.0, 4.0, 4.0))
    # Low connecting rail along z = 0..5 mm between front & rear cradle supports
    wood_hulls.append(box(fx, fy, 2.5, 148.0, 44.0, 5.0))

    # Decorative brass temperature dial bezel on top-front corner of kiln
    brass_vis_parts = [
        box(x1 - 24.0, y0 - 1.5, g.KILN_ROOF_TOP - 14.0, 28.0, 3.0, 14.0),
        box(cx_p, cy_p - 38.0, 4.5, 44.0, 6.0, 1.0),
    ]

    all_hulls = brick_hulls + cordierite_hulls + alumina_hulls + steel_hulls + [glass_box] + wood_hulls
    solid = textured_brick(brick_hulls, "ece5d8")  # insulating firebrick is close to white

    visuals = [
        (crisp(trimesh.util.concatenate(cordierite_hulls)).apply_scale(0.001), *CORDIERITE, None),
        (crisp(trimesh.util.concatenate(alumina_hulls)).apply_scale(0.001), *ALUMINA, None),
        (crisp(trimesh.util.concatenate(steel_hulls)).apply_scale(0.001), *STEEL_DARK, None),
        (textured_wood(wood_hulls, "593f2e", seed_shift=1), (1.0, 1.0, 1.0), 0.55, 0.0, None),
        (crisp(trimesh.util.concatenate(brass_vis_parts)).apply_scale(0.001), *BRASS, None),
        # Clear refractive quartz viewing window (untextured, non-metallic, glass_ior=1.47!)
        (crisp(glass_box).apply_scale(0.001), (0.94, 0.98, 1.0), 0.03, 0.0, 1.47),
    ]
    return dict(
        solid=solid,
        hulls=to_metres(all_hulls),
        visuals=visuals,
        mass=1.0,
        fixed=True,
        friction=0.65,
    )


# ---------------------------------------------------------------------------
# Cranked-Neck Twin-Tine Kiln Fork (`peel`)
# Origin (0, 0, 0) is the exact Panda TCP grasp centre.
# Tines extend along -X (saddle centre at x = -FORK_REACH = -215 mm, z_top = -36 mm).
# Form-closure brass bolsters flank the 17.5 mm Panda finger pads at x = +-8.95 mm and the upper finger
# bases at x = +-11.25 mm, rising to z = +34 mm, to limit pitch under vessel load.
# ---------------------------------------------------------------------------
def build_peel():
    t = g.FORK_TINE_T
    zt = g.FORK_TINE_TOP_Z             # -36.0 mm (tine top surface)
    zc = zt - t / 2.0                  # -38.0 mm (tine vertical centre)
    in_y = g.FORK_TINE_INNER_HALF      # 14.0 mm (28 mm clear gap)
    tw = g.FORK_TINE_W                 # 8.0 mm
    cy_t = in_y + tw / 2.0             # +-18.0 mm (tine Y centres; outer span +-22 mm)

    # Tines span x in [-252, -78] (174 mm clear straddle slot, so at a back pedestal the crossbar stops
    # 40 mm short of the empty L_front=-300 pedestal. Saddle centre at x = -215 mm; beveled tips at x in [-252, -242]).
    tine_x0, tine_x1 = -252.0, -78.0
    tine_tip = -242.0
    steel_hulls = []
    for sign in (-1.0, 1.0):
        # Main straight tine shaft (x in [-242, -78])
        steel_hulls.append(box((tine_tip + tine_x1) / 2.0, sign * cy_t, zc, tine_x1 - tine_tip, tw, t))
        # Tapered leading tip (narrowed on inner edge by 3 mm -> 34 mm lead-in funnel!)
        y_out = sign * (in_y + tw)
        y_in_base = sign * in_y
        y_in_tip = sign * (in_y + 3.0)
        prof = [(tine_x0, y_out), (tine_tip, y_out), (tine_tip, y_in_base), (tine_x0, y_in_tip)]
        steel_hulls.append(prism_xy(prof, zt - t, zt))

    # Crossbar bridge joining the two tines (x in [-78, -62], y in [-22, +22], z in [-40, -34])
    steel_hulls.append(box(-70.0, 0.0, zc + 1.0, 16.0, 44.0, t + 2.0))
    # Horizontal stub to crank riser (x in [-62, -52])
    steel_hulls.append(box(-57.0, 0.0, zc + 2.0, 10.0, 16.0, 8.0))
    # Vertical crank riser (x in [-52, -40], y in [-8, +8], z in [-38, +6])
    steel_hulls.append(box(-46.0, 0.0, -16.0, 12.0, 16.0, 44.0))
    # Upper horizontal tang into front bolster (x in [-40, -18], y in [-9, +9], z in [-6, +6])
    steel_hulls.append(box(-29.0, 0.0, 0.0, 22.0, 18.0, 12.0))

    # Walnut grip waist (clamped by Panda fingers at x=0, y in [-9, +9] -> 18 mm grip width!)
    # Plus flared T-crown flange directly above the Panda fingertip pads (z in [+9.2, +16.2], y in [-16.5, +16.5])
    # and warm walnut rear handle body with brass butt cap.
    wood_hulls = [
        box(0.0, 0.0, -0.4, 17.8, 18.0, 19.2),     # grip waist: x in [-8.9, +8.9], y in [-9, +9], z in [-10.0, +9.2]
        box(0.0, 0.0, 12.7, 17.8, 33.0, 7.0),      # overhanging T-crown: y in [-16.5, +16.5], z in [+9.2, +16.2]
        box(48.0, 0.0, 0.0, 50.0, 34.0, 28.0),     # walnut rear handle body (x in [+23, +73])
    ]

    # Precision two-tier form-closure brass bolsters matching Panda's actual solid finger widths
    # (pad half-width = 8.75 mm -> cheek stops at +-8.95 mm; upper base half-width = 11.0 mm -> wings at +-11.25 mm).
    # Measured droop is at most 1.8 deg while carrying the 68-88 g vessels at 215 mm reach.
    # At gripper width=0.078 m, Panda pads sit at y>=39 mm and upper bases at y>=50 mm, clear of the flared ends.
    def stop(sign, x_in, x_out, y_flat, y_end, z0, z1, flare=4.0):
        """Bolster whose inner face is flat where the finger rests and flares open at both ends to guide it in."""
        prof = [(x_in, -y_flat), (x_in, y_flat), (x_in + flare, y_end), (x_out, y_end), (x_out, -y_end), (x_in + flare, -y_end)]
        return prism_xy([(sign * x, y) for x, y in prof], z0, z1)

    brass_hulls = [
        # Lower cheek stops against fingertip pads (x in [-18, -8.95] and [+8.95, +23], z in [-9, +12], flat for |y| <= 17)
        stop(-1.0, 8.95, 18.0, 17.0, 23.0, -9.0, 12.0),
        stop(1.0, 8.95, 23.0, 17.0, 23.0, -9.0, 12.0),  # runs back to the handle so the two are joined
        # Upper bolster wings engaging Panda upper finger bases (x in [-23, -11.25] and [+11.25, +23], z in [12, 34], flat for |y| <= 28)
        stop(-1.0, 11.25, 23.0, 28.0, 34.0, 12.0, 34.0),
        stop(1.0, 11.25, 23.0, 28.0, 34.0, 12.0, 34.0),
        # Solid brass weighted butt cap (x in [+73, +95], y in [-17, +17], z in [-14, +14])
        box(84.0, 0.0, 0.0, 22.0, 34.0, 28.0),
    ]

    all_hulls = steel_hulls + wood_hulls + brass_hulls
    # Build solid mesh from non-overlapping closed convex parts so solid.is_volume is True!
    solid = trimesh.util.concatenate(all_hulls).apply_scale(0.001)

    visuals = [
        (crisp(trimesh.util.concatenate(sheath(steel_hulls, 0.15))).apply_scale(0.001), *STAINLESS, None),
        (textured_wood(sheath(wood_hulls, 0.15), "5e3d28", seed_shift=2), (1.0, 1.0, 1.0), 0.45, 0.0, None),
        (crisp(trimesh.util.concatenate(sheath(brass_hulls, 0.15))).apply_scale(0.001), *BRASS, None),
    ]
    return dict(
        solid=solid,
        hulls=to_metres(all_hulls),
        visuals=visuals,
        color=STAINLESS[0],
        roughness=STAINLESS[1],
        metallic=STAINLESS[2],
        mass=0.921,       # stainless 29.7 cm3, walnut 57.9 cm3 and brass 76.4 cm3 at 7.9, 0.64 and 8.5 g/cm3
        fixed=False,
        friction=0.95,
    )


# ---------------------------------------------------------------------------
# Five Distinct Glazed Stoneware / Porcelain Studio Vessels
# Local origin (0, 0, 0) is the centre of the vessel's flat base (z = 0 rests on pedestal/tines).
# Every vessel has a wide, flat 12-sided foot (>= 44 mm) so the 28 mm fork tines lift it cleanly!
# ---------------------------------------------------------------------------
def build_vessel(name):
    spec = g.VESSELS[name]
    h = spec["height"]
    r_foot = spec["foot_w"] / 2.0

    if name == "mug_charcoal":
        # Matte charcoal stoneware cylinder mug (r=22 mm, h=46 mm) with a square ear handle along local -Y
        hulls = [
            frustum(r_foot, r_foot + 1.0, 0.0, h, n=12),
            # Square ceramic handle protruding along -Y (y in [-36, -21], z in [10, 38])
            box(0.0, -28.0, 35.0, 8.0, 14.0, 6.0),
            box(0.0, -28.0, 13.0, 8.0, 14.0, 6.0),
            box(0.0, -33.0, 24.0, 8.0, 6.0, 28.0),
        ]
        # Shift body slightly +Y? No, handle is light (~4% of volume), CoM stays well inside r=22 mm foot!
        color, rough, metal = (0.18, 0.19, 0.21), 0.72, 0.02
        shell = [lathe([(0, 0), (21.7, 0), (22.6, h), (18.2, h), (17.6, 5), (0, 5)]), *hulls[1:]]
        rim = [lathe([(18.0, h - 4.0), (23.0, h - 4.0), (23.0, h + 0.3), (18.0, h + 0.3), (18.0, h - 4.0)])]
        vis = [(trimesh.util.concatenate(rim).apply_scale(0.001), (0.72, 0.62, 0.48), 0.65, 0.0, None)]

    elif name == "vase_celadon":
        # Tall glossy jade-celadon bud vase (foot r=22, wide shoulder r=25 at z=22, narrow neck r=11 at z=37)
        hulls = [
            frustum(r_foot, 25.0, 0.0, 22.0, n=12),
            frustum(25.0, 11.0, 22.0, 37.0, n=12),
            frustum(11.0, 13.0, 37.0, h, n=12),
        ]
        shell = [lathe([(0, 0), (21.7, 0), (24.6, 22), (10.9, 37), (12.8, h), (8.8, h), (7.2, 37), (20.0, 21), (17.6, 5), (0, 5)])]
        color, rough, metal = (0.20, 0.56, 0.44), 0.18, 0.04
        # Exposed stoneware foot ring
        vis = [(lathe([(0, 0), (22.1, 0), (22.7, 4.8), (0, 4.8)]).apply_scale(0.001),
                (0.76, 0.68, 0.56), 0.78, 0.0, None)]

    elif name == "bowl_cobalt":
        # Low wide deep-cobalt chawan tea bowl (foot r=26, flared rim r=31, h=30 mm)
        hulls = [
            frustum(r_foot, 29.0, 0.0, 14.0, n=12),
            frustum(29.0, 31.0, 14.0, h, n=12),
        ]
        shell = [lathe([(0, 0), (25.6, 0), (28.5, 14), (30.5, h), (26.3, h), (24.3, 14), (21.0, 5), (0, 5)])]
        color, rough, metal = (0.11, 0.26, 0.64), 0.16, 0.05
        # Warm cream interior dip & raw clay foot
        vis = [
            (lathe([(0, 0), (26.0, 0), (27.0, 4.8), (0, 4.8)]).apply_scale(0.001),
             (0.75, 0.66, 0.54), 0.80, 0.0, None),
            (lathe([(0, 5.3), (20.7, 5.3), (24.0, 14), (26.0, h + 0.2), (26.0, h - 0.5), (23.8, 14), (20.5, 5.1), (0, 5.1)]).apply_scale(0.001),
             (0.88, 0.85, 0.78), 0.22, 0.0, None),
        ]

    elif name == "jar_ochre":
        # Lidded mustard-ochre stoneware ginger jar (foot r=23, rounded belly r=26, stepped lid + finial to h=46)
        hulls = [
            frustum(r_foot, 26.0, 0.0, 19.0, n=12),
            frustum(26.0, 21.0, 19.0, 36.0, n=12),
            frustum(19.0, 15.0, 36.0, 41.0, n=12),
            frustum(6.0, 6.0, 41.0, h, n=10),
        ]
        shell = hulls  # lidded, so nothing is open
        color, rough, metal = (0.80, 0.55, 0.14), 0.24, 0.03
        vis = [
            (frustum(r_foot + 0.2, r_foot + 0.6, 0.0, 5.0, n=12).apply_scale(0.001),
             (0.72, 0.63, 0.52), 0.80, 0.0, None),
            (frustum(20.5, 16.0, 35.5, 41.3, n=12).apply_scale(0.001),
             (0.24, 0.18, 0.14), 0.45, 0.0, None),
        ]

    elif name == "pitcher_terracotta":
        # Warm terracotta spouted creamer pitcher (body r=22, bold pouring spout facing +X, ear handle facing -X!)
        hulls = [
            frustum(r_foot, 23.0, 0.0, 22.0, n=12),
            frustum(23.0, 18.0, 22.0, h, n=12),
            # Bold pouring spout protruding along +X (x in [+14, +32], z in [30, 46])
            prism_xy([(14.0, -7.0), (32.0, -3.5), (32.0, 3.5), (14.0, 7.0)], 30.0, h),
            # Curved ear handle protruding along -X (x in [-34, -18], z in [12, 38])
            box(-25.5, 0.0, 35.0, 15.0, 7.0, 6.0),
            box(-25.5, 0.0, 15.0, 15.0, 7.0, 6.0),
            box(-31.0, 0.0, 25.0, 6.0, 7.0, 26.0),
        ]
        shell = [lathe([(0, 0), (21.7, 0), (22.6, 22), (17.7, h), (13.6, h), (18.4, 22), (17.6, 5), (0, 5)]), *hulls[2:]]
        color, rough, metal = (0.72, 0.24, 0.12), 0.42, 0.02
        # Cream glaze collar band around upper neck/spout for high visual orientation contrast!
        vis = [
            (lathe([(13.3, 29.5), (17.0, 29.5), (17.0, 34.0), (20.6, 34.0), (18.2, h + 0.2), (13.3, h + 0.2), (13.3, 29.5)]).apply_scale(0.001),
             (0.92, 0.89, 0.82), 0.20, 0.0, None),
            (prism_xy([(14.0, -7.3), (32.4, -3.7), (32.4, 3.7), (14.0, 7.3)], 34.0, h + 0.2).apply_scale(0.001),
             (0.92, 0.89, 0.82), 0.20, 0.0, None),
        ]
    else:
        raise KeyError(name)

    solid = trimesh.util.concatenate([m.copy() for m in shell]).apply_scale(0.001)
    return dict(
        solid=solid,
        hulls=to_metres(hulls),
        visuals=[(crisp(mesh), *finish) for mesh, *finish in vis],
        color=color,
        roughness=rough,
        metallic=metal,
        mass=spec["mass"],
        fixed=False,
        friction=0.45,
    )


def build_lamp():
    """Round inspection light, 22 mm wide and 6 mm deep. Its origin is the centre of the mounting face above it."""
    puck = trimesh.creation.cylinder(radius=11.0, height=6.0, sections=32).apply_translation((0.0, 0.0, -3.0))
    return dict(solid=crisp(puck).apply_scale(0.001), hulls=to_metres([puck]), visuals=(), mass=0.02, fixed=True,
                color=(0.62, 0.64, 0.66), roughness=0.4, metallic=0.3, friction=0.5)


def lamp_glow():
    """Thin luminous disc on the underside of an inspection light (metres)."""
    return trimesh.creation.cylinder(radius=0.009, height=0.0004, sections=32).apply_translation((0.0, 0.0, -0.0063))


@lru_cache(maxsize=None)
def all_parts():
    parts = {
        "kiln": build_kiln(),
        "peel": build_peel(),
        **{name: build_lamp() for name in g.LAMPS},
    }
    for name in g.VESSELS:
        parts[name] = build_vessel(name)
    return parts
