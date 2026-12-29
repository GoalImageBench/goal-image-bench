"""A pair of stamped steel T bookends, in mm. Origin is under the upright centre."""

import numpy as np
import trimesh as tr
from scipy.spatial import Delaunay

# DAISO 4550480670003, 70 wide by 86 deep by 94 high. Gauge and details estimated.
FOOT = 0.8
HEIGHT = 94.0
TOE = 67.0
HEEL = 19.0


def arc(u, v, radius, a, b, n=8):
    t = np.linspace(a, b, n + 1) * np.pi / 180
    return np.column_stack((u + radius * np.cos(t), v + radius * np.sin(t)))


def panel(outline, wall):
    # Leave the ends of both legs open where they meet the two quarter bends.
    poly = np.vstack(outline)
    faces = Delaunay(poly).simplices
    u, v = poly[faces].mean(axis=1).T
    if wall:
        keep = (abs(u) >= 17.5) | (v > 53.5 + np.sqrt(np.maximum(0, 17.5**2 - u**2)))
        skins = [np.column_stack((np.full(len(poly), x), poly)) for x in (-FOOT / 2, FOOT / 2)]
    else:
        keep = (u < -1.6) | (abs(v) <= 16)
        skins = [np.column_stack((poly, np.full(len(poly), z))) for z in (0, FOOT)]
    i = np.arange(len(poly))
    j = np.roll(i, -1)
    edges = poly[np.column_stack((i, j))]
    along, across = (1, 0) if wall else (0, 1)
    fold = np.isclose(edges[:, :, along], 2 if wall else -1.6).all(axis=1)
    fold &= (abs(edges[:, :, across]) >= 17.5).all(axis=1)
    i, j = i[~fold], j[~fold]
    k = len(poly)
    tris = np.vstack((faces[keep, ::-1], faces[keep] + k, np.c_[i, j, i + k], np.c_[j, j + k, i + k]))
    return tr.Trimesh(np.vstack(skins), tris, process=False)


def bend(side):
    t = np.linspace(0, np.pi / 2, 9)[:, None]
    r = np.array([2.0, 2.0, 2 - FOOT, 2 - FOOT])
    y = side * np.array([17.5, 35, 35, 17.5])
    xyz = np.stack((-1.6 + r * np.sin(t), np.tile(y, (len(t), 1)), 2 - r * np.cos(t)), axis=2)
    i = np.arange((len(t) - 1) * 4)
    j = i + 1 - 4 * (i % 4 == 3)
    faces = np.vstack((np.c_[i, j, i + 4], np.c_[j, j + 4, i + 4]))
    return tr.Trimesh(xyz.reshape(-1, 3), faces, process=False)


def steel():
    # Broad heel and round tongue lie flat. The opening is a real cutout.
    sole = panel(
        [
            (-1.6, -35),
            (-1.6, -17.5),
            (-1.6, -16),
            arc(TOE - 16, 0, 16, -90, 90, 24),
            (-1.6, 16),
            (-1.6, 17.5),
            (-1.6, 35),
            arc(5 - HEEL, 30, 5, 90, 180),
            arc(5 - HEEL, -30, 5, 180, 270),
        ],
        False,
    )
    upright = panel(
        [
            (-35, 2),
            (-17.5, 2),
            arc(0, 53.5, 17.5, 180, 0, 32),
            (17.5, 2),
            (35, 2),
            arc(30, HEIGHT - 5, 5, 0, 90),
            arc(-30, HEIGHT - 5, 5, 90, 180),
        ],
        True,
    )
    mesh = tr.util.concatenate([sole, upright, bend(-1), bend(1)])
    mesh.merge_vertices()
    mesh.fix_normals()
    if not mesh.is_volume:
        raise ValueError("Open sheet-metal seam")
    # Suppress broad shading gradients from the 0.8 mm cut edges.
    x, _, z = mesh.vertices.T
    wall = z >= 2 - 1e-8
    flat = x <= -1.6 + 1e-8
    flat |= (np.abs(mesh.vertices[:, 1]) <= 16.01) & (z <= FOOT)
    normal = np.column_stack((x + 1.6, np.zeros_like(x), z - 2))
    normal[wall] = np.column_stack((np.sign(x[wall]), np.zeros((wall.sum(), 2))))
    normal[flat] = np.column_stack((np.zeros((flat.sum(), 2)), np.sign(z[flat] - FOOT / 2)))
    inner = ~(flat | wall) & (np.linalg.norm(normal, axis=1) < 1.6)
    normal[inner] *= -1
    mesh.vertex_normals = tr.unitize(tr.unitize(normal) + 0.08 * mesh.vertex_normals)
    return mesh


def collision():
    def extrude(points, wall=False):
        points = np.asarray(points)
        layers = [np.column_stack((points, np.full(len(points), z))) for z in (0, FOOT)]
        verts = np.vstack(layers)
        if wall:
            verts = verts[:, [2, 0, 1]]
            verts[:, 0] -= FOOT / 2
        return tr.convex.convex_hull(verts)

    yield extrude(
        np.vstack(
            [(-1.6, -35), (-1.6, 35), arc(5 - HEEL, 30, 5, 90, 180, 4), arc(5 - HEEL, -30, 5, 180, 270, 4)]
        )
    )
    yield extrude(np.vstack([(-1.6, -16), (-1.6, 16), arc(TOE - 16, 0, 16, -90, 90, 12)]))
    for side in (-1, 1):
        yield bend(side).convex_hull
        leg = np.array([(17.5, 2), (35, 2), (17.5, 71), (35, 71)])
        yield extrude(leg * [side, 1], True)
    # One flat grasping surface over the arch, free of internal collider seams.
    bridge = np.vstack(
        [(-35, 71), (35, 71), arc(30, HEIGHT - 5, 5, 0, 90, 4), arc(-30, HEIGHT - 5, 5, 90, 180, 4)]
    )
    yield extrude(bridge, True)
    rim = arc(0, 53.5, 17.5, 180, 0, 8)
    for (a, b), (c, d) in zip(rim[:-1], rim[1:], strict=True):
        yield extrude([(a, b), (c, d), (a, 71), (c, 71)], True)


def add(scene, name, xyz, rotation):
    # Both parts use the same die. Only their local heading differs.
    sign = {"west": 1, "east": -1}[name]
    transform = np.diag([sign, sign, 1, 1])
    mesh = steel().apply_transform(transform).apply_scale(0.001)
    pieces = [m.apply_transform(transform).apply_scale(0.001) for m in collision()]
    scene.mesh(
        name,
        mesh,
        xyz=np.asarray(xyz) / 1000,
        xyzw=rotation.as_quat(),
        hulls=pieces,
        mass=float(mesh.volume * 7850),
        friction=0.46,
        color=(0.019, 0.022, 0.026),
        metallic=0.16,
        roughness=0.44,
    )
