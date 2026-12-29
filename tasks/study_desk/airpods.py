"""AirPods 4 in a closed USB-C case. Dimensions in mm."""

import numpy as np
import trimesh as tr
from scipy.spatial.transform import Rotation as R

# Height, half-width and half-depth of the two inner surfaces.
CAVITY = [
    (4.5, 20.5, 8),
    (9, 23, 9.2),
    (16, 24.3, 9.85),
    (33, 24.3, 9.85),
    (37, 23.5, 9.4),
    (40, 22.3, 8.6),
    (43, 19, 7),
    (45, 14, 5.2),
]
STEM = 12.6


def ring(z, a, b, n=80, power=3.1):
    angle = np.arange(n) * (2 * np.pi / n)
    u = np.c_[np.cos(angle), np.sin(angle)]
    return np.c_[u * [a, b] / np.linalg.norm(u, ord=power, axis=1, keepdims=True), np.full(n, z)]


def loft(rows, loop=False):
    """A solid bounded by section rings, optionally with a through bore."""
    points = np.array(rows).reshape(-1, 3)
    n = len(rows[0])
    count = len(points)
    i = np.arange(count if loop else count - n)
    j = i + np.where(i % n == n - 1, 1 - n, 1)
    faces = [np.c_[i, j, (j + n) % count], np.c_[i, (j + n) % count, (i + n) % count]]
    if not loop:
        for k in (np.arange(n)[::-1], np.arange(count - n, count)):
            faces.append(np.c_[np.full(n - 2, k[0]), k[1:-1], k[2:]])
    mesh = tr.Trimesh(points, np.vstack(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def case():
    # Rounded shell. The recessed connector opens downwards inside the flat contact patch.
    bottom = [
        (0, 12.5, 7.2),
        (0.3, 15.3, 7.7),
        (1, 17.9, 8.3),
        (2, 19.6, 8.9),
        (4, 21.9, 9.53),
        (6, 23.3, 10),
        (9, 24.5, 10.37),
        (12, 24.96, 10.54),
        (16, 25.05, 10.6),
        (24, 25.05, 10.6),
        (29, 25.05, 10.56),
        (30.1, 25.04, 10.55),
    ]
    top = [
        (32.5, 25, 10.54),
        (34, 24.96, 10.52),
        (37, 24.42, 10.22),
        (40, 23.15, 9.48),
        (42, 21.59, 8.67),
        (44, 19.1, 7.5),
        (45.4, 16.25, 6.4),
        (46, 13.6, 5.5),
        (46.2, 11, 4.9),
    ]

    def lip(z, a, b, recess):
        p = ring(z, a, b)
        x, y = p.T[:2]
        p[:, 1] += (y < 0) * recess * np.clip((11.8 - abs(x)) / 2, 0, 1)
        return p

    cup = loft(
        [
            ring(1.2, 4.4, 1.4),
            ring(0, 4.4, 1.4),
            *(ring(*r) for r in bottom),
            lip(30.5, 25.03, 10.55, 0.13),
            lip(31.5, 25.02, 10.54, 0.38),
            lip(31.78, 24.93, 10.46, 0.39),
            ring(31.78, 24.3, 9.85),
            *(ring(*r) for r in CAVITY[2::-1]),
        ]
    )
    lid = loft(
        [
            *(ring(*r) for r in reversed(top)),
            ring(32.12, 24.93, 10.46),
            ring(32.12, 24.3, 9.85),
            *(ring(*r) for r in CAVITY[3:]),
        ]
    )
    joint = loft(
        [lip(z, 24.87, 10.44, 0.38) for z in (31.78, 32.12)] + [ring(z, 24.3, 9.85) for z in (32.12, 31.78)],
        loop=True,
    )
    port = loft([ring(z, 4.4, 1.4) for z in (0.18, 1.2)])
    # The hinge and charge indicator are flush in the outer skin.
    hinge = tr.creation.box([19, 0.23, 2.5]).apply_translation([0, 10.48, 32.2])
    light = tr.creation.icosphere(subdivisions=2, radius=0.58)
    light.vertices[:, 1] *= 0.1
    light.apply_translation([0, -10.54, 27.3])
    return cup, lid, joint, port, hinge, light


def ear(side):
    """Mirrored open-fit buds, with stem electrodes and curved dark apertures."""
    # z, lateral offset from earpiece centre, width radius, depth radius.
    profile = [
        (0, 5.2, 2.65, 2.65),
        (0.3, 5.2, 2.95, 2.95),
        (1.2, 5.2, 3.17, 3.17),
        (9.8, 5.2, 3.3, 3.3),
        (12, 4.65, 3.94, 4.3),
        (13.5, 3, 5.7, 5.9),
        (15, 1.4, 7.4, 7.12),
        (17, 0.6, 8.3, 8.24),
        (19, 0.2, 8.9, 8.87),
        (20.9, 0, 9.15, 9.05),
        (23, -0.1, 8.82, 8.84),
        (25, 0, 8, 8.08),
        (27, 0, 6.77, 6.79),
        (28.5, 0, 5.15, 5.17),
        (29.5, 0, 3.4, 3.4),
        (30.05, 0, 1.6, 1.6),
        (30.2, 0, 0.22, 0.22),
    ]
    rows = [ring(z, a, b, 40, 2) + [x, 0, 0] for z, x, a, b in profile]
    tip, body = loft(rows[:3]), loft(rows[2:])

    def aperture(theta, height, width, radius):
        # Subdivide each patch across its crown so it follows the curved surface.
        u, v = ring(0, width, radius, 32, 2).T[:2]
        z, *values = np.array(profile).T
        rows = []
        for extent, t in (
            (1, -0.24),
            (1, 0.05),
            (0.85, 0.1),
            (0.67, 0.1),
            (0.5, 0.1),
            (0.3, 0.1),
            (0.11, 0.1),
        ):
            angle, h = theta + u * extent, height + v * extent
            x, a, b = [np.interp(h, z, value) for value in values]
            rows.append(np.c_[x + (a + t) * np.cos(angle), (b + t) * np.sin(angle), h])
        return loft(rows)

    vents = tr.util.concatenate(
        [
            aperture(-2.48, 23.05, 0.18, 1.25),
            aperture(-1.25, 27.4, 0.225, 2.05),
            aperture(-0.63, 11.5, 0.21, 2.25),
        ]
    )
    # Each electrode sits on the bottom of its own moulded stem socket.
    socket = loft(
        [ring(z, r, r, 40, 2) + [5.2, 0, 0] for z, r in ((4.5 - STEM, 3.97), (7, 3.97), (7, 3.52), (0, 3.52))]
    )
    for piece in (body, tip, vents, socket):
        piece.apply_transform(np.diag([side, 1, 1, 1]))
        piece.apply_translation([10.45 * side, 0, STEM])
    return body, tip, vents, socket


def enclosure():
    # A fitted quarter of the outer envelope. Mirroring gives a single 64-vertex
    # convex collider, with flats for the fingers and the bottom contact patch.
    corner = np.array(
        [
            [10.14, 7.18, 0],
            [17.6, 5.15, 1.07],
            [10.88, 9.19, 3.08],
            [22.27, 3.89, 4.49],
            [19.33, 8.39, 7.15],
            [25.05, 2.2, 10.96],
            [23.55, 6.23, 11.28],
            [10.02, 10.6, 11.84],
            [25.05, 3.19, 34.21],
            [21.93, 7.65, 35.04],
            [11.25, 10.6, 34.15],
            [22.8, 3.6, 40.52],
            [18.17, 7.4, 41.29],
            [17.34, 3.09, 45.04],
            [9.68, 8.5, 42.56],
            [10, 5.09, 46.2],
        ]
    )
    return tr.convex.convex_hull(np.vstack([corner * [x, y, 1] for x in (-1, 1) for y in (-1, 1)]))


def add(scene, label):
    first = label == "initial"
    cup, lid, joint, port, hinge, light = case()
    bodies, tips, vents, sockets = zip(ear(-1), ear(1))
    scene.mesh(
        "pods",
        tr.util.concatenate([cup, lid, *bodies, *sockets]).apply_scale(0.001),
        hulls=[enclosure().apply_scale(0.001)],
        xyz=np.array([132, -297.1, 10.6] if first else [245, -25.1, 10.6]) / 1000,
        xyzw=R.from_euler("x", -90, degrees=True).as_quat(),
        mass=(32.3 + 2 * 4.3) / 1000,
        friction=0.72,
        color=(0.91, 0.93, 0.965),
        roughness=0.21,
    )
    scene.visual(
        "pods",
        tr.util.concatenate([joint, port, *vents]).apply_scale(0.001),
        color=(0.018, 0.022, 0.028),
        roughness=0.49,
    )
    scene.visual(
        "pods",
        tr.util.concatenate([hinge, *tips]).apply_scale(0.001),
        color=(0.56, 0.58, 0.61),
        metallic=0.8,
        roughness=0.32,
    )
    scene.visual("pods", light.apply_scale(0.001), color=(0.05, 0.68, 0.22), roughness=0.23)
