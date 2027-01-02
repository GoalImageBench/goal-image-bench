"""Ten procedural river stones. Millimetres, each in the frame it has in the finished bridge (z up).

A stone is the unit ball of a convex gauge: a lopsided superellipsoid combined in a p-norm with worn
half-spaces. The p-norm keeps the body strictly convex and rounds the edges between the flats.
"""

from functools import lru_cache

import numpy as np
from scipy.spatial import ConvexHull

# axes: +x, -x, +y, -y, +z, -z semi-axes. facets: name -> (azimuth, elevation, distance), degrees and mm.
SHAPES = {
    "base": dict(
        axes=(60, 66, 44, 42, 30, 30), q=2.6, p=16, rho=2.70,
        facets=dict(down=(0, -90, 17), up=(70, 86, 19), a=(95, 6, 37), b=(262, 4, 36), c=(18, 18, 50), d=(160, 22, 53), e=(215, 8, 50)),
    ),
    "neck": dict(
        axes=(27, 30, 26, 25, 40, 40), q=2.7, p=18, rho=2.65,
        facets=dict(down=(0, -90, 24), up=(250, 86, 20), a=(90, 4, 20), b=(270, 2, 19.5), rest=(180, -13, 23), c=(20, 30, 23), d=(325, -20, 26), e=(312, 45, 27.5), f=(130, 48, 27)),
    ),
    "slab": dict(
        axes=(84, 78, 31, 33, 13, 13), q=2.8, p=16, rho=2.72,
        facets=dict(down=(0, -90, 7.5), up=(30, 89, 7.5), a=(88, 2, 25), b=(271, -2, 25.5), c=(28, 8, 62), d=(200, 10, 66), e=(330, -6, 64)),
    ),
    "weight": dict(
        axes=(36, 33, 30, 33, 31, 31), q=2.6, p=16, rho=3.00,
        facets=dict(down=(0, -90, 21), up=(140, 85, 23), a=(92, -3, 25), b=(268, 5, 24.5), rest=(0, -14, 28), c=(205, 25, 30), d=(150, -22, 30)),
    ),
    "span": dict(
        axes=(58, 54, 21, 22, 15, 15), q=2.8, p=16, rho=2.66,
        facets=dict(down=(0, -90, 10), up=(200, 88, 11), a=(92, 2, 17.5), b=(268, -1, 17), c=(12, 20, 51), d=(170, 14, 49)),
    ),
    "cap": dict(
        axes=(21, 25, 18, 17, 15, 15), q=2.4, p=14, rho=2.60,
        facets=dict(down=(0, -90, 9.5), a=(95, 5, 14.5), b=(272, 0, 14), c=(200, 35, 17), up=(60, 72, 13)),
    ),
}


def mirror(shape, **facets):
    a, b, *rest = shape["axes"]
    turned = {k: ((180 - az) % 360, el, h) for k, (az, el, h) in shape["facets"].items()}
    return shape | dict(axes=(b, a, *rest), facets=turned | facets)


# The right base and neck and the left slab and counterweight are mirror images of their partners.
# _l is the left half of the bridge and _r the right half.
SPEC = {
    "base_l": SHAPES["base"], "neck_l": SHAPES["neck"], "slab_l": mirror(SHAPES["slab"]), "weight_l": mirror(SHAPES["weight"], rest=(180, -15, 28)),
    "base_r": mirror(SHAPES["base"]), "neck_r": mirror(SHAPES["neck"]), "slab_r": SHAPES["slab"], "weight_r": SHAPES["weight"],
    "span": SHAPES["span"], "cap": SHAPES["cap"],
}
NAMES = tuple(SPEC)


def normal(az, el):
    a, e = np.deg2rad([az, el])
    return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


def gauge(name, d):
    s = SPEC[name]
    ax = np.array(s["axes"], float).reshape(3, 2)
    t = np.where(d >= 0, d / ax[:, 0], -d / ax[:, 1])
    g = [(t ** s["q"]).sum(-1) ** (1 / s["q"])]
    for az, el, h in s["facets"].values():
        g.append(np.maximum(d @ normal(az, el) / h, 0))
    return (np.stack(g, -1) ** s["p"]).sum(-1) ** (1 / s["p"])


def surface(name, d):
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    return d / gauge(name, d)[..., None]


def sphere_grid(n_lon, n_lat):
    u = np.linspace(0, 2 * np.pi, n_lon + 1)
    v = np.linspace(0, np.pi, n_lat + 1)
    return np.stack([np.outer(np.sin(v), np.cos(u)), np.outer(np.sin(v), np.sin(u)), np.outer(np.cos(v), np.ones_like(u))], -1)


WORN = ("down", "up", "a", "b", "rest")  # flats that carry load or meet the jaws
SKIN = 0.35  # mm, the worn plane replaces the last bit of curvature


def basis(n):
    u = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
    u = u / np.linalg.norm(u)
    return u, np.cross(n, u)


def worn(name, pts):
    """Press points within SKIN of a worn plane onto it."""
    for k in WORN:
        if k in SPEC[name]["facets"]:
            n, h = facet(name, k)
            gap = h - pts @ n
            pts = pts + np.where(gap < SKIN, gap, 0)[..., None] * n
    return pts


@lru_cache(maxsize=None)
def hull(name, limit=62):
    """Contact hull. Each worn flat keeps its outline, the rest of the budget follows the curvature."""
    pts = worn(name, surface(name, sphere_grid(144, 96).reshape(-1, 3)))
    idx = set()
    for k in WORN:
        if k in SPEC[name]["facets"]:
            n, h = facet(name, k)
            on = np.flatnonzero(h - pts @ n < 1e-6)
            # Few corners below and more above: with many on both sides the stones creep slowly in the contact solver.
            q = pts[on] @ np.stack(basis(n), 1)
            q = (q - (q.max(0) + q.min(0)) / 2) / np.ptp(q, axis=0)
            count = dict(down=4, up=8).get(k, 4)
            t = (np.arange(count) + 0.5) * 2 * np.pi / count
            corners = set(on[(q @ np.stack([np.cos(t), np.sin(t)])).argmax(0)].tolist())
            idx |= corners
            # Every other point of the flat drops a little, so that only the corners carry load.
            pts[[i for i in on if i not in corners]] -= 0.3 * n
    while len(idx) < limit:
        h = ConvexHull(pts[sorted(idx)])
        out = (pts @ h.equations[:, :3].T + h.equations[:, 3]).max(1)
        if out.max() < 0.15:
            break
        idx.add(int(out.argmax()))
    v = pts[sorted(idx)]
    return v[ConvexHull(v).vertices]


@lru_cache(maxsize=None)
def inertia(name):
    """Mass in kg and centre of mass in mm of the contact hull."""
    v = hull(name)
    h = ConvexHull(v)
    c = v.mean(0)
    tri = v[h.simplices] - c
    vol = np.abs(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2]))) / 6
    com = c + (vol[:, None] * tri.sum(1) / 4).sum(0) / vol.sum()
    return vol.sum() * 1e-6 * SPEC[name]["rho"], com


def facet(name, key):
    az, el, h = SPEC[name]["facets"][key]
    return normal(az, el), h


def patch(name, key):
    """Hull vertices that lie on one worn flat."""
    n, h = facet(name, key)
    v = hull(name)
    return v[h - v @ n < 1e-6]
