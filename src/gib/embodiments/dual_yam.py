from dataclasses import asdict

import numpy as np
from scipy.spatial.transform import Rotation
from simple_rua.tools.catalog import ToolSpec
from simple_rua_envs import yam as arm
from simple_rua_envs.yam import FORWARD, SIDES
from yam_arena import constants as c
from yam_arena import station

from .base import Embodiment, kinematic_tools, waypoints


class DualYam(Embodiment):
    tools = {
        "move_j": ToolSpec(
            waypoints(14),
            "Synchronized waypoints [left q1..6, opening, right q1..6, opening]. Radians, openings 0 closed to 1 fully open.",
            True,
        ),
        **kinematic_tools(6, dual=True),
    }

    def describe(self, world):
        from gib.stations.camera import TABLE_Z

        w = world
        _, h = self.external()["image_size_px"]
        wrists = {}
        for i, (side, (_, mount)) in enumerate(self.wrists(world).items()):
            lens = mount.lens
            wrists[side] = dict(
                parent=side + "/gripper", pixel_offset_xy=[i * lens.width, h], **asdict(mount)
            )
        return dict(
            robot="Dual I2RT YAM",
            wrist_cameras=wrists,
            description="Table centre, metres, x right, y away and z up. move_j takes synchronized "
            "left q1..6, opening, right q1..6, opening. Radians, opening 0 closed to 1 fully open. "
            "Kinematics require arm left or right. External camera above two unmodified wrist feeds. "
            "No automatic collision avoidance.",
            bases={s: (v - [0, 0, TABLE_Z]).tolist() for s, v in w.bases.items()},
            joint_limits=arm.LIMITS.tolist(),
            max_gap_m=arm.OPEN,
            tcp_offset_m=c.TCP_OFFSET,
            pad_tip_past_tcp_m=c.PAD_TIP_PAST_TCP,
            table=dict(size_xy_m=[1.2, 0.7]),
        )

    def external(self):
        top = station.rig().top_cam
        lens = top.lens
        r = FORWARD * Rotation.from_quat(top.rot_xyzw)
        return dict(
            image_size_px=[1280, 720],
            C=(FORWARD.apply(top.pos) + [0.0, -0.30, -station.TABLE_TOP]).tolist(),
            R=(r.as_matrix() * [1, -1, -1]).tolist(),
            K=[[2 * lens.fx, 0, 2 * lens.cx], [0, 2 * lens.fy, 2 * lens.cy], [0, 0, 1]],
            convention="External view in table coordinates, right/down/forward.",
        )

    def create_controller(self, folder, output, stop):
        from gib.runtime.yam import YamController, load

        return YamController(load(folder), output, stop)

    def assets(self, data):
        data.update(robot="yam", yam_rack=True)
        data["bodies"] = {"table": data["bodies"]["table"]}
        return lambda f: f.name in ("table.npz", "rig.json") or f.name.startswith("oak_")

    def visual_world(self, folder):
        from gib.runtime.world import SensorGeometry
        from gib.runtime.yam import YamWorld

        class View(SensorGeometry, YamWorld):
            pass

        return View(folder, device="cpu", ground_color=0.94)

    def public_state(self, state):
        return {k: state[k] for k in ("joint_pos", "left", "right")}

    def wrists(self, world):
        mounts = station.rig().wrist_cams
        return {side: (world.links[side + "/gripper"], mounts[side]) for side in SIDES}

    def compose_observation(self, views):
        return np.vstack((views["external"], np.hstack([views[k] for k in SIDES])))
