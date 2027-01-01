"""Two-tier Calder-style hanging kinetic mobile on the Dual YAM tabletop."""

import layout as g
import mobile as mb
import numpy as np

from gib.sdk import Camera, Scene

# Front elevation close-up framing the stand, all three balanced beams, V-notches, and all five ornaments
CLOSE = dict(eye=(0.0, -0.58, 0.24), target=(-0.015, 0.055, 0.205), fx=1100, fy=1100)


def setup(label: str) -> Scene:
    s = Scene(camera=Camera(**CLOSE) if label == "mobile_close" else None)
    parts = mb.all_parts()

    if label == "initial":
        rest = {name: mb.flat_rest_pose(name) for name in g.MOVABLE}
        poses = g.initial_poses(rest)
    else:
        poses = g.goal_poses()

    for name, part in parts.items():
        xyz_mm, rot = poses[name]
        fixed = name == "stand"
        s.mesh(
            name,
            part["solid"],
            xyz=np.asarray(xyz_mm, float) / 1000.0,
            xyzw=rot.as_quat(),
            mass=1.0 if fixed else part["mass"],
            fixed=fixed,
            hulls=part["hulls"],
            color=part.get("color", (1.0, 1.0, 1.0)),
            roughness=part.get("roughness", 0.42),
            metallic=part.get("metallic", 0.0),
            friction=part.get("friction", 0.35),
        )
        for vis_mesh, v_color, v_rough, v_metal in part.get("visuals", ()):
            s.visual(name, vis_mesh, color=v_color, roughness=v_rough, metallic=v_metal)
    return s
