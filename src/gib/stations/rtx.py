"""Synchronous RGB capture from Isaac Sim RTX. Newton owns every simulation state."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from gib.registry.evidence import ISAAC

from .camera import TABLE_Z
from .stage import export, matrices, sample


def command():
    default = Path(sys.prefix).parent / ".venv-isaac/bin/python"
    python = Path(os.environ.get("GIB_ISAAC_PYTHON", default)).absolute()
    if not os.access(python, os.X_OK):
        raise RuntimeError(
            f"Missing Isaac Sim interpreter {python}. See CONTRIBUTING.md or set GIB_ISAAC_PYTHON"
        )
    return [str(python), "-P", "-u", str(Path(__file__).with_name("isaac.py")), json.dumps(ISAAC)]


def check_runtime():
    subprocess.run(command(), check=True)


def intrinsics(cal):
    (fx, _, cx), (_, fy, cy), _ = cal["K"]
    return fx, fy, cx, cy


class Sensors:
    """One long-lived Kit process for the external camera and the station's wrists."""

    def __init__(self, world, embodiment):
        cmd = command()
        self.world = world
        self.mounts, self.hands = [], []
        self.embodiment = embodiment
        cal = embodiment.external()
        w, h = cal["image_size_px"]
        cameras = {"/root/external": (w, h, *intrinsics(cal))}
        for name, (link, mount) in embodiment.wrists(world).items():
            self.mounts.append(mount)
            self.hands.append(link)
            k = mount.lens
            cameras[f"/root/{name}"] = (k.width, k.height, k.fx, k.fy, k.cx, k.cy)
        self.shapes = {p.split("/")[-1]: (h, w, 3) for p, (w, h, *_) in cameras.items()}
        self.bytes = sum(int(np.prod(shape)) for shape in self.shapes.values())
        self.segments = [i for ids in world.segments.values() for i in ids]
        folder = world.folder.resolve().parent / "renderer"
        folder.mkdir(exist_ok=True)
        meta, self.lights = export(world, folder, self.segments, cameras)
        self.cloth = [world.cords[name] for name in meta["cloth"]]
        (folder / "stage.json").write_text(json.dumps(meta))
        self.log = folder / "isaac.log"
        self.reset = True
        self.socket, child = socket.socketpair()
        gpu = os.environ.get("GIB_ISAAC_GPU", "0")
        env = os.environ.copy()
        for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "WARP_CACHE_PATH"):
            env.pop(name, None)
        with child, self.log.open("wb") as log:
            self.worker = subprocess.Popen(
                [*cmd, str(child.fileno()), gpu],
                pass_fds=(child.fileno(),),
                env=env,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        # First launch can spend over ten minutes compiling RTX shaders.
        self.socket.settimeout(1200)
        self.stream = self.socket.makefile("rb")
        try:
            if self.stream.read(1) != b"K":
                raise RuntimeError(f"Isaac Sim initialization failed. See {self.log}")
            self.socket.settimeout(600)
        except BaseException:
            self.close()
            raise

    def reset_history(self):
        # Clear history only once all transforms and points at the restored time are in place.
        self.reset = True

    def rgb(self, cal, *, settle=False):
        return self.capture(cal, settle=settle)[0]

    def capture(self, cal, *, settle=False):
        """Return the primary image and optional separate wrist view from one exposure."""
        world = self.world
        poses = world.state.body_q.numpy()
        transforms = [matrices(poses)]
        if self.segments:
            model = world.model
            transforms.append(
                matrices(
                    model.shape_transform.numpy()[self.segments], model.shape_scale.numpy()[self.segments]
                )
            )
        cams = np.tile(np.eye(4), (1 + len(self.hands), 1, 1))
        cams[0, :3, :3] = (np.asarray(cal["R"]) * [1, -1, -1]).T
        cams[0, 3, :3] = np.asarray(cal["C"]) + [0, 0, TABLE_Z]
        for i, (index, mount) in enumerate(zip(self.hands, self.mounts, strict=True), 1):
            q = poses[index]
            r = Rotation.from_quat(q[3:])
            cams[i, :3, :3] = (r * Rotation.from_quat(mount.rot_xyzw)).as_matrix().T
            cams[i, 3, :3] = q[:3] + r.apply(mount.pos)
        transforms.append(cams)
        mode = b"S" if settle else b"R" if self.reset else b"F"
        packet = (
            mode + np.asarray(intrinsics(cal), dtype="<f8").tobytes() + np.concatenate(transforms).tobytes()
        )
        if self.lights:
            levels = [sample(mapping, world.ids, transforms[0]) for mapping in self.lights]
            packet += np.asarray(levels, dtype="<f4").tobytes()
        if self.cloth:
            particles = world.state.particle_q.numpy()
            packet += b"".join(particles[span].tobytes() for span in self.cloth)
        try:
            self.socket.sendall(packet)
            data = self.stream.read(self.bytes)
            if len(data) != self.bytes:
                raise EOFError("Incomplete RGB buffer")
        except (OSError, EOFError) as exc:
            raise RuntimeError(f"Isaac Sim capture failed. See {self.log}") from exc
        self.reset = False
        pixels = np.frombuffer(data, np.uint8)
        views = {}
        offset = 0
        for name, shape in self.shapes.items():
            end = offset + int(np.prod(shape))
            views[name] = pixels[offset:end].reshape(shape)
            offset = end
        return self.embodiment.compose_observation(views), views.get("wrist")

    def close(self):
        self.stream.close()
        self.socket.close()
        try:
            self.worker.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.worker.kill()
            self.worker.wait()
            raise
