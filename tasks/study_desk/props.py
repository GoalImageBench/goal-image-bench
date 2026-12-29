"""Objects with a base-centred frame. All measurements are in millimetres."""

from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image
from scipy.spatial.transform import Rotation as R

# x, y, z and heading in degrees
PLACEMENT = {
    "mouse": ((-122, -274, 0, 73), (273, -145, 0, 0)),
    "coaster": ((-265, -138, 0, 0), (-265, -35, 0, 0)),
    "mug": ((-218, 76, 0, -148), (-265, -35, 10, -180)),
}


def place(scene, name, initial, mass, friction, mesh, hulls, color, roughness):
    x, y, z, theta = PLACEMENT[name][0 if initial else 1]
    scene.mesh(
        name,
        mesh,
        xyz=np.array([x, y, z]) / 1000,
        xyzw=R.from_euler("z", theta, degrees=True).as_quat(),
        mass=mass,
        friction=friction,
        hulls=hulls,
        color=color,
        roughness=roughness,
    )


def loft(rings):
    """Close a sequence of equally sampled cross sections."""
    a = np.asarray(rings)
    n, k, _ = a.shape
    ix = np.arange(n * k).reshape(n, k)
    i, j = ix[:-1].ravel(), np.roll(ix[:-1], -1, axis=1).ravel()
    faces = [np.c_[i, j, j + k], np.c_[i, j + k, i + k]]
    for end in [ix[0, ::-1], ix[-1]]:
        faces.append(np.c_[np.repeat(end[0], k - 2), end[1:-1], end[2:]])
    m = tr.Trimesh(a.reshape(-1, 3) * 0.001, np.vstack(faces), process=False)
    if m.volume < 0:
        m.invert()
    return m


def mug(scene, initial):
    # The bore is 65 mm in diameter, with 67 mm clear above the floor.
    profile = [
        (0, 1),
        (24, 1),
        (25, 0),
        (30.5, 0),
        (31, 1),
        (31, 2),
        (36, 3.2),
        (37.3, 5),
        (37.5, 7),
        (37.5, 72.5),
        (37.2, 73.7),
        (36, 74.75),
        (35, 75),
        (33.5, 74.5),
        (32.7, 73.6),
        (32.5, 72.5),
        (32.5, 14),
        (31.9, 11),
        (30, 9),
        (27, 8),
        (0, 8),
    ]
    ceramic = tr.creation.revolve(np.array(profile) * 0.001, sections=96)
    floor = tr.creation.cylinder(0.031, 0.008, sections=32).apply_translation((0, 0, 0.004))
    hulls = [floor]
    # Each convex sector follows the inside and outside of the cup.
    for i in range(16):
        a = (i + np.array([0, 0.5, 1])) * np.pi / 8
        pts = [
            [r * np.cos(t), r * np.sin(t), z]
            for t in a
            for r, z in ((29, 2), (37.5, 6), (37.5, 73), (35, 75), (32.5, 73), (29, 8))
        ]
        hulls.append(tr.convex.convex_hull(np.array(pts) / 1000))

    t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    rings = []
    for a in np.linspace(0, np.pi, 33):
        x = 35 + 33 * np.sin(a)
        z = 40 - 21 * np.cos(a)
        b = np.arctan2(21 * np.sin(a), 33 * np.cos(a))
        rings.append(np.c_[x - 4.5 * np.sin(b) * np.cos(t), 5.4 * np.sin(t), z + 4.5 * np.cos(b) * np.cos(t)])
    for i in range(0, 32, 4):
        hulls.append(tr.convex.convex_hull(np.vstack(rings[i : i + 5]) / 1000))
    mesh = tr.util.concatenate([ceramic, loft(rings)])
    place(scene, "mug", initial, 0.250, 0.72, mesh, hulls, (0.066, 0.103, 0.105), 0.27)


def outline(w, d, r, n=9):
    t = np.linspace(0, np.pi * 2, 4 * n, endpoint=False)
    v = t + np.pi / (4 * n)
    return np.c_[(w - r) * np.sign(np.cos(v)) + r * np.cos(t), (d - r) * np.sign(np.sin(v)) + r * np.sin(t)]


def coaster(scene, initial):
    rings = []
    for inset, z in [(4.8, 0), (4, 0.3), (0.18, 7), (0, 8.3), (0.38, 9.55), (1.1, 10)]:
        uv = outline(50 - inset, 50 - inset, 5.6 - inset)
        rings.append(np.c_[uv, np.full(len(uv), z)])
    mesh = loft(rings)
    x, y, z = mesh.vertices.T * 1000
    with Image.open(Path(__file__).with_name("assets") / "walnut.jpg") as texture:
        mesh.visual = tr.visual.TextureVisuals(
            uv=np.c_[0.5 + (x + z * 0.22) / 107, 0.5 - (y + z * 0.39) / 110], image=texture.convert("RGB")
        )
    hull = tr.convex.convex_hull(np.vstack([r[::3] for r in [rings[0], rings[3], rings[-1]]]) / 1000)
    place(scene, "coaster", initial, 0.040, 0.62, mesh, [hull], (1, 1, 1), 0.5)


def mouse(scene, initial):
    # Low glass shell on an aluminium underbody, with two narrow glide rails.
    a = np.linspace(0, np.pi * 2, 64, endpoint=False)
    uv = np.c_[np.cos(a), np.sin(a)]
    x, y = (np.sign(uv) * abs(uv) ** 0.63).T
    rings = []
    for w, d, base, fall in (
        (20, 44, 0.8, 0),
        (22, 47, 1.1, 0),
        (26, 53, 4, 2.8),
        (27.7, 55, 6, 4.8),
        (28.55, 56.75, 8, 5.8),
        (28.55, 56.75, 16, 9.1),
        (27.6, 56, 18.4, 10.4),
        (25, 54, 19.5, 10),
        (19, 49, 20.45, 8.6),
        (10, 39, 21.19, 5.6),
        (4, 22, 21.55, 1.8),
        (1, 3, 21.6, 0.1),
    ):
        rings.append(np.c_[w * x, d * y, base - fall * y**2])
    glides = [
        tr.creation.box([0.003, 0.065, 0.0008]).apply_translation((s * 0.016, 0, 0.0004)) for s in (-1, 1)
    ]
    body = loft(rings[4:])
    bottom = loft(rings[:5])
    hull = tr.convex.convex_hull(np.vstack([r[::4] for r in rings[::2] + rings[-1:]]) / 1000)
    place(scene, "mouse", initial, 0.099, 0.44, body, [hull, *glides], (0.90, 0.923, 0.95), 0.21)
    scene.visual("mouse", bottom, color=(0.53, 0.59, 0.64), metallic=0.8, roughness=0.37)
    scene.visual("mouse", tr.util.concatenate(glides), color=(0.029, 0.031, 0.034), roughness=0.55)


def add(scene, label):
    for build in (mug, coaster, mouse):
        build(scene, label == "initial")
