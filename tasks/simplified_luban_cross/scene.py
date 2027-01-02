"""Six independent wooden blanks with milled reliefs, all on the stock Dual YAM table."""

import numpy as np
import trimesh
from PIL import Image
from timbers import GOAL, START, WOOD, cuts

from gib.sdk import Camera, Scene


def timber(name):
    axis, tint = WOOD[name]
    solids = []
    for cut in cuts(name):
        bounds = np.array(cut) * 0.001
        solid = trimesh.creation.box(extents=bounds[:, 1] - bounds[:, 0])
        solids.append(solid.apply_translation(bounds.mean(axis=1)))
    # Keep the mesh watertight for the inertia calculation.
    mesh = trimesh.util.concatenate(solids)
    mass = mesh.volume * 540
    assert mesh.is_volume
    # Deterministic stained wood. End grain uses the cross section.
    p = mesh.vertices * 1000
    s, a, b = p[:, [axis, (axis + 1) % 3, (axis + 2) % 3]].T
    n = np.abs(mesh.vertex_normals)
    u = np.where(n[:, axis] > 0.5, a, s)
    v = np.where(n[:, (axis + 1) % 3] > 0.5, b, np.where(n[:, axis] > 0.5, b, a))
    uv = np.column_stack((u / 166 + 0.5, v / 44 + 0.5))
    y, x = np.mgrid[0:160, 0:512]
    rng = np.random.default_rng(10 + list(WOOD).index(name))
    band = y + 3 * np.sin(x / 117 + y / 24) + 1.2 * np.sin(x / 47 + y / 17)
    tone = 1 + 0.055 * np.sin(band * 0.76) + 0.045 * np.sin(band * 2.03) + rng.normal(0, 0.028, x.shape)
    rgb = np.clip(tone[:, :, None] * tint, 0, 255).astype("uint8")
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, image=Image.fromarray(rgb))
    return mesh, solids, mass


def setup(label):
    camera = (
        Camera(eye=(0.228, 0.265, 0.29), target=(0, -0.055, 0.082), fx=1150, fy=1150)
        if label == "joint"
        else None
    )
    scene = Scene(camera=camera)
    for name, xyz in (START if label == "initial" else GOAL).items():
        mesh, hulls, mass = timber(name)
        scene.mesh(
            name,
            mesh,
            xyz=np.array(xyz) * 0.001,
            mass=mass,
            hulls=hulls,
            color=(1, 1, 1),
            friction=0.62,
            roughness=0.54,
        )
    return scene
