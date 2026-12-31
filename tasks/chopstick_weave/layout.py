"""Shared dimensions, millimetres. Stick i runs from its cup towards the middle and rests on stick i+1."""

import numpy as np
from scipy.spatial.transform import Rotation as R

N = 5
CENTER = np.array([40.0, -55.0])
W, L = 8.0, 225.0  # square section and length of a chopstick
RIN = 27.0  # distance of each stick axis from the centre
CUP_H, CUP_TOP, CUP_BOT = 60.0, 23.0, 33.0
T_CUP, T_IN = 164.0, -52.0  # cup centre and inner tip along the stick, from the foot of the perpendicular
T_OUT = T_IN + L  # banded end, a little past the middle of the cup
CROSS = RIN * np.tan(np.pi / N)  # both crossings lie this far from the foot of the perpendicular
SLOPE = W / (2 * CROSS)
FIRST = 180.0
PHASE = [(FIRST + 360.0 / N * i) % 360 for i in range(N)]
CHIRAL = 1  # mirror the weave with -1


def frame(i):
    a = np.deg2rad(PHASE[i])
    d = np.array([np.cos(a), np.sin(a)])
    return d, CHIRAL * np.array([-d[1], d[0]])


def axis_point(i, t):
    d, n = frame(i)
    return CENTER + RIN * n + t * d


def cup(i):
    return axis_point(i, T_CUP)


def height(t):
    """Axis height of a woven stick. Its banded end touches the cup and the stick climbs inwards."""
    return CUP_H + W / 2 + SLOPE * (T_OUT - t)


def stick_pose(i):
    d, _ = frame(i)
    tm = T_IN + L / 2
    yaw = np.arctan2(d[1], d[0])
    return [*axis_point(i, tm), height(tm)], R.from_euler("z", yaw) * R.from_euler("y", np.arctan(SLOPE))


FOOT, RIM = 36.0, 36.0  # radius of the bowl's foot and height of its rim
BOWL_Z = height(0) + W / 2 + SLOPE * np.sqrt(FOOT**2 - (RIN - W / 2) ** 2)  # underside of the bowl on the weave
PAIR_YAW, PAIR_GAP = 20.0, 24.0  # the two ivory chopsticks across the bowl
SAKE_R, SAKE_H = 23.0, 40.0
SAKE0 = (108.0, -214.0)

# Start poses: centre and yaw. The +x end of a stick is the banded one.
START = [
    ((-262, -60), 262.0),
    ((262, -45), 263.0),
    ((314, -70), 275.0),
    ((208, 158), -8.0),
    ((366, -45), 84.0),
]
CUPS0 = [(-24.0, -99.0), (50.0, -34.0), (104.0, -146.0), (88.0, 56.0), (-68.0, 6.0)]
PAIR0 = [((-306.0, -48.0), 95.0), ((-346.0, -56.0), 86.0)]
BOWL0 = (-222.0, 112.0)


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
    poses |= {f"stick{i}": start_pose(i) for i in range(N)}
    poses |= {f"cup{i}": ([*CUPS0[i], 0.0], R.identity()) for i in range(N)}
    return poses | {"bowl": ([*BOWL0, 0.0], R.identity()), "sake": ([*SAKE0, 0.0], R.identity())}


def finished(label="served"):
    """The weave as designed. The goals use the recorded rest poses below instead."""
    poses = {f"stick{i}": stick_pose(i) for i in range(N)}
    poses |= {f"cup{i}": ([*cup(i), 0.0], R.identity()) for i in range(N)}
    poses |= {f"pair{k}": pair_pose(k) if label == "served" else pair_start(k) for k in range(2)}
    done = label == "served"
    poses["bowl"] = [*CENTER, BOWL_Z] if done else [*BOWL0, 0.0], R.identity()
    poses["sake"] = [*CENTER, BOWL_Z + RIM + W] if done else [*SAKE0, 0.0], R.identity()
    return poses


# Poses at rest under gravity, recorded from the reference run: x, y, z in mm, then a quaternion xyzw.
REST = {
    "woven": {
        "bowl": [-222.0, 112.0, -0.26, -8.4e-05, -1.3e-05, 0.0, 1.0],
        "cup0": [-124.86, -82.57, -0.26, 0.000144, -5.9e-05, 0.004696, 0.999989],
        "cup1": [15.08, -219.39, -0.26, 0.000247, -9e-06, 0.004814, 0.999988],
        "cup2": [188.46, -129.7, -0.26, 0.000216, 7.7e-05, -0.001775, 0.999998],
        "cup3": [157.06, 63.3, -0.26, 9.9e-05, 1.3e-05, -0.004405, 0.99999],
        "cup4": [-35.92, 92.04, -0.26, 0.000106, -4e-05, 0.003153, 0.999995],
        "pair0": [-306.09, -48.0, 3.74, -0.002167, -0.002364, 0.737097, 0.675779],
        "pair1": [-346.0, -56.0, 3.74, 0.0, 0.0, 0.681998, 0.731354],
        "sake": [108.0, -214.0, -0.26, -0.000155, -5.1e-05, -1e-06, 1.0],
        "stick0": [-17.24, -82.77, 87.22, -0.107416, 0.001176, 0.994203, 0.004463],
        "stick1": [47.93, -120.61, 86.93, -0.056789, -0.100797, 0.803458, -0.584012],
        "stick2": [106.66, -69.4, 86.77, 0.035008, -0.121184, 0.312571, -0.941482],
        "stick3": [73.64, 2.44, 87.12, -0.1041, 0.077343, 0.30378, 0.943875],
        "stick4": [-2.83, -5.95, 87.04, -0.115534, 0.019256, 0.813258, 0.569994],
    },
    "served": {
        "bowl": [37.28, -56.7, 107.4, -0.016975, 0.016151, -0.004941, 0.999713],
        "cup0": [-124.87, -82.57, -0.28, 0.000124, -0.000273, 0.004888, 0.999988],
        "cup1": [15.08, -219.4, -0.28, 0.000451, -1.2e-05, 0.004786, 0.999988],
        "cup2": [188.46, -129.7, -0.27, 0.000461, 0.00036, -0.001879, 0.999998],
        "cup3": [157.06, 63.3, -0.28, -3.1e-05, 7.1e-05, -0.004512, 0.99999],
        "cup4": [-35.92, 92.03, -0.27, -6e-05, -0.000138, 0.003103, 0.999995],
        "pair0": [47.51, -68.21, 147.25, -0.013911, 0.018783, 0.183632, 0.982717],
        "pair1": [38.47, -44.45, 146.69, -0.014294, 0.019209, 0.175582, 0.984174],
        "sake": [39.42, -52.86, 150.61, -0.019202, 0.015672, -0.00536, 0.999678],
        "stick0": [-17.27, -82.45, 86.15, -0.103041, 0.017654, 0.994503, 0.005841],
        "stick1": [48.0, -120.59, 85.78, -0.059961, -0.089404, 0.805487, -0.582754],
        "stick2": [107.04, -69.39, 85.61, 0.018626, -0.111633, 0.316454, -0.941832],
        "stick3": [74.14, 2.96, 85.97, -0.084214, 0.07962, 0.301882, 0.946275],
        "stick4": [-2.76, -5.23, 85.9, -0.099639, 0.03522, 0.813168, 0.572355],
    },
}
