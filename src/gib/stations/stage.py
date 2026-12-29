"""Export Newton geometry once. Update poses, optics, light intensity and cloth per exposure."""

from bisect import bisect_left
from math import atan2

import newton as nt
import numpy as np
import warp as wp
from newton.viewer import ViewerUSD
from pxr import Gf, UsdGeom
from scipy.spatial.transform import Rotation

from .materials import disk_light, lighting, prepare_model, tabletop


def matrices(q, scale=None):
    """Convert Newton xyz/xyzw poses to USD row-vector transforms."""
    mats = np.tile(np.eye(4), (len(q), 1, 1))
    mats[:, :3, :3] = Rotation.from_quat(q[:, 3:]).as_matrix().transpose(0, 2, 1)
    if scale is not None:
        mats[:, :3, :3] *= scale[:, :, None]
    mats[:, 3, :3] = q[:, :3]
    return mats


def sample(mapping, ids, transforms):
    """Evaluate a pose map on the current USD row transforms, including after a rewind."""
    a = transforms[ids[mapping["body"]]]
    b = transforms[ids[mapping["reference"]]]
    axis = mapping["axis"]
    if mapping["motion"] == "translation":
        x = axis @ b[:3, :3] @ (a[3, :3] - b[3, :3])
    elif mapping["motion"] == "twist":
        r = b[:3, :3] @ a[:3, :3].T
        # For a relative quaternion (v,w), these are 4*w*(v.axis) and 2*(w*w-(v.axis)**2).
        skew = (r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1])
        x = atan2(sum(u * v for u, v in zip(skew, axis, strict=True)), r.trace() - axis @ r @ axis)
    else:
        raise ValueError("Unsupported pose map")
    return mapping["values"][bisect_left(mapping["breaks"], x)]


def export(world, folder, segments, cameras):
    prepare_model(world)
    model = world.model
    usd = ViewerUSD(str(folder / "scene.usdc"), fps=30)
    stage = usd.stage
    bodies = []
    transforms = matrices(world.state.body_q.numpy())
    for i, mat in enumerate(transforms):
        path = f"/root/body{i}"
        UsdGeom.Xform.Define(stage, path).AddTransformOp().Set(Gf.Matrix4d(mat.tolist()))
        bodies.append(path)
    visible = np.flatnonzero(model.shape_flags.numpy() & int(nt.ShapeFlags.VISIBLE))
    owners = model.shape_body.numpy()
    local = matrices(model.shape_transform.numpy(), model.shape_scale.numpy())
    colors = model.shape_color.numpy()
    types = model.shape_type.numpy()
    paths = {}
    for i in visible:
        owner = owners[i]
        parent = bodies[owner] if owner >= 0 else "/root"
        path = paths[i] = f"{parent}/shape{i}"
        src = model.shape_source[i]
        if types[i] == nt.GeoType.BOX:
            cube = UsdGeom.Cube.Define(stage, path)
            cube.CreateSizeAttr(2.0)
            cube.CreateDisplayColorAttr([Gf.Vec3f(*colors[i].tolist())])
        elif types[i] == nt.GeoType.MESH:
            usd.log_mesh(
                path.removeprefix("/root/"),
                wp.array(src.vertices, dtype=wp.vec3, device="cpu"),
                wp.array(src.indices, dtype=wp.int32, device="cpu"),
                normals=wp.array(src.normals, dtype=wp.vec3, device="cpu")
                if src.normals is not None
                else None,
                uvs=src.uvs,
                texture=src.texture,
                color=colors[i],
                roughness=src.roughness,
                metallic=src.metallic,
                dynamic=False,
            )
        else:
            raise ValueError(f"Unsupported visible geometry {types[i]} for shape {i}")
        UsdGeom.Xformable(stage.GetPrimAtPath(path)).AddTransformOp().Set(Gf.Matrix4d(local[i].tolist()))

    cloth = {}
    for visual in model.deformable_visual_meshes:
        name = f"cloth{visual.index}"
        nodes = np.asarray(world.meta["start"][visual.label], dtype="f")
        triangles = world.meta["cloth"][visual.label]["triangles"]
        usd.log_mesh(
            name,
            wp.array(nodes, dtype=wp.vec3, device="cpu"),
            wp.array(np.asarray(triangles).ravel(), dtype=wp.int32, device="cpu"),
            uvs=visual.uvs,
            texture=visual.texture,
            roughness=0.93,
            metallic=0.0,
            backface_culling=False,
            dynamic=False,
        )
        # Each corner can have a different UV. Hydra recomputes normals on the shared vertices.
        path = "/root/" + name
        mesh = UsdGeom.Mesh.Get(stage, path)
        UsdGeom.PrimvarsAPI(mesh).GetPrimvar("st").SetInterpolation(UsdGeom.Tokens.faceVarying)
        mesh.GetNormalsAttr().Clear()
        # Remove frame-zero time samples so they cannot shadow live default values.
        for attr in (mesh.GetPointsAttr(), mesh.GetExtentAttr()):
            value = attr.Get(0)
            attr.Clear()
            attr.Set(value)
        cloth[visual.label] = (path, len(nodes))

    for path in cameras:
        cam = UsdGeom.Camera.Define(stage, path)
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.001, 1000.0))
        cam.AddTransformOp().Set(Gf.Matrix4d(1))
    tabletop(stage, world)
    lighting(stage)
    dynamic = {}
    for i, (name, spec) in enumerate(world.meta.get("lights", {}).items()):
        parent = bodies[world.ids[name]] if name in world.ids else "/root"
        path = f"{parent}/Emitter{i}"
        mount = UsdGeom.Xform.Define(stage, path)
        if name not in world.ids:
            pose = world.meta["bodies"][name]["pose"]
            mount.AddTransformOp().Set(Gf.Matrix4d(matrices(np.array([pose]))[0].tolist()))
        intensity = spec["intensity"]
        if isinstance(intensity, dict):
            dynamic[path] = intensity
            intensity = sample(intensity, world.ids, transforms)
        disk_light(stage, path, spec, intensity)
    stage.GetRootLayer().Save()
    meta = dict(
        transforms=bodies + [paths[i] for i in segments] + list(cameras),
        cameras=cameras,
        cloth=cloth,
        glass={paths[i]: v for i, v in world.glass.items()},
    )
    if dynamic:
        meta["lights"] = list(dynamic)
    return meta, list(dynamic.values())
