"""Procedural stained beech with a 0.8 mm bevel. All lengths here are in mm."""

from itertools import product

import numpy as np
import trimesh
from PIL import Image

BEVEL = 0.8


def woodgrain(paint, length):
    # Growth rings bend slowly along the stock. All blocks share the same
    # finish and have no identifying marks, lettering or alignment guides.
    rng = np.random.default_rng(46)
    y, x = np.mgrid[:128, : int(length * 3.2)] / 3.2
    band = y + 0.55 * np.sin(0.09 * x + 0.13 * y) + 0.3 * np.sin(0.21 * y + x * 0.038)
    t = band * 2.3 + 0.8 * np.sin(band * 0.6)
    rings = np.clip(np.cos(t), 0, 1) ** 5
    fibres = rng.normal(0, 0.018, y.shape)
    shade = 1 - 0.075 * rings + 0.023 * np.sin(t * 1.85) + fibres
    paint = np.frombuffer(bytes.fromhex(paint), dtype=np.uint8)
    return Image.fromarray(np.clip(shade[..., None] * paint, 0, 255).astype(np.uint8))


def block(size, paint):
    half = np.array(size) / 2
    vertices = []
    for sign in product((-1, 1), repeat=3):
        for axis in range(3):
            offset = half - BEVEL
            offset[axis] = half[axis]
            vertices.append(sign * offset)
    solid = trimesh.convex.convex_hull(np.asarray(vertices) / 1000)
    # Split each triangle's corners so adjacent plane normals stay sharp.
    points = solid.triangles.reshape(-1, 3)
    normals = np.repeat(solid.face_normals, 3, axis=0)
    leading = np.argmax(np.abs(normals), axis=1)
    rel = points * 1000 / size
    u = np.where(leading == 0, rel[:, 1] * size[1] / size[0], rel[:, 0])
    v = np.where(leading == 2, rel[:, 1], rel[:, 2])
    uv = (0.5 + np.column_stack((u, v))).clip(0.004, 0.996)
    faces = np.arange(len(points)).reshape(-1, 3)
    mesh = trimesh.Trimesh(points, faces, vertex_normals=normals, process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, image=woodgrain(paint, size[0]))
    return mesh, solid
