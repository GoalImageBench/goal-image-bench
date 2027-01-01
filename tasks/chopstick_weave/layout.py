"""Shared dimensions, millimetres. Sticks 0-3 make the lower storey, 4-7 the upper one. Each runs from its banded end
towards the middle. It rests on its seat outside, and inside on the next stick: 0 on 1 on 2 on 3 on 0, and 7 on 6 on 5
on 4 on 7."""

import numpy as np
from scipy.spatial.transform import Rotation as R

N = 4  # cups, and chopsticks in each storey
CENTER = np.array([40.0, -55.0])
W, L = 8.0, 225.0  # square section and length of a chopstick
CUP_H, CUP_TOP, CUP_BOT = 60.0, 23.0, 33.0
# For the lower and the upper storey, along a stick from the foot of the perpendicular:
RIN = 80.0, 20.0  # distance of the axes from the centre. Each stick crosses its neighbours as far from its foot
TIP = -98.0, -50.0  # inner end
SEAT = TIP[0] + L, RIN[0]  # the banded end on a cup, or the crossing with the lower stick
T_CUP = 119.0  # cup centre
FIRST = 165.0  # heading of stick 0, degrees


def frame(i):
    """Direction outwards along stick i, and the side on which it passes the centre. Stick N + i lies across the
    middle of stick i, and the two storeys are mirror images."""
    a = np.deg2rad(FIRST + 360.0 / N * (i % N))
    d = np.array([np.cos(a), np.sin(a)])
    n = np.array([-d[1], d[0]])
    return (d, n) if i < N else (n, d)


def axis_point(i, t):
    d, n = frame(i)
    return CENTER + RIN[i // N] * n + t * d


def cup(i):
    return axis_point(i, T_CUP)


def slope(i):
    return W / (2 * RIN[i // N])


def height(i, t):
    """Axis height of a woven stick. It climbs inwards from its seat."""
    seat = CUP_H + W / 2 if i < N else height(0, RIN[1]) + W
    return seat + slope(i) * (SEAT[i // N] - t)


def stick_pose(i):
    d, _ = frame(i)
    tm = TIP[i // N] + L / 2
    yaw = np.arctan2(d[1], d[0])
    return [*axis_point(i, tm), height(i, tm)], R.from_euler("z", yaw) * R.from_euler("y", np.arctan(slope(i)))


FOOT, RIM = 36.0, 36.0  # radius of the bowl's foot and height of its rim
BOWL_Z = height(N, -np.sqrt(FOOT**2 - (RIN[1] - W / 2) ** 2)) + W / 2  # underside of the bowl on the upper ring
PAIR_YAW, PAIR_GAP = 20.0, 24.0  # the two ivory chopsticks across the bowl
SAKE_R, SAKE_H = 23.0, 40.0
SAKE0 = (196.0, 92.0)

# Start poses: centre and yaw. The +x end of a stick is the banded one.
START = [
    ((60, -280), 175.0),
    ((300, -62), 264.0),
    ((192, 166), -8.0),
    ((-256, -60), 82.0),
    ((350, -48), 97.0),
    ((250, -48), 276.0),
    ((398, -54), 86.0),
    ((-206, -52), 265.0),
]
CUPS0 = [(-20.0, -70.0), (65.0, -105.0), (110.0, 5.0), (-75.0, 25.0)]
PAIR0 = [((-306.0, -48.0), 95.0), ((-352.0, -56.0), 86.0)]
BOWL0 = (-222.0, 120.0)


def start_pose(i):
    (x, y), yaw = START[i]
    return [x, y, W / 2], R.from_euler("z", yaw, degrees=True)


def pair_pose(k):
    y = (k - 0.5) * PAIR_GAP
    r = R.from_euler("z", PAIR_YAW, degrees=True)
    return r.apply([0, y, 0]) + [*CENTER, BOWL_Z + RIM + W / 2], r


def pair_start(k):
    (x, y), yaw = PAIR0[k]
    return [x, y, W / 2], R.from_euler("z", yaw, degrees=True)


def opening():
    poses = {f"pair{k}": pair_start(k) for k in range(2)}
    poses |= {f"stick{i}": start_pose(i) for i in range(2 * N)}
    poses |= {f"cup{i}": ([*CUPS0[i], 0.0], R.identity()) for i in range(N)}
    return poses | {"bowl": ([*BOWL0, 0.0], R.identity()), "sake": ([*SAKE0, 0.0], R.identity())}


# Poses at rest under gravity, recorded from the reference run: x, y, z in mm, then a quaternion xyzw.
REST = {
    "woven": {
        "bowl": [-222.0, 120.0, -0.26, -8.4e-05, -1.3e-05, -0.0, 1.0],
        "cup0": [-96.14, -101.36, -0.27, 0.000106, -5.2e-05, 0.002875, 0.999996],
        "cup1": [86.8, -190.79, -0.27, 0.00016, -1.4e-05, 0.000872, 1.0],
        "cup2": [175.5, -8.31, -0.27, 0.000214, 8.1e-05, -0.006197, 0.999981],
        "cup3": [-6.77, 80.92, -0.27, 0.000108, -6e-06, -0.001289, 0.999999],
        "pair0": [-306.0, -48.0, 3.74, 0.0, 0.0, 0.737277, 0.67559],
        "pair1": [-352.0, -56.0, 3.74, 0.0, 0.0, 0.681998, 0.731354],
        "sake": [196.0, 92.0, -0.26, -0.000155, -5.1e-05, -1e-06, 1.0],
        "stick0": [5.6, -129.11, 68.79, -0.026399, -0.015875, 0.990779, 0.131937],
        "stick1": [113.32, -88.87, 68.78, -0.016508, -0.0183, 0.791431, -0.610761],
        "stick2": [72.5, 19.91, 68.91, 0.005907, 0.024286, -0.127675, 0.991501],
        "stick3": [-34.4, -20.58, 68.86, -0.020781, 0.015072, 0.607929, 0.793576],
        "stick4": [3.36, -111.68, 80.13, -0.09777, -0.038156, 0.762427, -0.638507],
        "stick5": [93.76, -91.74, 80.26, -0.04751, -0.089514, 0.09923, -0.989891],
        "stick6": [74.03, 0.21, 80.57, -0.035849, 0.093011, 0.603892, 0.790808],
        "stick7": [-15.93, -19.31, 80.66, -0.101188, 0.027621, 0.985522, 0.133212],
    },
    "served": {
        "bowl": [38.35, -55.65, 100.46, 0.001381, -0.012242, -0.003343, 0.999919],
        "cup0": [-96.15, -101.36, -0.28, 0.000173, -4.1e-05, 0.003001, 0.999995],
        "cup1": [86.8, -190.79, -0.28, 0.00023, -3.2e-05, 0.000929, 1.0],
        "cup2": [175.5, -8.31, -0.28, 0.000135, -0.000121, -0.006293, 0.99998],
        "cup3": [-6.77, 80.91, -0.28, 0.000113, 8.4e-05, -0.001169, 0.999999],
        "pair0": [46.88, -67.03, 140.38, 0.001558, -0.012148, 0.175228, 0.984452],
        "pair1": [38.4, -44.66, 140.2, 0.000699, -0.011788, 0.174876, 0.98452],
        "sake": [37.65, -54.97, 143.82, 4.8e-05, -0.012765, 0.003548, 0.999912],
        "stick0": [5.71, -129.07, 68.56, -0.025724, -0.012393, 0.99086, 0.131836],
        "stick1": [113.35, -88.81, 68.56, -0.013644, -0.021481, 0.79131, -0.610885],
        "stick2": [72.53, 20.0, 68.63, -0.004461, 0.025017, -0.127304, 0.991538],
        "stick3": [-34.31, -20.55, 68.6, -0.019152, 0.015727, 0.608112, 0.793464],
        "stick4": [3.68, -111.76, 79.47, -0.085302, -0.043271, 0.76456, -0.637416],
        "stick5": [94.63, -91.63, 79.5, -0.025336, -0.087357, 0.097532, -0.991067],
        "stick6": [74.98, 0.93, 79.65, -0.021662, 0.09667, 0.604751, 0.790229],
        "stick7": [-14.8, -19.09, 80.12, -0.083556, 0.083681, 0.984147, 0.132179],
    },
}
