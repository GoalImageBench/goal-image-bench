"""Nine beech cubes with printed faces, loose on the worktop or built into one picture."""

from itertools import product

import art
import layout as g
import numpy as np
import trimesh
from PIL import Image

from gib.sdk import Scene

MASS = 0.064  # beech at 0.71 g/cm3


def printing():
    """Which tile of which picture sits on every face, and how it is turned."""
    rng = np.random.default_rng(2027)
    others = [i for i in range(6) if i != art.TARGET]
    places = {i: rng.permutation(9) for i in others}
    cubes = []
    for k in range(9):
        faces = {"-y": (art.TARGET, k, 0)}
        for name, i in zip(("+y", "+x", "-x", "+z", "-z"), rng.permutation(others), strict=True):
            faces[name] = (int(i), int(places[i][k]), int(rng.integers(4)))
        cubes.append(faces)
    return cubes


def solid():
    a, b = g.SIDE / 2, g.SIDE / 2 - g.CHAMFER
    signs = np.array(list(product((-1, 1), repeat=3)))
    return trimesh.convex.convex_hull(np.vstack([signs * np.roll((a, b, b), axis) for axis in range(3)]))


def cube(faces):
    """One closed mesh. Six printed faces and the bare chamfers share an atlas."""
    hull = solid()
    tri, normal = hull.triangles, hull.face_normals
    uv = np.empty((len(tri), 3, 2))
    names = list(g.FACES)
    for t, (corner, n) in enumerate(zip(tri, normal, strict=True)):
        k = next((i for i, f in enumerate(names) if np.dot(n, g.FACES[f][0]) > 0.999), 6)
        if k < 6:
            out, up = (np.array(v, float) for v in g.FACES[names[k]])
            right = np.cross(up, out)
            uv[t] = np.column_stack((0.5 + corner @ right / g.SIDE, 0.5 - corner @ up / g.SIDE))
        else:
            uv[t] = 0.5 + np.column_stack((corner @ [1, 0.3, 0], corner @ [0, 0.7, 1])) / g.SIDE / 1.5
        uv[t, :, 0] = (k + uv[t, :, 0].clip(0.004, 0.996)) / 7
    atlas = np.hstack([*(art.label(*faces[f]) for f in names), art.beech()])
    corners = np.arange(len(tri) * 3).reshape(-1, 3)
    normals = np.repeat(normal, 3, axis=0)
    mesh = trimesh.Trimesh(tri.reshape(-1, 3) / 1000, corners, vertex_normals=normals, process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv.reshape(-1, 2), image=Image.fromarray(atlas))
    return mesh


def setup(label: str) -> Scene:
    s = Scene()
    body = solid().apply_scale(0.001)
    for k, faces in enumerate(printing()):
        p, q = g.start_pose(k) if label == "initial" else g.goal_pose(k)
        s.mesh(
            f"cube{k}",
            cube(faces),
            xyz=p / 1000,
            xyzw=q.as_quat(),
            mass=MASS,
            friction=0.5,
            hulls=[body.copy()],
            color=(1, 1, 1),
            roughness=0.45,
        )
    return s
