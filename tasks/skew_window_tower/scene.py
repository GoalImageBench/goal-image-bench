"""Stained wooden blocks on the Franka station. Both goal views show the same assembly."""

import numpy as np
import trimesh
from layout import GOAL, RGB, STOCK, pose, size
from scipy.spatial.transform import Rotation
from wood import block

from gib.sdk import Camera, Scene


def setup(label):
    if label not in ("initial", "tower", "rear"):
        raise ValueError(label)
    live = Camera(eye=(0.16, -0.795, 0.71), target=(-0.03, 0.045, 0.065), fx=1270, fy=1270)
    rear = Camera(eye=(-0.34, 0.51, 0.59), target=(-0.03, 0.045, 0.08), fx=1500, fy=1500)
    scene = Scene(camera=rear if label == "rear" else live)
    layout = STOCK if label == "initial" else GOAL
    for name in GOAL:
        p = pose(layout[name])
        mesh, hull = block(size(name), RGB[name.split("_")[0]])
        scene.mesh(
            name,
            mesh,
            hulls=[hull],
            xyz=p[:3],
            xyzw=p[3:],
            mass=600 * hull.volume,
            color=(1, 1, 1),
            roughness=0.53,
            friction=0.55,
        )
    # Fixed 56 cm softboxes outside the workspace. The lower one reaches
    # under the spans. Both stay on for every view and throughout the run.
    for name, position, power in (
        ("front_light", (0.39, -1.15, 0.50), 3200),
        ("rear_light", (-1.08, 0.78, 0.32), 4200),
    ):
        aim = np.array((-0.03, 0.045, 0.08)) - position
        rotation = trimesh.geometry.align_vectors([0, 0, -1], aim / np.linalg.norm(aim))
        scene.mesh(
            name,
            trimesh.creation.cylinder(radius=0.28, height=0.04, sections=32),
            xyz=position,
            xyzw=Rotation.from_matrix(rotation[:3, :3]).as_quat(),
            fixed=True,
            mass=2.0,
            color=(0.1, 0.1, 0.1),
        )
        scene.light(name, xyz=(0, 0, -0.022), radius=0.27, color=(0.94, 0.97, 1), intensity=power)
    return scene
