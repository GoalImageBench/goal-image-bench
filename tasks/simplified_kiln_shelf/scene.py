"""Two-tier tabletop pottery kiln and cranked-neck kiln fork on the Franka Panda station."""

import kiln as km
import layout as g
import numpy as np

from scipy.spatial.transform import Rotation as R

from gib.sdk import Camera, Scene

# Front view through the quartz window and past the open +X mouth. At least 85% of every loaded vessel is visible,
# with the mug's handle and the pitcher's spout in outline.
CLOSE = dict(eye=(-0.09, -0.60, 0.17), target=(-0.33, 0.0, 0.105), fx=1150, fy=1150)


def setup(label: str) -> Scene:
    s = Scene(camera=Camera(**CLOSE) if label == "kiln_close" else None)
    parts = km.all_parts()
    poses = g.initial_poses() if label == "initial" else g.goal_poses()

    for name, part in parts.items():
        xyz_mm, rot = poses[name]
        s.mesh(
            name,
            part["solid"],
            xyz=np.asarray(xyz_mm, float) / 1000.0,
            xyzw=rot.as_quat(),
            mass=part["mass"],
            fixed=part["fixed"],
            hulls=part["hulls"],
            color=part.get("color", (1.0, 1.0, 1.0)),
            roughness=part.get("roughness", 0.5),
            metallic=part.get("metallic", 0.0),
            friction=part.get("friction", 0.5),
        )
        for vis_mesh, v_color, v_rough, v_metal, v_ior in part.get("visuals", ()):
            s.visual(
                name,
                vis_mesh,
                color=v_color,
                roughness=v_rough,
                metallic=v_metal,
                glass_ior=v_ior,
            )
        if name in g.LAMPS:
            # Aim the beam 35 degrees inwards, from the window side across the pots.
            s.light(
                name,
                xyz=(0.0, 0.0, -0.0066),
                xyzw=R.from_euler("x", 35.0, degrees=True).as_quat(),
                radius=0.009,
                color=(1.0, 0.94, 0.85),
                intensity=9000.0,
                surface=(km.lamp_glow(), (0.9, 0.9, 0.9)),
            )
    return s
