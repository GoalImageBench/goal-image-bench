"""Silver 14-inch notebook. Local dimensions in mm, hinge along +x."""

from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image
from scipy.spatial.transform import Rotation

BASE = np.array([0, -106, 0])
PIVOT = np.array([0, 104, 10.6])


def box(x, y, z, w, d, h):
    return tr.creation.box([w, d, h]).apply_translation([x, y, z])


def axle(radius, length):
    turn = tr.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])
    return tr.creation.cylinder(radius, length, sections=32, transform=turn)


def mechanism():
    # Rear ledge, four rubber feet, two journal bearings and two pairs of stops.
    deck = [box(0, -5.9, 5.875, 312.6, 209.4, 9.65), box(0, 104.7, 3.85, 302, 11.8, 5.6)]
    lid = [
        box(0, -110.7, 2.775, 312.6, 207.8, 4.25),
        axle(3.1, 281),
        axle(3.65, 262.6),
    ]
    for sign in (-1, 1):
        x = sign * 136
        deck.extend(
            [
                box(sign * 131, -88, 0.525, 15, 15, 1.05),
                box(sign * 131, 87, 0.525, 15, 15, 1.05),
                box(x, 104, 7.025, 9, 9.5, 0.75),
                box(x, 104, 14.525, 9, 9.5, 1.45),
                box(x, 100.025, 10.6, 9, 1.55, 6.4),
                box(x, 107.975, 10.6, 9, 1.55, 6.4),
                box(sign * 114, 94.1, 13.1, 10, 3, 4.8),
                box(sign * 114, 109.91, 10.675, 10, 1.38, 8.05),
            ]
        )
        lid.append(box(sign * 114, -4.45, 2.775, 22, 4.7, 4.25))
    return deck, lid


ASSETS = Path(__file__).parent / "assets"
SILVER = (0.78, 0.79, 0.81)
GRAPHITE = (0.045, 0.047, 0.052)


def surface(data, key):
    v = data[key + "v"]
    mesh = tr.Trimesh(v * 0.001, data[key + "f"], process=False)
    # Flat machined lands meet rolled edges without shading across the plate.
    n = mesh.vertex_normals.copy()
    z = v[:, 2]
    for height, sign in [(z.min(), -1), (z.max(), 1)]:
        at = np.isclose(z, height, atol=1e-5)
        n[at] = (0, 0, sign)
    mesh.vertex_normals = n
    return mesh


def textured(data, key, filename, width, depth, centre, flip=False):
    mesh = surface(data, key)
    x, y, _ = data[key + "v"].T
    if key == "speakers":
        x = x - np.sign(x) * 143
    # UVs are in image order. The lid's inward surface faces local -z.
    uv = np.c_[x / width + 0.5, (y - centre) / depth * (1 if flip else -1) + 0.5]
    with Image.open(ASSETS / filename) as image:
        mesh.visual = tr.visual.TextureVisuals(uv=uv.clip(0.001, 0.999), image=image.convert("RGB"))
    return mesh


def add(scene, label):
    angle = 20 if label == "initial" else 105
    # Opposite bearing faces carry the journal before and after opening.
    seat = np.array([0, 0.08, 0.08]) if label == "initial" else np.array([0, -0.43, 0.15])
    deck, lid = mechanism()
    with np.load(ASSETS / "macbook.npz") as data:
        for name, key, parts, pos, mass, mu, tilt in [
            ("laptop", "deck", deck, BASE, 1.26, 0.88, 0),
            ("screen", "lid", lid, BASE + PIVOT + seat, 0.34, 0.22, -angle),
        ]:
            scene.mesh(
                name,
                surface(data, key),
                xyz=pos / 1000,
                mass=mass,
                xyzw=Rotation.from_euler("x", tilt, degrees=True).as_quat(),
                hulls=[p.apply_scale(0.001) for p in parts],
                friction=mu,
                color=SILVER,
                roughness=0.35,
                metallic=0.67,
            )

        for name, key, color, metal, rough in [
            ("laptop", "sleeves", SILVER, 0.68, 0.27),
            ("laptop", "pads", GRAPHITE, 0.02, 0.52),
            ("laptop", "trackpad", (0.706, 0.718, 0.733), 0.45, 0.46),
            ("screen", "bezel", GRAPHITE, 0.15, 0.23),
            ("screen", "camera", (0.13, 0.14, 0.19), 0.67, 0.21),
            ("screen", "lens", (0.046, 0.094, 0.19), 0.5, 0.11),
        ]:
            scene.visual(name, surface(data, key), color=color, metallic=metal, roughness=rough)
        keys = textured(data, "keys", "ansi.png", 268, 112, 35.5)
        grilles = textured(data, "speakers", "grilles.png", 14.7, 108.4, 35.5)
        lcd = textured(data, "pixel", "sound.jpg", 302.4, 196.4, -111.4, flip=True)
        scene.visual("laptop", keys, roughness=0.54)
        scene.visual("laptop", grilles, color=SILVER, metallic=0.62, roughness=0.39)
        scene.visual("screen", lcd, roughness=0.29)
