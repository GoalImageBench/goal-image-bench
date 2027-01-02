"""Open-loop pick and place using public Cartesian and gripper commands."""

from layout import GOAL, STOCK


def travel(*points):
    return dict(tool="move_xyzyaw", points=list(points))


def jaw(mm):
    return dict(tool="gripper", width=mm / 1000)


def vertical_path(x, y, angle):
    def at(height):
        return [x / 1000, y / 1000, height / 1000, angle]

    return at


def actions():
    # Establish a known vertical tool orientation using an absolute quaternion.
    yield dict(tool="move_l", points=[[0.065, 0.12, 0.30, 0.0, 1.0, 0.0, 0.0]])
    yield jaw(54)
    for name, (x, y, z, a) in GOAL.items():
        sx, sy, _, b = STOCK[name]
        if name == "coral":
            a += 180  # symmetric beam
        h = max(145, z + 108)

        pick = vertical_path(sx, sy, b)
        place = vertical_path(x, y, a)
        yield travel(pick(h), pick(65), pick(27))
        yield jaw(32)
        yield travel(pick(h), place(h), place(z + 35), place(z + 7.6))
        yield jaw(54)
        yield travel(place(h))
    yield travel([0.065, 0.12, 0.31, 0])
