"""Ten river stones on the bare worktop. Geometry comes from stones.py, poses from layout.py."""

from functools import lru_cache

import layout as g
import numpy as np
import stones as st
import trimesh
from PIL import Image
from scipy.spatial import ConvexHull

from gib.sdk import Camera, Scene

# base colour, vein colour, vein direction, vein offset, speckle strength
LOOK = {
    "base_l": ((0.40, 0.41, 0.42), (0.80, 0.78, 0.74), (0.35, 0.5, 0.8), 6.0, 0.10),
    "neck_l": ((0.56, 0.44, 0.35), (0.36, 0.25, 0.19), (0.25, 0.1, 0.95), 5.0, 0.12),
    "slab_l": ((0.45, 0.30, 0.27), (0.80, 0.72, 0.66), (0.9, -0.42, 0.1), 22.0, 0.07),
    "weight_l": ((0.24, 0.30, 0.24), (0.72, 0.76, 0.62), (0.7, -0.55, 0.45), 3.0, 0.08),
    "base_r": ((0.47, 0.44, 0.39), (0.27, 0.25, 0.23), (0.35, -0.5, 0.8), 6.0, 0.10),
    "neck_r": ((0.40, 0.44, 0.36), (0.74, 0.74, 0.62), (0.25, -0.1, 0.95), 5.0, 0.12),
    "slab_r": ((0.30, 0.35, 0.36), (0.72, 0.74, 0.70), (0.9, 0.42, 0.1), 22.0, 0.07),
    "weight_r": ((0.17, 0.18, 0.20), (0.75, 0.73, 0.70), (0.7, 0.55, 0.45), 3.0, 0.08),
    "span": ((0.62, 0.58, 0.50), (0.42, 0.30, 0.22), (0.8, 0.55, 0.2), 4.0, 0.13),
    "cap": ((0.60, 0.33, 0.25), (0.85, 0.74, 0.66), (0.3, 0.9, 0.3), 3.0, 0.10),
}


def field(points, seed, scale, waves=40):
    """Smooth solid noise with unit variance, a sum of random plane waves."""
    rng = np.random.default_rng(seed)
    k = rng.normal(size=(waves, 3)) * 2 * np.pi / scale / np.sqrt(3)
    out = np.zeros(points.shape[:-1])
    for w, p in zip(k, rng.uniform(0, 2 * np.pi, waves)):
        out += np.cos(points @ w + p)
    return out * np.sqrt(2 / waves)


def skin(name, d):
    """The contact hull with its creases rubbed round. It never leaves the hull."""
    eq = np.unique(ConvexHull(st.hull(name)).equations.round(9), axis=0)
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    a = np.maximum(d @ (eq[:, :3] / -eq[:, 3:]).T, 0)
    top = a.max(-1, keepdims=True)
    return d / (top * ((a / top) ** 60).sum(-1, keepdims=True) ** (1 / 60))


@lru_cache(maxsize=None)
def stone(name):
    n_lon, n_lat = 96, 64
    p = skin(name, st.sphere_grid(n_lon, n_lat))
    i, j = np.meshgrid(np.arange(n_lat), np.arange(n_lon), indexing="ij")
    k = lambda a, b: a * (n_lon + 1) + b
    quads = np.stack([k(i, j), k(i + 1, j), k(i + 1, j + 1), k(i, j + 1)], -1).reshape(-1, 4)
    faces = np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    v = p.reshape(-1, 3)
    tri = v[faces]
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    faces = faces[area > 1e-9]
    normal = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)).reshape(-1, 3)
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    radial = v / np.linalg.norm(v, axis=1, keepdims=True)
    normal = np.where(length > 1e-9, normal / np.maximum(length, 1e-9), radial)
    # Share normals across the seam and at the poles.
    grid = normal.reshape(n_lat + 1, n_lon + 1, 3)
    grid[:, 0] = grid[:, -1] = (grid[:, 0] + grid[:, -1]) / 2
    grid[0], grid[-1] = [0, 0, 1], [0, 0, -1]
    grid /= np.linalg.norm(grid, axis=-1, keepdims=True)
    grid *= np.sign((grid * radial.reshape(grid.shape)).sum(-1, keepdims=True))

    w, h = 768, 512
    q = skin(name, st.sphere_grid(w - 1, h - 1))
    base, vein, axis, off, speck = LOOK[name]
    seed = 100 * (st.NAMES.index(name) + 1)
    axis = np.array(axis) / np.linalg.norm(axis)
    tone = 1 + 0.07 * field(q, seed, 38) + 0.05 * field(q, seed + 1, 9)
    grain = field(q, seed + 2, 1.6, 60)
    tone += speck * np.clip(np.abs(grain) - 1.2, 0, 1.2) * np.sign(grain)
    s = q @ axis - off + 1.6 * field(q, seed + 3, 24)
    width = 1.5 + 0.7 * field(q, seed + 4, 30)
    line = np.exp(-((s / np.maximum(width, 0.5)) ** 2)) + 0.5 * np.exp(-(((s + 6.5) / 0.6) ** 2))
    line = np.clip(line, 0, 1)[..., None] * 0.85
    rgb = np.array(base) * tone[..., None] * (1 - line) + np.array(vein) * (0.9 + 0.1 * tone[..., None]) * line
    image = Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8))
    u, t = np.meshgrid(np.linspace(0, 1, n_lon + 1), np.linspace(1, 0, n_lat + 1))
    uv = np.column_stack([(u * (w - 1) + 0.5).ravel() / w, (t * (h - 1) + 0.5).ravel() / h])
    mesh = trimesh.Trimesh(v / 1000, faces, vertex_normals=grid.reshape(-1, 3), process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, image=image)
    return mesh


# Low and close, from the front edge of the table: both necks, the undersides and the gap under the span are in view.
CLOSE = dict(eye=(0.05, -0.50, 0.20), target=(0.0, -0.045, 0.07), fx=1250, fy=1250)


def setup(label: str) -> Scene:
    s = Scene(camera=Camera(**CLOSE) if label == "bridge_close" else None)
    for name, (p, r) in (g.opening() if label == "initial" else g.bridge()).items():
        solid = trimesh.convex.convex_hull(st.hull(name) / 1000)
        s.mesh(
            name, stone(name), xyz=np.asarray(p) / 1000, xyzw=r.as_quat(), mass=st.inertia(name)[0],
            friction=0.7, hulls=[solid], color=(1, 1, 1), roughness=0.62,
        )
    return s
