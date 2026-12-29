"""Closed books. Local +X faces the reader, -Y is the spine, +Z the head."""

from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image
from scipy.spatial import ConvexHull

# Thickness, width, height (mm), mass (kg), sliding friction.
SIZE = {
    "compilers": (44, 165, 242),
    "mockingjay": (28, 140, 198),
    "three_body": (20, 147, 208),
    "workbook": (1.6, 176, 250),
    "journal": (35, 150, 210),
    "algorithms": (44, 203, 229),
}
MASS = {
    "compilers": 1.490,
    "mockingjay": 0.312,
    "three_body": 0.318,
    "workbook": 0.060,
    "journal": 0.562,
    "algorithms": 1.996,
}
FRICTION = {
    "compilers": 0.74,
    "mockingjay": 0.72,
    "three_body": 0.72,
    "workbook": 0.70,
    "journal": 0.80,
    "algorithms": 0.74,
}


def rounded(size, center, radius):
    """Flat faces joined by cylindrical edges and spherical corners."""
    n = np.stack(np.meshgrid(*([np.arange(-3, 4)] * 3)), axis=-1).reshape(-1, 3)
    n = n[abs(n).max(axis=1) == 3]
    n = n / np.linalg.norm(n, axis=1, keepdims=True)
    # A zero in a normal admits a corner on either side of the flat.
    signs = np.array(list(np.ndindex(2, 2, 2))) * 2 - 1
    corners = np.where(n == 0, signs[:, None, :], np.sign(n))
    v = n * radius + corners * (np.array(size) / 2 - radius)
    v, idx = np.unique(v.reshape(-1, 3), axis=0, return_index=True)
    hull = ConvexHull(v)
    f = hull.simplices.copy()
    a, b, c = v[f].transpose(1, 0, 2)
    flip = (np.cross(b - a, c - a) * hull.equations[:, :3]).sum(1) < 0
    f[flip] = f[flip, ::-1]
    return tr.Trimesh((v + center) * 0.001, f, vertex_normals=n[idx % len(n)], process=False)


def binding(name):
    w, d, h = SIZE[name]
    # Cover stock, spine strip, board overhang and edge radius, all in mm.
    stock, depth, lip, radius = {
        "compilers": (2.1, 4.0, 1.6, 0.7),
        "journal": (2.6, 5.0, 1.9, 1.0),
        "workbook": (0.152, 0.85, 0.0, 0.06),
    }.get(name, (0.38, 2.1, 0.25, 0.17))
    parts, uv = [], []

    def panel(size, center, r, u, start, width, sign=1):
        mesh = rounded(size, center, r)
        coords = (1000 * mesh.vertices - center) / size
        # Four printed panels with eight texels of bleed around each.
        x = start + 8 + (width - 16) * (0.5 + sign * coords[:, u])
        y = 8 + 1520 * (0.5 - coords[:, 2])
        uv.append(np.c_[x / 2560, y / 1536])
        parts.append(mesh)

    outer = w - 0.4 if name == "journal" else w
    fold = 0.18 if name == "workbook" else 0.0
    pages = (outer - 2 * stock, d - depth - lip, h - 2 * lip)
    panel(pages, (0, (depth - lip) / 2, 0), min(radius, 0.35), 0, 2304, 256)
    panel((w, depth - fold, h), (0, (depth + fold - d) / 2, 0), depth * 0.36, 0, 1024, 256)
    for sign, start in ((1, 0), (-1, 1280)):
        pos = (sign * (outer - stock) / 2, depth / 2, 0)
        panel((stock, d - depth, h), pos, radius, 1, start, 1024, sign)
    mesh = tr.util.concatenate(parts)
    path = Path(__file__).with_name("assets") / f"binding_{name}.jpg"
    with Image.open(path) as im:
        mesh.visual = tr.visual.TextureVisuals(uv=np.vstack(uv), image=im.convert("RGB"))
    return mesh


def clasp():
    """Recessed brass hardware, entirely inside the 35 mm book thickness."""
    pieces = []

    def pin(side, y, z, r):
        m = tr.creation.cylinder(radius=r * 0.001, height=0.00028, sections=24)
        m.apply_transform(tr.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))
        pieces.append(m.apply_translation((side * 0.01736, y * 0.001, z * 0.001)))

    # Backplate, hinge leaves and rivets.
    pieces.append(rounded((0.17, 29, 16), (-17.34, 60, 0), 0.07))
    pieces.append(rounded((0.17, 12, 16), (17.34, 68.5, 0), 0.07))
    for side, y in ((-1, 49), (1, 65)):
        for z in (-4.8, 4.8):
            pin(side, y, z, 1.5)
    pieces.append(rounded((34.7, 1.0, 10), (0, 74.2, 0), 0.43))
    pieces.append(rounded((17, 1.6, 12), (1.3, 74.2, 0), 0.64))
    pin(1, 49, 0, 2.85)
    # The front tongue curls around the catch; a gap keeps its tip distinct.
    angle = np.linspace(0, 1.48 * np.pi, 34)
    section = np.array([(17.31, 3.8), (17.31, 6.6), (17.47, 6.6), (17.47, 3.8)])
    v = [(x, 49 + r * np.sin(a), -r * np.cos(a)) for a in angle for x, r in section]
    grid = np.arange(len(v)).reshape(-1, 4)
    i = grid[:-1].ravel()
    j = np.roll(grid[:-1], -1, axis=1).ravel()
    f = np.vstack((np.c_[i, j, j + 4], np.c_[i, j + 4, i + 4], [[0, 2, 1], [0, 3, 2]]))
    f = np.vstack((f, grid[-1][[[0, 1, 2], [0, 2, 3]]]))
    hook = tr.Trimesh(np.array(v) * 0.001, f, process=False)
    if hook.volume < 0:
        hook.invert()
    pieces.append(hook)
    pieces.append(rounded((0.17, 19, 3.2), (17.39, 58.5, -5.14), 0.07))
    return tr.util.concatenate(pieces)


def add(scene, name, xyz, rotation):
    """One rigid body per closed volume, with its measured outer envelope."""
    scene.mesh(
        name,
        binding(name),
        xyz=np.array(xyz) * 0.001,
        xyzw=rotation.as_quat(),
        mass=MASS[name],
        friction=FRICTION[name],
        hulls=[tr.creation.box(extents=np.array(SIZE[name]) * 0.001)],
        color=(1, 1, 1),
        roughness=0.49 if name in ("journal", "compilers") else 0.67,
    )
    if name == "workbook":
        staples = [rounded((0.45, 0.38, 11.5), (0, -87.81, z), 0.16) for z in (-62, 62)]
        scene.visual(name, tr.util.concatenate(staples), color=(0.62, 0.65, 0.66), metallic=0.85)
    elif name == "journal":
        scene.visual(name, clasp(), color=(0.66, 0.37, 0.105), roughness=0.34, metallic=0.78)
