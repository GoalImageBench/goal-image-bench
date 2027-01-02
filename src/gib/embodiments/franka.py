import json
from dataclasses import asdict
from functools import cache

import numpy as np
from pydantic import Field
from scipy.spatial.transform import Rotation
from simple_rua.tools.catalog import Arguments, ToolSpec
from yam_arena.rig import Camera, Lens

from .base import Embodiment, kinematic_tools, waypoints


@cache
def wrist():
    # The virtual RGB pinhole sits on the lens row, midway between the fingers.
    # In panda_hand coordinates, OpenGL +X points along hand +Y.
    tilt = np.deg2rad(32)
    c, s = np.cos(tilt), np.sin(tilt)
    axes = [[0, c, s], [1, 0, 0], [0, s, -c]]
    # Nominal D415 RGB field of view, without lens distortion.
    width, height = 1280, 720
    cx, cy = width / 2, height / 2
    fx, fy = [cx, cy] / np.tan(np.deg2rad([69, 42]) / 2)
    return Camera(
        (0.0465, 0.0, 0.036),
        tuple(Rotation.from_matrix(axes).as_quat()),
        "opengl",
        Lens(fx, fy, cx, cy, width, height),
    )


class Grip(Arguments):
    width: float = Field(ge=0, le=0.08)


class Franka(Embodiment):
    tools = {
        "move_j": ToolSpec(waypoints(7), "Move through absolute 7-joint waypoints in radians.", True),
        "move_l": ToolSpec(waypoints(7), "Straight TCP segments [x,y,z,qw,qx,qy,qz], metres.", True),
        "move_xyzyaw": ToolSpec(waypoints(4), "Top-down TCP segments [x,y,z,yaw_degrees], metres.", True),
        "gripper": ToolSpec(Grip, "Set total finger gap in metres.", True),
        **kinematic_tools(7),
    }

    def describe(self, world):
        from gib.stations.camera import ASSETS

        robot = json.loads((ASSETS / "rig.json").read_text())["robot"]
        robot["description"] += (
            " Only the external view is attached. Each observation and goal has a synchronized "
            "wrist_image_path in ../obs/wrist/ with the same filename. Open it with view_image or Python."
        )
        robot["tcp_offset_m"] = [0, 0, 0.1034]
        robot["wrist_cameras"] = {"wrist": dict(parent="panda_hand", **asdict(wrist()))}
        return robot

    def wrists(self, world):
        return {"wrist": (world.links["panda_hand"], wrist())}

    def external(self):
        return self.describe(None)["camera"]

    def create_controller(self, folder, output, stop):
        from simple_rua_envs.panda.robot import DEFAULT_GRIPPER

        from gib.runtime.controller import Controller, load

        return Controller(load(folder), DEFAULT_GRIPPER, output, stop)

    def assets(self, data):
        data.update(robot="panda", yam_rack=False)
        return lambda f: f.name != "scene.json"

    def visual_world(self, folder):
        from gib.runtime.world import SensorGeometry, World

        class View(SensorGeometry, World):
            pass

        return View(folder, device="cpu", ground_color=0.94)

    def public_state(self, state):
        return {k: state[k] for k in ("joints", "xyz", "quat_wxyz", "width", "yaw_deg") if k in state}
