"""Compile author data on top of a read-only station."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from gib.embodiments import resolve
from gib.stations.camera import ASSETS, TABLE_Z

from .cord import check_cords
from .fabric import material


def surface(arrays, part, prefix=""):
    mesh = part["mesh"]
    if mesh.is_empty:
        raise ValueError("Empty visual mesh")
    data = dict(
        v=np.asarray(mesh.vertices, "f"),
        f=np.asarray(mesh.faces, "i"),
        n=np.asarray(mesh.vertex_normals, "f"),
    )
    if "box" in part:
        data.update(
            v=data["v"][data["f"]].reshape(-1, 3),
            f=np.arange(36, dtype="i").reshape(-1, 3),
            n=np.repeat(np.asarray(mesh.face_normals, "f"), 3, axis=0),
        )
    identity = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    meta = dict(
        pose=identity,
        color=list(part["color"]),
        roughness=part["roughness"],
        metallic=part["metallic"],
        vertices=prefix + "v",
        faces=prefix + "f",
        normals=prefix + "n",
        maps={},
    )
    if (
        getattr(mesh.visual, "uv", None) is not None
        and getattr(mesh.visual.material, "image", None) is not None
    ):
        data.update(
            uv=np.asarray(mesh.visual.uv, "f"), tex=np.asarray(mesh.visual.material.image.convert("RGB"))
        )
        meta.update(uv=prefix + "uv", texture=prefix + "tex")
    if (ior := part.get("glass_ior")) is not None:
        if not np.isfinite(ior) or ior <= 1 or part["metallic"] or "tex" in data:
            raise ValueError("Glass requires IOR > 1, zero metallic and an untextured surface")
        meta["glass_ior"] = float(ior)
    arrays.update({prefix + k: v for k, v in data.items()})
    return meta


def body(folder, name, part):
    mesh = part["mesh"]
    hulls = part["hulls"]
    pieces = [mesh.convex_hull] if hulls is None else [h.convex_hull for h in hulls]
    if not pieces or mesh.is_empty:
        raise ValueError(f"Empty geometry for {name}")
    arrays = {}
    visuals = [surface(arrays, part)]
    visuals.extend(surface(arrays, v, f"layer{i}_") for i, v in enumerate(part.get("visuals", ())))
    collision = []
    cfg = dict(mu=part["friction"], restitution=0.0, pose=visuals[0]["pose"])
    if "box" in part:
        collision.append(dict(**cfg, box=list(part["box"])))
    else:
        for i, h in enumerate(pieces):
            arrays[f"v{i}"] = np.asarray(h.vertices, "f")
            arrays[f"f{i}"] = np.asarray(h.faces, "i")
            collision.append(dict(**cfg, vertices=f"v{i}", faces=f"f{i}"))
    if not all(np.isfinite(x).all() for x in arrays.values()):
        raise ValueError(f"Nonfinite mesh {name}")
    np.savez(folder / (name + ".npz"), **arrays)
    mass = part["mass"]
    inertial = mesh if mesh.is_volume else mesh.convex_hull
    return dict(
        mass=mass,
        com=inertial.center_mass.tolist(),
        inertia=(inertial.moment_inertia * (mass / inertial.mass)).tolist(),
        pose=position(part),
        visual=visuals,
        collision=collision,
        fixed=part["fixed"],
    )


def position(part):
    if part["kind"] != "mesh":
        return (np.asarray(part["nodes"], float) + [0.0, 0.0, TABLE_Z]).tolist()
    q = np.asarray(part["xyzw"], float)
    if q.shape != (4,) or not np.isclose(np.linalg.norm(q), 1.0) or np.shape(part["xyz"]) != (3,):
        raise ValueError("Expected xyz and a unit xyzw quaternion")
    return [*(np.asarray(part["xyz"]) + [0.0, 0.0, TABLE_Z]), *q]


def asset_id(part):
    """Allow poses and camera changes without silently ignoring new materials or meshes."""

    def encode(x):
        if isinstance(x, np.ndarray):
            return [str(x.dtype), x.shape, sha256(x.tobytes()).hexdigest()]
        if isinstance(x, np.generic):
            return x.item()
        if hasattr(x, "vertices") and hasattr(x, "faces"):
            tex = getattr(getattr(x.visual, "material", None), "image", None)
            return [
                x.vertices,
                x.faces,
                x.vertex_normals,
                getattr(x.visual, "uv", None),
                None if tex is None else np.asarray(tex.convert("RGB")),
            ]
        raise TypeError(f"Unsupported asset field: {type(x)}")

    fields = {k: v for k, v in part.items() if k not in ("xyz", "xyzw", "nodes")}
    return json.dumps(fields, sort_keys=True, allow_nan=False, default=encode)


def compile_scene(folder, station, scenes):
    folder = Path(folder)
    folder.mkdir()
    data = json.loads((ASSETS / "scene.json").read_text())
    include = resolve(station).assets(data)
    for f in ASSETS.iterdir():
        if include(f):
            (folder / f.name).symlink_to(f.resolve())
    first = scenes["initial"]
    data.update(solver_substeps=first.solver_substeps)
    if type(first.solver_substeps) is not int or first.solver_substeps not in (1, 2, 4):
        raise ValueError("Expected 1, 2 or 4 internal solver substeps")
    assets = {k: asset_id(v) for k, v in first.objects.items()}
    for name, part in first.objects.items():
        if name in data["bodies"] or (folder / (name + ".npz")).exists():
            raise ValueError(f"Reserved station asset {name}")
        kind = part["kind"]
        if kind == "mesh":
            data["bodies"][name] = body(folder, name, part)
            if "light" in part:
                data.setdefault("lights", {})[name] = part["light"]
        elif kind == "cord":
            data.setdefault("cord", {})[name] = {k: v for k, v in part.items() if k not in ("kind", "nodes")}
        elif kind == "cloth":
            data.setdefault("cloth", {})[name] = material(dict(part, start=part["nodes"], goal=part["nodes"]))
        else:
            raise ValueError(f"Unsupported object kind {kind}")
    layouts = {}
    for label, scene in scenes.items():
        if scene.objects.keys() != first.objects.keys() or scene.solver_substeps != first.solver_substeps:
            raise ValueError(f"{label}: the same assets must occur in each layout")
        layout = {}
        for name, base in first.objects.items():
            part = scene.objects[name]
            if label != "initial" and assets[name] != asset_id(part):
                raise ValueError(f"{label}: changed asset {name}")
            if base.get("fixed"):
                if position(base) != position(part):
                    raise ValueError(f"{label}: fixed asset moved")
                continue
            layout[name] = position(part)
            if part["kind"] == "cloth":
                material(dict(base, start=base["nodes"], goal=part["nodes"]))
        if label == "initial":
            data["start"] = layout
        check_cords(data, layout)
        layouts[label] = layout
    (folder / "scene.json").write_text(json.dumps(data, allow_nan=False))
    return layouts


def renderer(folder, station):
    from gib.stations.rtx import Sensors

    embodiment = resolve(station)
    return Sensors(embodiment.visual_world(folder), embodiment)
