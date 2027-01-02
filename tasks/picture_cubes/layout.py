"""Shared dimensions in millimetres. Cube k belongs in slot k, counted from the top left of the picture.

In the frame of its cube the target tile is on the -y face with its top edge towards +z, so every cube of
the finished wall has the identity orientation.
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

SIDE, CHAMFER = 45.0, 1.6
GAP = 0.6
WALL = np.array([0.0, 15.0])
FACES = {"-y": ((0, -1, 0), (0, 0, 1)), "+y": ((0, 1, 0), (0, 0, 1)), "+x": ((1, 0, 0), (0, 0, 1)),
         "-x": ((-1, 0, 0), (0, 0, 1)), "+z": ((0, 0, 1), (0, 1, 0)), "-z": ((0, 0, -1), (0, 1, 0))}


def slot(k):
    row, col = divmod(k, 3)
    return np.array([WALL[0] + (col - 1) * (SIDE + GAP), WALL[1], SIDE * (2.5 - row)])


def rolled(name):
    """Orientation of a cube that was tipped away from its place in the picture."""
    return {
        "right": R.from_euler("y", 90, degrees=True),  # the target tile lies on its right side
        "left": R.from_euler("y", -90, degrees=True),
        "under": R.from_euler("x", 90, degrees=True),  # the target tile faces the table
        "above": R.from_euler("x", -90, degrees=True),
        "over": R.from_euler("x", 180, degrees=True),  # upside down with the target tile at the back
    }[name]


# Position, yaw and tip of every loose cube.
START = [
    ((-325.0, 40.0), 12.0, "over"),
    ((-190.0, 140.0), 160.0, "left"),
    ((325.0, 40.0), -12.0, "over"),
    ((-155.0, -100.0), 40.0, "over"),
    ((180.0, 135.0), -25.0, "right"),
    ((170.0, -95.0), 110.0, "above"),
    ((-315.0, 145.0), 70.0, "under"),
    ((-310.0, -80.0), 200.0, "right"),
    ((315.0, 145.0), -70.0, "under"),
]


def start_pose(k):
    (x, y), yaw, tip = START[k]
    return np.array([x, y, SIDE / 2]), R.from_euler("z", yaw, degrees=True) * rolled(tip)


def goal_pose(k):
    return slot(k), R.identity()
