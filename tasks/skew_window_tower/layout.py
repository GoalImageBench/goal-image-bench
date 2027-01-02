"""Dimensions in mm, headings in degrees. Positions are object centres."""

from math import atan2, cos, degrees, radians, sin

# Steps below define target geometry, not mandatory execution order.
GOAL = {
    "sand_a": (-56, -59, 20, 9),
    "clay": (61, -40, 20, 9),
    "jade": (-44, 54, 20, -8),
    "sand_b": (53, 40, 20, -8),
    "ocean": (2.5, -49.5, 60, degrees(atan2(19, 117))),
    "ochre": (4.5, 47, 60, degrees(atan2(-14, 97))),
    "pine": (-47, -4, 100, -83),
    "coral": (47, 3, 100, -96),
    "cream_a": (-51, 28, 140, 7),
    "cream_b": (44, -24, 140, -6),
    "indigo": (-3.5, 2, 180, degrees(atan2(-52, 95))),
}
# x/y offsets move the whole sculpture to a convenient part of the table.
GOAL = {name: (x - 30, y + 45, z, a) for name, (x, y, z, a) in GOAL.items()}
STOCK = {
    "sand_a": (-130, 145, 20, -68),
    "clay": (55, 169, 20, -10),
    "jade": (-30, 169, 20, -21),
    "sand_b": (-69, -106, 20, 0),
    "ocean": (-240, 9, 20, 0),
    "ochre": (175, 91, 20, 0),
    "pine": (-240, 100, 20, 0),
    "coral": (175, 2, 20, 0),
    "cream_a": (-285, 175, 20, 0),
    "cream_b": (175, -92, 20, 0),
    "indigo": (-240, -78, 20, 0),
}
RGB = {
    "sand": "e4b476",
    "clay": "d4754c",
    "jade": "46bcae",
    "ocean": "469be2",
    "ochre": "f8c447",
    "pine": "2baf7c",
    "coral": "ec6551",
    "cream": "ffebc4",
    "indigo": "776ad4",
}
BEARINGS = {
    "ocean": ("sand_a", "clay"),
    "ochre": ("jade", "sand_b"),
    "pine": ("ocean", "ochre"),
    "coral": ("ocean", "ochre"),
    "cream_a": ("pine",),
    "cream_b": ("coral",),
    "indigo": ("cream_a", "cream_b"),
}
BASE = tuple(list(GOAL)[:4])
BEAMS = {"ocean", "ochre", "pine", "coral", "indigo"}


def size(name):
    return (160 if name in BEAMS else 40, 40, 40)


def pose(row):
    x, y, z, a = row
    return [x / 1000, y / 1000, z / 1000, 0, 0, sin(radians(a / 2)), cos(radians(a / 2))]
