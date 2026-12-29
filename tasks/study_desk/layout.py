import bindings
import bookends
from scipy.spatial.transform import Rotation

BOOKS = ("compilers", "mockingjay", "three_body", "workbook", "journal", "algorithms")
SIZE = [bindings.SIZE[k] for k in BOOKS]
SPINES = 110
WALL = 190
LEFT, RIGHT = 213.3, 386.7
EAST = 495


# Centres, yaw and height of the lower face, in mm and degrees.
STACK = {
    "mockingjay": (22, 238, -5, 0),
    "three_body": (-42, 240, 9, 28),
    "algorithms": (10, 190, 0, 48),
    "journal": (423, -49, -5, 0),
    "workbook": (355, -38, 7, 35),
    "compilers": (365, -100, 0, 36.6),
}


def shelf(scene, initial):
    pos = LEFT + 0.4
    for i, (name, (w, d, h)) in enumerate(zip(BOOKS, SIZE)):
        if initial:
            x, y, yaw, base = STACK[name]
            z = base + w / 2
            rotation = Rotation.from_euler("ZY", [yaw, 90 if name == "journal" else -90], degrees=True)
        else:
            x, y = pos + w / 2, SPINES + d / 2
            z = h / 2 + (bookends.FOOT if i not in (2, 3) else 0)
            rotation = Rotation.identity()
        pos += w
        bindings.add(scene, name, [x, y, z], rotation)
    bookends.add(scene, "west", [LEFT, WALL, 0], Rotation.identity())
    point = [EAST, WALL + 6, 0] if initial else [RIGHT, WALL, 0]
    bookends.add(scene, "east", point, Rotation.identity())
