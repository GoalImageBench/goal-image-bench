"""Twelve lacquered and two ivory chopsticks, four upturned tea cups, a bowl and a small cup. Dimensions in millimetres."""

import layout as g
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter

from gib.sdk import Camera, Scene

LACQUER = [
    (0.56, 0.035, 0.025),  # lowest storey: red, green, black, blue
    (0.03, 0.27, 0.15),
    (0.025, 0.024, 0.03),
    (0.04, 0.16, 0.50),
    (0.95, 0.52, 0.03),  # middle storey: orange, pink, turquoise, lime
    (0.92, 0.42, 0.62),
    (0.05, 0.46, 0.50),
    (0.48, 0.62, 0.05),
    (0.86, 0.87, 0.88),  # top storey: white, violet, yellow, grey
    (0.27, 0.07, 0.52),
    (0.98, 0.84, 0.08),
    (0.36, 0.38, 0.40),
]
GOLD = (0.83, 0.58, 0.22)


def lathe(profile, n=96):
    return trimesh.creation.revolve(np.array(profile, float), sections=n).apply_scale(0.001)


def bevel_bar(x0, x1, w, c):
    """A square bar along x with small chamfers on every edge."""
    h = w / 2
    ring = [(h, h - c), (h - c, h), (c - h, h), (-h, h - c), (-h, c - h), (c - h, -h), (h - c, -h), (h, c - h)]
    pts = [(x, y, z) for x in (x0 + c, x1 - c) for y, z in ring]
    pts += [(x, y * (1 - c / h), z * (1 - c / h)) for x in (x0, x1) for y, z in ring]
    return trimesh.convex.convex_hull(np.array(pts))


def flat(mesh):
    """Separate the faces so that every chamfer keeps its own normal."""
    return trimesh.Trimesh(
        mesh.triangles.reshape(-1, 3),
        np.arange(len(mesh.faces) * 3).reshape(-1, 3),
        vertex_normals=np.repeat(mesh.face_normals, 3, axis=0),
        process=False,
    )


def glaze(seed, base, speck, amount):
    """Speckled stoneware glaze, wrapped once around the axis."""
    rng = np.random.default_rng(seed)
    cloud = gaussian_filter(rng.normal(size=(384, 768)), (18, 30), mode="wrap")
    cloud /= cloud.std()
    dots = gaussian_filter((rng.random((384, 768)) > 0.9965).astype(float), 0.9, mode="wrap") * 5
    rgb = np.array(base)[None, None] * (1 + 0.022 * cloud[..., None])
    k = np.clip(dots, 0, 1)[..., None] * amount
    return Image.fromarray(np.clip((rgb * (1 - k) + np.array(speck) * k) * 255, 0, 255).astype(np.uint8))


def wrap(mesh, image, height):
    v = mesh.triangles.reshape(-1, 3)
    n = mesh.vertex_normals[mesh.faces].reshape(-1, 3)
    a = np.arctan2(v[:, 1], v[:, 0]) / (2 * np.pi) % 1.0
    tri = a.reshape(-1, 3)
    tri[(tri.max(1) - tri.min(1) > 0.5)[:, None] & (tri < 0.5)] += 1
    uv = np.column_stack([tri.ravel(), np.hypot(v[:, 0], v[:, 1]) * 3 + v[:, 2] / height * 0.6])
    out = trimesh.Trimesh(v, np.arange(len(v)).reshape(-1, 3), vertex_normals=n, process=False)
    out.visual = trimesh.visual.TextureVisuals(uv=uv, image=image)
    return out


def rounded(points, r, n=5):
    """Fillet the interior corners of an (r, z) profile."""
    p = np.array(points, float)
    out = [p[0]]
    for a, b, c in zip(p[:-2], p[1:-1], p[2:]):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        s = min(r, 0.45 * np.linalg.norm(a - b), 0.45 * np.linalg.norm(c - b))
        for t in np.linspace(0, 1, n):
            out.append((1 - t) ** 2 * (b + u * s) + 2 * t * (1 - t) * b + t**2 * (b + v * s))
    return [*out, p[-1]]


def placed(label, name):
    """Pose keywords for a body: the start pose, or the recorded rest pose in a goal."""
    if label == "initial":
        xyz, q = g.opening()[name]
        return dict(xyz=np.array(xyz) / 1000, xyzw=q.as_quat())
    v = np.array(g.REST[label][name])
    return dict(xyz=v[:3] / 1000, xyzw=v[3:])


def cups(s, label):
    # The cups stand mouth down. The closed foot is the flat top that carries a chopstick.
    top, bot, h = g.CUP_TOP, g.CUP_BOT, g.CUP_H
    side = [(0, 0), (bot, 0), (bot, 3), (top + 1.2, h - 9), (top, h - 7), (top, h), (0, h)]
    solid = trimesh.convex.convex_hull(lathe([(0, 0), (bot, 0), (bot, 3), (top, h), (0, h)], 40).vertices)
    look = lathe(rounded(side, 1.2))
    for i in range(g.N):
        s.mesh(
            f"cup{i}", wrap(look, glaze(20 + i, (0.70, 0.76, 0.71), (0.30, 0.27, 0.20), 0.8), h / 1000),
            **placed(label, f"cup{i}"), mass=0.18, friction=0.6, hulls=[solid], color=(1, 1, 1), roughness=0.22,
        )


def chopsticks(s, label):
    for i in range(g.N * g.STOREYS):
        bar = bevel_bar(-g.L / 2, g.L / 2, g.W, 0.7)
        name = f"stick{i}"
        s.mesh(
            name, flat(bar).apply_scale(0.001), **placed(label, name), mass=0.011,
            friction=0.6, hulls=[bar.copy().apply_scale(0.001)], color=LACQUER[i], roughness=0.24,
        )
        rings = [bevel_bar(g.L / 2 - x - w, g.L / 2 - x, g.W + 0.3, 0.75) for x, w in ((4, 14), (21, 3), (27, 3))]
        s.visual(name, trimesh.util.concatenate([flat(m) for m in rings]).apply_scale(0.001), color=GOLD, roughness=0.3, metallic=0.9)

    for k in range(2):
        s.mesh(
            f"pair{k}", flat(bar).apply_scale(0.001), **placed(label, f"pair{k}"), mass=0.011,
            friction=0.6, hulls=[bar.copy().apply_scale(0.001)], color=(0.80, 0.70, 0.50), roughness=0.4,
        )


def bowl(s, label):
    outer = [(0, 0), (36, 0), (36, 5), (38.8, 14), (40, 36), (37.4, 36), (36.0, 16), (32, 8), (0, 7)]
    foot = lathe([(0, 0), (36, 0), (36, 5), (36.9, 8), (0, 8)], 40)
    hulls = [trimesh.convex.convex_hull(foot.vertices)]
    for k in range(14):
        a = np.linspace(k, k + 1, 3) * 2 * np.pi / 14
        ring = ((36, 5), (32, 8), (38.8, 14), (36.0, 16), (40, 36), (37.4, 36))
        hulls.append(trimesh.convex.convex_hull(np.array([(r * np.cos(t), r * np.sin(t), z) for t in a for r, z in ring]) / 1000))
    s.mesh(
        "bowl", wrap(lathe(rounded(outer, 1.1)), glaze(7, (0.83, 0.79, 0.69), (0.33, 0.20, 0.10), 0.9), 0.036),
        **placed(label, "bowl"), mass=0.12, friction=0.6, hulls=hulls, color=(1, 1, 1), roughness=0.25,
    )


def sake(s, label):
    """A small straight cup. It stays closed below its rim in the collision model, since nothing goes into it."""
    r, h = g.SAKE_R, g.SAKE_H
    outer = [(0, 0), (r - 2, 0), (r - 2, 3), (r, 6), (r + 2, h), (r - 0.5, h), (r - 2.5, 8), (0, 6)]
    solid = trimesh.convex.convex_hull(lathe([(0, 0), (r - 2, 0), (r - 2, 3), (r, 6), (r + 2, h), (0, h)], 40).vertices)
    s.mesh(
        "sake", wrap(lathe(rounded(outer, 1.0)), glaze(9, (0.10, 0.17, 0.30), (0.55, 0.60, 0.62), 0.7), h / 1000),
        **placed(label, "sake"), mass=0.06, friction=0.6, hulls=[solid], color=(1, 1, 1), roughness=0.2,
    )


def setup(label: str) -> Scene:
    c = g.CENTER / 1000
    # The bowl hides crossings, so the first goal shows the three storeys from above before the bowl goes on.
    views = {"woven": Camera((c[0] + 0.033, c[1] - 0.189, 0.60), (c[0], c[1] - 0.005, 0.07), fx=960, fy=960)}
    s = Scene(camera=views.get(label))
    cups(s, label)
    chopsticks(s, label)
    bowl(s, label)
    sake(s, label)
    return s
