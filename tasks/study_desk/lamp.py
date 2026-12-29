"""A full-size reading lamp. Design dimensions are in millimetres."""

import numpy as np
import trimesh as tr
from scipy.spatial.transform import Rotation as R

from gib.sdk import PoseMap

FOOT = np.array([-275, 225, 0])
PIVOT = np.array([0, 33, 236.08])
SWITCH = np.array([-22, -35, 29.64])
OFF, ON = -14, 14
PARK, AIM = -10, -88
CUTOFF = np.deg2rad(7)
BLACK = (0.031, 0.038, 0.043)
GOLD = (0.78, 0.46, 0.16)
IVORY = (0.84, 0.81, 0.72)
STEEL = (0.45, 0.49, 0.52)
TILT = R.from_euler("y", -39, degrees=True)
SOCKET = np.array([31, 0, 313]) - [0, 0, PIVOT[2]]


def lathe(profile):
    return tr.creation.revolve(np.asarray(profile), sections=72)


def cylinder(r, a, b):
    return tr.creation.cylinder(r, segment=[a, b], sections=32)


def post(r, z, top):
    return cylinder(r, (0, 0, z), (0, 0, top))


def box(center, size):
    return tr.creation.box(size).apply_translation(center)


def join(parts):
    return tr.util.concatenate(parts).apply_scale(0.001)


def trim(scene, name, parts, color, metal=0.0, roughness=0.36):
    scene.visual(name, join(parts), color=color, metallic=metal, roughness=roughness)


def body(scene, name, position, rotation, mass, friction, shell, hulls, color=BLACK):
    scene.mesh(
        name,
        join(shell),
        xyz=position * 0.001,
        xyzw=rotation.as_quat(),
        mass=mass,
        friction=friction,
        hulls=[piece.copy().apply_scale(0.001) for piece in hulls],
        color=color,
        metallic=0.42,
        roughness=0.32,
    )


def stand(scene):
    foot = lathe(
        [
            (0, 0),
            (66, 0),
            (69.5, 2.5),
            (70, 4),
            (70, 15),
            (69.7, 18),
            (68.8, 20.7),
            (67, 23),
            (64, 24.6),
            (61, 25),
            (0, 25),
        ]
    )
    # The bearing fits around the upper spindle. Its flange is captive below.
    neck = [
        post(9, 25, 176),
        post(15, 176, 180),
        box((0, 12.8, 182.5), (11, 3, 5)),
        *[box((s * 8.45, 0, 210.5), (5.1, 22, 51)) for s in (-1, 1)],
        *[box((0, s * 8.45, 210.5), (11.8, 5.1, 51)) for s in (-1, 1)],
    ]
    neck = [piece.apply_translation((0, 33, 0)) for piece in neck]
    # Two captured journals leave only the pitch of the rocker free.
    journals = []
    for s in (-1, 1):
        x = s * 14.3
        for y, z, depth, height in (
            (0, -3.63, 10, 1.94),
            (0, 3.63, 10, 1.94),
            (-3.83, 0, 2.34, 5.32),
            (3.83, 0, 2.34, 5.32),
        ):
            journals.append(box(SWITCH + [x, y, z], (4, depth, height)))
        journals.append(box(SWITCH + [17 * s, 0, 0], (1.4, 10, 9.2)))
    parts = [foot, *neck, *journals]
    body(scene, "lamp", FOOT, R.identity(), 1.03, 0.86, parts, parts)
    trim(
        scene,
        "lamp",
        [
            post(70.06, 5.5, 6.6),
            *[
                post(r, lo, hi).apply_translation((0, 33, 0))
                for r, lo, hi in ((15, 25, 28), (11, 28, 36), (9.15, 169, 172))
            ],
            *[cylinder(2.4, SWITCH + [s * 17.7, 0, 0], SWITCH + [s * 18.2, 0, 0]) for s in (-1, 1)],
        ],
        GOLD,
        0.83,
    )
    trim(scene, "lamp", [post(9.08, 38, 169).apply_translation((0, 33, 0))], STEEL, 0.87)


def rocker(scene, first):
    axle = cylinder(2.6, (-16.15, 0, 0), (16.15, 0, 0))
    paddle = tr.convex.convex_hull(
        [
            [sx * x, sy * y, z]
            for sx in (-1, 1)
            for sy in (-1, 1)
            for x, y, z in ((11.2, 19, 0), (12, 18.2, 0), (11.2, 19, 5.5), (12, 18.2, 5.5), (11.2, 18.2, 6.3))
        ]
    )
    rot = R.from_euler("x", OFF if first else ON, degrees=True)
    body(
        scene, "switch", FOOT + SWITCH, rot, 0.015, 0.17, [paddle, axle], [paddle, axle], (0.68, 0.105, 0.031)
    )
    ring = tr.creation.torus(major_radius=3.1, minor_radius=0.59, major_sections=40, minor_sections=8)
    trim(
        scene,
        "switch",
        [
            ring.apply_translation((0, 10, 6.32)),
            box((0, -10, 6.42), (1.36, 7, 0.24)),
        ],
        IVORY,
    )


def barrel(mesh):
    mesh.vertices = TILT.apply(mesh.vertices) + SOCKET
    return mesh


def head(scene, first):
    stem = [
        post(10, -55.7, -51.5),
        post(5.8, -51.5, 0),
        post(12.5, 0, 19),
        cylinder(8.5, (0, 0, 17), (0, 0, 55)),
        cylinder(8.5, (0, 0, 52), (34, 0, 73)),
    ]
    # Rolled lip and closed metal shell with a recessed opal diffuser.
    profile = [
        (62.8, -170),
        (64.2, -169.7),
        (65, -168.6),
        (65, -166.5),
        (64, -165),
        (54, -121),
        (40, -70),
        (37, -62),
        (32, -56),
        (27.5, -52),
        (26, -49),
        (26, -4),
        (25.5, -2.4),
        (24.5, -1),
        (22, 0),
        (0, 0),
        (0, -2),
        (24.4, -2),
        (24.4, -50),
        (26.5, -53.5),
        (35.4, -63),
        (38.5, -70),
        (52.5, -121),
        (62.3, -165),
        (62.3, -169.4),
        (62.8, -170),
    ]
    shell = barrel(lathe(profile))
    rot = R.from_euler("z", PARK if first else AIM, degrees=True)
    body(scene, "shade", FOOT + PIVOT, rot, 0.255, 0.16, [*stem, shell], [*stem, shell])
    trim(
        scene,
        "shade",
        [
            barrel(lathe([(60.9, -168), (62.3, -168), (60.45, -157), (55.7, -157), (60.9, -168)])),
            barrel(post(56.2, -156.7, -155.1)),
        ],
        IVORY,
        0.04,
        0.51,
    )
    trim(
        scene,
        "shade",
        [
            post(12.6, 4, 9),
            barrel(post(26.1, -45, -41)),
            barrel(post(26.1, -12, -11)),
            barrel(lathe([(64.8, -168.5), (65.15, -168.5), (65.15, -166.4), (64.8, -166.4), (64.8, -168.5)])),
        ],
        GOLD,
        0.78,
    )
    ribs = [barrel(post(26.13, -d, 1.25 - d)) for d in range(18, 38, 4)]
    trim(scene, "shade", ribs, (0.012, 0.012, 0.014), 0.2)


def add(scene, label):
    first = label == "initial"
    stand(scene)
    rocker(scene, first)
    head(scene, first)
    # The emitter sits 7 mm in front of the diffuser, inside the rim.
    diffuser = tr.creation.revolve([(0, -157), (55.7, -157)], sections=64)
    scene.light(
        "shade",
        xyz=tuple((SOCKET + TILT.apply([0, 0, -164])) * 0.001),
        xyzw=tuple(TILT.as_quat()),
        radius=0.0557,
        color=(1.0, 0.72, 0.44),
        intensity=PoseMap(
            "switch", "lamp", "twist", axis=(1.0, 0.0, 0.0), breaks=(CUTOFF,), values=(0.0, 12000.0)
        ),
        surface=(barrel(diffuser).apply_scale(0.001), (0.65, 0.65, 0.65)),
    )
