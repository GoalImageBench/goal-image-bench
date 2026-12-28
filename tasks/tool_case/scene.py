"""The metrology drawer. All construction dimensions are millimetres."""

import numpy as np
import trimesh as tm
import workshop as ws
from scipy.spatial.transform import Rotation

from gib.sdk import Camera, Scene


def box(x, y, z, w, d, h):
    return tm.creation.box([w, d, h]).apply_translation((x, y, z))


def bodies(parts):
    return [m.apply_scale(0.001) for m in parts]


def setup(label: str) -> Scene:
    camera = {
        "initial": Camera((0.035, -0.5, 0.8), (0, 0.01, 0.03), fx=1205, fy=1205),
        "loaded": Camera((0, -0.18, 0.68), (0, -0.043, 0.022), fx=1915, fy=1915),
        "closed": Camera((0.05, -0.53, 0.37), (0, 0.035, 0.03), fx=1380, fy=1380),
    }[label]
    scene = Scene(camera)
    dy = 165 if label == "closed" else 0
    cabinet = [
        box(0, 63, 4, 350, 384, 8),
        box(0, 150, 63, 350, 210, 30),
        box(0, 249, 28, 350, 12, 40),
        box(0, 224, 23, 280, 34, 30),
    ]
    tray = [
        box(0, -41, 12, 316, 164, 8),
        box(0, -128, 28, 316, 10, 40),
        box(0, 38, 30, 316, 6, 28),
        box(0, -156, 31, 104, 12, 15),
    ]
    for sign in (-1, 1):
        cabinet.extend(
            [
                box(sign * 170, 63, 15, 10, 384, 14),
                box(sign * 166.9, 63, 23, 16.2, 384, 5),
                box(sign * 166.9, 144, 36.75, 16.2, 198, 22.5),
                box(sign * 162, -127, 14, 6, 4, 12),
            ]
        )
        tray.extend(
            [
                box(sign * 154, -44, 28, 8, 158, 24),
                box(sign * 161, -40, 13, 6, 168, 8),
                box(sign * 41, -141.5, 31, 12, 17, 13),
            ]
        )
    # Trim the insert from the outside edges of each recess.
    felt = [
        (-150, -144, -123, 35),
        (-144, 150, 34, 35),
        (-144, -5, 31, 34),
        (-6, 8, -24, 34),
        (134, 150, -24, 34),
        (-144, -6, -24, -21),
        (-144, 150, -123, -114),
        (-144, -140, -114, -24),
        (-96, 14, -114, -60),
        (14, 55, -114, -24),
        (135, 150, -114, -24),
        (55, 135, -114, -109),
        (55, 135, -31, -24),
    ]
    tray += [box((a + b) / 2, (c + d) / 2, 21, b - a, d - c, 10) for a, b, c, d in felt]
    tray.append(box(-41, -42, 19.9, 110, 36, 7.8))

    # The frame and innermost drawer bottom carry the mass, all runners are solid.
    def timber(part):
        x, y, z = part.center_mass
        w, d, h = part.extents
        return ws.block(x, y, z, w, d, h, 1.9, 0.85)

    case = [timber(m) for i, m in enumerate(cabinet) if i != 1]
    case.append(ws.block(0, 150, 62.5, 350, 210, 29, 4, 1.7))
    boards = [timber(tray[i]) for i in (1, 2, 4, 7)]
    boards.append(ws.block(0, -41, 11.6, 316, 164, 7.2, 1.2))
    scene.mesh(
        "cabinet",
        ws.texture(ws.join(case), "walnut"),
        mass=3,
        xyz=(0, 0, 0),
        fixed=True,
        hulls=bodies(cabinet),
        friction=0.09,
        color=(1, 1, 1),
        roughness=0.42,
    )
    scene.mesh(
        "drawer",
        ws.texture(ws.join(boards), "walnut"),
        mass=0.52,
        xyz=(0, 0.001 * dy, 0),
        hulls=bodies(tray),
        friction=0.39,
        color=(1, 1, 1),
        roughness=0.37,
    )
    ws.fittings(scene)
    # name, stock centre on felt, stock dimensions, mass, scattered pose
    for name, target, size, mass, (x, y, yaw, roll, pitch) in (
        ("level", (-75, 5), (126, 40, 20), 0.068, (-272, 48, 23, 90, 0)),
        ("meter", (71, 5), (114, 46, 22), 0.087, (277, 88, -32, -90, 0)),
        ("square", (-118, -69), (32, 78, 20), 0.065, (-352, -89, -20, 0, -90)),
        ("gauge", (95, -70), (68, 66, 26), 0.094, (329, -126, 24, 90, 0)),
    ):
        parts = [box(0, 0, 0, *size)]
        if name == "square":
            parts.append(box(71, 27, 0, 110, 24, 4))
        rot = Rotation.identity()
        xyz = [target[0], target[1] + dy, 16 + size[2] / 2]
        if label == "initial":
            rot = Rotation.from_euler("ZYX", [yaw, pitch, roll], degrees=True)
            xyz = [x, y, size[1 if roll else 0] / 2]
        if name == "level":
            main = [ws.block(0, 0, -1, 110, 40, 18, 1.1, 0.6)]
            mat = ws.BLUE
        elif name == "square":
            main = [ws.block(0, 0, 0, 26, 78, 15.6, 1.5), ws.block(69.5, 27, 0, 113, 24, 4, 0.62)]
            mat = ws.STEEL
        else:
            main = [ws.block(0, 0, -1, *size[:2], size[2] - 2, 5, 1.2)]
            mat = ws.RUBBER
        color, rough, metal = mat
        scene.mesh(
            name,
            ws.join(main),
            mass=mass,
            xyz=0.001 * np.array(xyz),
            xyzw=rot.as_quat(),
            hulls=bodies(parts),
            friction=0.96,
            color=color,
            roughness=rough,
            metallic=metal,
        )
        getattr(ws, name)(scene)
    return scene
