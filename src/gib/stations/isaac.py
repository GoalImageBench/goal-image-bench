"""Private Isaac Sim process. Kit owns its main thread and never steps physics."""

import json
import resource
import socket
import sys
from importlib.metadata import version
from pathlib import Path
from struct import unpack


def check(versions):
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("Isaac Sim requires a separate Python 3.11 environment")
    for package, expected in versions.items():
        if version(package) != expected:
            raise RuntimeError(f"Expected {package} {expected}, found {version(package)}")


def start(gpu):
    import warp  # noqa: F401  Load the pinned Python wheel before Kit extensions.
    from isaacsim import SimulationApp

    return SimulationApp(
        dict(
            headless=True,
            hide_ui=True,
            limit_cpu_threads=4,
            active_gpu=gpu,
            physics_gpu=gpu,
            multi_gpu=False,
            disable_viewport_updates=True,
            sync_loads=True,
            fast_shutdown=True,
            enable_crashreporter=False,
            extra_args=[
                "--/app/hydraEngine/waitIdle=true",
                "--/app/updateOrder/checkForHydraRenderComplete=1000",
                "--/persistent/rtx/modes/rt2/enabled=true",
                "--/persistent/rtx/modes/rt/enabled=true",
                "--/persistent/rtx/modes/pt/enabled=true",
                "--/app/settings/persistent=false",
                "--/app/asyncRendering=false",
                "--/app/asyncRenderingLowLatency=false",
                "--/app/runLoops/main/rateLimitEnabled=false",
                "--/app/renderer/waitIdle=true",
                "--/renderer/multiGpu/enabled=false",
                "--/rtx-transient/resourcemanager/texturestreaming/enabled=false",
                "--/app/file/ignoreUnsavedOnExit=true",
                "--/app/window/enabled=false",
                "--/app/extensions/registryEnabled=false",
                "--/log/file=" + str(Path.cwd() / "kit.log"),
            ],
        )
    )


def light_attributes(stage, path):
    source = stage.GetPrimAtPath(path + "/Source")
    shader = stage.GetPrimAtPath(path + "/Material/Surface")
    emission = shader.GetAttribute("inputs:emissiveColor") if shader else None
    return source.GetAttribute("inputs:intensity"), source.GetAttribute("inputs:color").Get(), emission


def update_lights(lights, stream):
    levels = unpack(f"<{len(lights)}f", stream.read(len(lights) * 4))
    for (intensity, color, emission), power in zip(lights, levels, strict=True):
        if intensity.Get() != power:
            intensity.Set(power)
            if emission:
                emission.Set(color * power)


def serve(app, client, meta):
    import carb
    import cv2
    import numpy as np
    import omni.replicator.core as rep
    import omni.usd
    from isaacsim.core.experimental.materials import OmniGlassMaterial
    from pxr import Gf, Sdf, UsdGeom, UsdShade, Vt

    ctx = omni.usd.get_context()
    if not ctx.open_stage(str(Path.cwd() / "scene.usdc")):
        raise RuntimeError("Cannot open Newton USD stage")
    stage = ctx.get_stage()
    materials = {}
    for path, (ior, roughness) in meta["glass"].items():
        key = (ior, roughness)
        if key not in materials:
            name = f"/root/glass{len(materials)}"
            glass = OmniGlassMaterial(paths=name)
            glass.set_input_values("glass_ior", [ior])
            glass.set_input_values("frosting_roughness", [roughness])
            glass.set_input_values("thin_walled", [False])
            materials[key] = UsdShade.Material.Get(stage, name)
        api = UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath(path))
        api.Bind(materials[key], UsdShade.Tokens.strongerThanDescendants)

    products, sensors = [], []
    sampling = {}

    def optics(path, params):
        width, height = meta["cameras"][path][:2]
        fx, fy, cx, cy = params
        # Kit 107 uses square pixels even for unequal USD apertures. Cover the
        # full field, then sample the requested pixel pitch about the raster centre.
        focal = min(fx, fy)
        sx, sy = focal / fx, focal / fy
        sampling[path] = np.array([[sx, 0, (1 - sx) * (width - 1) / 2], [0, sy, (1 - sy) * (height - 1) / 2]])
        lens = 25.0
        cam = UsdGeom.Camera.Get(stage, path)
        cam.GetFocalLengthAttr().Set(lens)
        cam.GetHorizontalApertureAttr().Set(lens * width / focal)
        cam.GetVerticalApertureAttr().Set(lens * height / focal)
        cam.GetHorizontalApertureOffsetAttr().Set(lens * (width / 2 - cx) / fx)
        cam.GetVerticalApertureOffsetAttr().Set(lens * (cy - height / 2) / fy)

    def create_products():
        for rgb, product in zip(sensors, products, strict=True):
            rgb.detach([product.path])
        for product in products:
            product.destroy()
        app.update()
        products.clear()
        sensors.clear()
        for path, (w, h, *_) in meta["cameras"].items():
            product = rep.create.render_product(path, (w, h))
            products.append(product)
            rgb = rep.AnnotatorRegistry.get_annotator("rgb", device="cpu")
            rgb.attach([product.path])
            sensors.append(rgb)

    for path, (_, _, *intrinsics) in meta["cameras"].items():
        optics(path, intrinsics)
    create_products()
    cfg = carb.settings.get_settings()
    for key, value in {
        "/rtx/rendermode": "RaytracedLighting",
        "/rtx/translucency/enabled": True,
        "/rtx/translucency/maxRefractionBounces": 8,
        "/rtx/dlss/frameGeneration": False,
        "/rtx/post/dlss/execMode": 3,
        "/rtx/hydra/geometrySyncLoads": True,
        "/rtx/hydra/progressiveSceneLoad": False,
    }.items():
        cfg.set(key, value)
    # In Kit 107 the render products must be initialized before switching to RT2.
    for _ in range(24):
        app.update()
    if not cfg.get("/rtx-transient/rt2Enabled"):
        raise RuntimeError("RTX Real-Time 2.0 is unavailable")
    cfg.set("/rtx/rendermode", "RealTimePathTracing")
    cfg.set("/rtx/rtpt/maxSpecularAndTransmissionBounces", 8)
    cfg.set("/rtx/rtpt/maxVolumeBounces", 15)

    transforms = [stage.GetPrimAtPath(p).GetAttribute("xformOp:transform") for p in meta["transforms"]]
    lights = [light_attributes(stage, path) for path in meta.get("lights", ())]
    cloth = []
    for path, count in meta["cloth"].values():
        mesh = UsdGeom.Mesh.Get(stage, path)
        faces = mesh.GetFaceVertexCountsAttr()
        cloth.append((mesh.GetPointsAttr(), mesh.GetExtentAttr(), faces, faces.Get(), count))
    top = next(iter(meta["cameras"]))
    lens = None

    def step():
        rep.orchestrator.step(rt_subframes=1, delta_time=0.0, pause_timeline=True)
        if cfg.get("/rtx/rendermode") != "RealTimePathTracing":
            raise RuntimeError("Isaac Sim changed render mode")

    def capture():
        step()
        views = []
        for sensor, (path, (w, h, *_)) in zip(sensors, meta["cameras"].items(), strict=True):
            image = np.asarray(sensor.get_data())
            if image.shape[:2] != (h, w) or image.dtype != np.uint8:
                raise RuntimeError(f"Invalid RGB buffer {image.shape} {image.dtype}")
            affine = sampling[path]
            if affine[0, 0] != 1 or affine[1, 1] != 1:
                image = cv2.warpAffine(
                    image,
                    affine,
                    (w, h),
                    flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                    borderMode=cv2.BORDER_REPLICATE,
                )
            views.append(image[:, :, :3])
        return np.concatenate([v.reshape(-1) for v in views])

    client.sendall(b"K")
    with client.makefile("rb") as stream:
        while mode := stream.read(1):
            intrinsics = tuple(np.frombuffer(stream.read(32), dtype="<f8"))
            if intrinsics != lens:
                optics(top, intrinsics)
                lens = intrinsics
            data = stream.read(len(transforms) * 128)
            matrices = np.frombuffer(data, dtype="<f8").reshape(len(transforms), 4, 4)
            with Sdf.ChangeBlock():
                for attr, mat in zip(transforms, matrices, strict=True):
                    attr.Set(Gf.Matrix4d(mat.tolist()))
                if lights:
                    update_lights(lights, stream)
                for points, extent, faces, triangles, count in cloth:
                    q = np.frombuffer(stream.read(count * 12), dtype="<f4").reshape(count, 3)
                    points.Set(Vt.Vec3fArray.FromNumpy(q))
                    extent.Set(Vt.Vec3fArray.FromNumpy(np.stack((q.min(0), q.max(0)))))
                    # Kit 107 can keep an old vertex buffer after a points-only edit.
                    # Invalidate Hydra's mesh cache without changing the topology.
                    faces.Clear()
                    faces.Set(triangles)
            if mode in (b"S", b"R"):
                # Accumulation reset alone can leave the old silhouette in the denoiser.
                # Drain the annotators before replacing all views at this boundary.
                step()
                create_products()
                ctx.reset_renderer_accumulation()
            if mode == b"S":
                # Static labels and frame zero only. One exposure per step during motion.
                for _ in range(48):
                    step()
                total = capture().astype(np.uint16)
                for _ in range(23):
                    total += capture()
                frame = ((total + 12) // 24).astype(np.uint8)
            else:
                frame = capture()
            client.sendall(frame.tobytes())


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    check(json.loads(sys.argv[1]))
    if len(sys.argv) > 2:
        with socket.socket(fileno=int(sys.argv[2])) as sock:
            app = start(int(sys.argv[3]))
            try:
                serve(app, sock, json.loads(Path("stage.json").read_text()))
            except Exception:
                import traceback

                traceback.print_exc()
                raise
            finally:
                app.close()
