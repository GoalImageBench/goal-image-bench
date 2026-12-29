"""Appearance of the fixed station. Only the render copy of the model is modified."""

from pathlib import Path

import newton as nt
import numpy as np
import trimesh
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade
from scipy.spatial.transform import Rotation

from .camera import TABLE_Z


def robot_mesh(mesh, rgb):
    # Share normals along cylinders but preserve sharp CAD edges and recessed lettering.
    xyz, inv = np.unique(mesh.vertices.reshape(-1, 3), axis=0, return_inverse=True)
    faces = inv.ravel()[mesh.indices.reshape(-1, 3)]
    surface = trimesh.graph.smooth_shade(
        trimesh.Trimesh(xyz, faces, process=False), angle=np.deg2rad(30), facet_minarea=None
    )
    if len(surface.faces) != len(faces):
        raise ValueError("YAM visual mesh lost faces")
    roughness, metallic = mesh.roughness, mesh.metallic
    if np.allclose(rgb, (0.236, 0.245, 0.258)):
        roughness, metallic = 0.36, 0.24
    elif rgb.min() > 0.88:
        roughness, metallic = 0.31, 0.04
    return nt.Mesh(
        surface.vertices,
        surface.faces.flatten(),
        normals=surface.vertex_normals.copy(),
        color=mesh.color,
        roughness=roughness,
        metallic=metallic,
        compute_inertia=False,
    )


def prepare_model(world):
    m = world.model
    colors = m.shape_color.numpy().copy()
    # The floor is the last shape added in World, independent of task colors.
    colors[-1] = (0.32, 0.34, 0.37)
    if world.meta["robot"] == "yam":
        visible = (m.shape_flags.numpy() & int(nt.ShapeFlags.VISIBLE)) != 0
        arms = np.isin(m.shape_body.numpy(), list(world.links.values()))
        meshes = {}
        for i in np.flatnonzero(visible & arms):
            mesh = m.shape_source[i]
            if mesh is None or mesh.texture is not None:
                continue
            if np.allclose(colors[i], (0.12, 0.12, 0.13)) or np.allclose(colors[i], (0.065, 0.07, 0.08)):
                colors[i] = (0.236, 0.245, 0.258)
            key = (id(mesh), tuple(colors[i]))
            if key not in meshes:
                meshes[key] = robot_mesh(mesh, colors[i])
            m.shape_source[i] = meshes[key]
    for ids in world.segments.values():
        for i in ids:
            mesh = m.shape_source[i]
            mesh.texture = np.rint(mesh.texture * colors[i]).clip(0, 255).astype("uint8")
            colors[i] = 1
    linear = np.where(colors < 0.04045, colors / 12.92, ((colors + 0.055) / 1.055) ** 2.4)
    m.shape_color.assign(linear.astype("f"))


def tabletop(stage, world):
    maps = world.meta["bodies"]["table"]["visual"][0]["maps"]
    wood = (world.folder / maps["diffuse"]).resolve(strict=True)
    for prim in list(stage.Traverse()):
        if prim.GetName() != "DiffuseTexture":
            continue
        base = UsdShade.Shader(prim)
        if Path(base.GetInput("file").Get().path) != wood:
            continue
        root = prim.GetParent().GetPath()
        surface = UsdShade.Shader.Get(stage, root.AppendChild("PreviewSurface"))
        base.GetInput("sourceColorSpace").Set("sRGB")
        types = Sdf.ValueTypeNames
        for name in ("normal", "roughness"):
            tex = UsdShade.Shader.Define(stage, root.AppendChild(name))
            tex.CreateIdAttr("UsdUVTexture")
            path = (world.folder / maps[name]).resolve(strict=True)
            tex.CreateInput("file", types.Asset).Set(str(path))
            tex.CreateInput("sourceColorSpace", types.Token).Set("raw")
            tex.CreateInput("st", types.Float2).ConnectToSource(*base.GetInput("st").GetConnectedSource())
            for axis in ("wrapS", "wrapT"):
                tex.CreateInput(axis, types.Token).Set("repeat")
            if name == "normal":
                # Tangent-space OpenGL normals, attenuated for a sealed worktop.
                tex.CreateInput("scale", types.Float4).Set(Gf.Vec4f(0.4, 0.4, 2, 1))
                tex.CreateInput("bias", types.Float4).Set(Gf.Vec4f(-0.2, -0.2, -1, 0))
                tex.CreateOutput("rgb", types.Float3)
                surface.CreateInput(name, types.Normal3f).ConnectToSource(tex.ConnectableAPI(), "rgb")
            else:
                tex.CreateInput("scale", types.Float4).Set(Gf.Vec4f(0.65, 0.65, 0.65, 1))
                tex.CreateInput("bias", types.Float4).Set(Gf.Vec4f(0.18, 0.18, 0.18, 0))
                tex.CreateOutput("r", types.Float)
                surface.GetInput(name).ConnectToSource(tex.ConnectableAPI(), "r")
        return
    raise ValueError("USD export did not bind the station tabletop")


def disk_light(stage, path, spec, intensity):
    """Render a local disk source and an optional author-supplied luminous surface."""
    light = UsdLux.DiskLight.Define(stage, path + "/Source")
    light.AddTranslateOp().Set(Gf.Vec3d(*spec["xyz"]))
    x, y, z, w = spec["xyzw"]
    light.AddOrientOp().Set(Gf.Quatf(w, x, y, z))
    light.CreateRadiusAttr(spec["radius"])
    color = Gf.Vec3f(*spec["color"])
    light.CreateColorAttr(color)
    light.CreateIntensityAttr(intensity)
    if "surface" in spec:
        data = spec["surface"]
        mesh = UsdGeom.Mesh.Define(stage, path + "/Mesh")
        mesh.CreatePointsAttr(data["vertices"])
        mesh.CreateFaceVertexCountsAttr([3] * len(data["faces"]))
        mesh.CreateFaceVertexIndicesAttr(np.ravel(data["faces"]).tolist())
        mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        mesh.CreateDoubleSidedAttr(True)
        mat = UsdShade.Material.Define(stage, path + "/Material")
        shader = UsdShade.Shader.Define(stage, path + "/Material/Surface")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*data["color"]))
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(color * intensity)
        mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(mat)


def lighting(stage):
    dome = UsdLux.DomeLight.Define(stage, "/root/Dome")
    dome.GetIntensityAttr().Set(186.0)
    dome.GetColorAttr().Set(Gf.Vec3f(0.92, 0.96, 1.0))
    key = UsdLux.DistantLight.Define(stage, "/root/Key")
    key.AddRotateXYZOp().Set(Gf.Vec3f(21, -28, 0))
    key.GetAngleAttr().Set(10.0)
    key.GetIntensityAttr().Set(360.0)
    key.GetColorAttr().Set(Gf.Vec3f(1.0, 0.96, 0.91))
    panels = (
        ((-0.92, -0.58, 2.15), (0.75, 0.46), 2100, (1.0, 0.94, 0.88)),
        ((0.94, -0.22, 1.60), (0.42, 0.84), 1570, (0.87, 0.94, 1.0)),
        ((0.04, 0.95, 1.45), (1.05, 0.16), 2600, (1.0, 0.96, 0.88)),
    )
    for i, (pos, size, power, tint) in enumerate(panels):
        light = UsdLux.RectLight.Define(stage, f"/root/Softbox{i}")
        light.GetWidthAttr().Set(size[0])
        light.GetHeightAttr().Set(size[1])
        light.GetIntensityAttr().Set(float(power))
        light.GetColorAttr().Set(Gf.Vec3f(*tint))
        light.AddTranslateOp().Set(Gf.Vec3d(*pos))
        z = np.array(pos) - [0, 0, TABLE_Z + 0.06]
        z /= np.linalg.norm(z)
        x = np.cross([0, 0, 1], z)
        x /= np.linalg.norm(x)
        q = Rotation.from_matrix(np.column_stack((x, np.cross(z, x), z))).as_quat()
        light.AddOrientOp(precision=UsdGeom.XformOp.PrecisionDouble).Set(
            Gf.Quatd(float(q[3]), Gf.Vec3d(*q[:3]))
        )
