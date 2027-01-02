"""Shared dimensions, millimetres. Sticks 0-3 make the lowest storey, 4-7 the middle one and 8-11 the top one. Each runs
from its banded end towards the middle. It rests on its seat outside, and inside on the next stick of its storey: 0 on 1
on 2 on 3 on 0, then 7 on 6 on 5 on 4 on 7, then again 8 on 9 on 10 on 11 on 8."""

import numpy as np
from scipy.spatial.transform import Rotation as R

N, STOREYS = 4, 3  # cups, which is also the number of chopsticks in a storey, and storeys
CENTER = np.array([45.0, -65.0])
W, L = 8.0, 230.0  # square section and length of a chopstick
CUP_H, CUP_TOP, CUP_BOT = 60.0, 23.0, 33.0
# For each storey, along a stick from the foot of the perpendicular:
RIN = 100.0, 75.0, 22.0  # distance of the axes from the centre. Each stick crosses its neighbours as far from its foot
TIP = -117.0, -90.0, -52.0  # inner end
SEAT = TIP[0] + L, RIN[0], RIN[1]  # the banded end on a cup, or the crossing with the stick below
T_CUP = 107.0  # cup centre
FIRST = 158.0  # heading of stick 0, degrees


def frame(i):
    """Direction outwards along stick i, and the side on which it passes the centre. Stick N + i lies across stick i,
    and every storey is the mirror image of the one below."""
    a = np.deg2rad(FIRST + 360.0 / N * (i % N))
    d = np.array([np.cos(a), np.sin(a)])
    n = np.array([-d[1], d[0]])
    return (n, d) if i // N % 2 else (d, n)


def axis_point(i, t):
    d, n = frame(i)
    return CENTER + RIN[i // N] * n + t * d


def cup(i):
    return axis_point(i, T_CUP)


def slope(i):
    return W / (2 * RIN[i // N])


def height(i, t):
    """Axis height of a woven stick. It climbs inwards from its seat."""
    seat = height(i - N, RIN[i // N]) + W if i >= N else CUP_H + W / 2
    return seat + slope(i) * (SEAT[i // N] - t)


def stick_pose(i):
    d, _ = frame(i)
    tm = TIP[i // N] + L / 2
    yaw = np.arctan2(d[1], d[0])
    return [*axis_point(i, tm), height(i, tm)], R.from_euler("z", yaw) * R.from_euler("y", np.arctan(slope(i)))


TOP = N * (STOREYS - 1)  # first stick of the top storey
FOOT, RIM = 36.0, 36.0  # radius of the bowl's foot and height of its rim
BOWL_Z = height(TOP, -np.sqrt(FOOT**2 - (RIN[-1] - W / 2) ** 2)) + W / 2  # underside of the bowl on the top ring
PAIR_YAW, PAIR_GAP = 20.0, 26.0  # the two ivory chopsticks across the bowl
SAKE_R, SAKE_H = 23.0, 40.0
SAKE0 = (214.0, 92.0)

# Start poses: centre and yaw. The +x end of a stick is the banded one.
START = [
    ((75, -274), 183.0),
    ((80, -316), 1.0),
    ((190, 162), -7.0),
    ((-165, 145), 4.0),
    ((-180, -62), 265.0),
    ((-228, -54), 88.0),
    ((250, -52), 86.0),
    ((-165, 104), 187.0),
    ((-274, -60), 272.0),
    ((346, -52), 94.0),
    ((298, -58), 272.0),
    ((394, -56), 88.0),
]
CUPS0 = [(-20.0, -70.0), (65.0, -105.0), (110.0, 5.0), (-75.0, 25.0)]
PAIR0 = [((-320.0, -50.0), 95.0), ((-364.0, -58.0), 88.0)]
BOWL0 = (-112.0, -288.0)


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
    poses |= {f"stick{i}": start_pose(i) for i in range(N * STOREYS)}
    poses |= {f"cup{i}": ([*CUPS0[i], 0.0], R.identity()) for i in range(N)}
    return poses | {"bowl": ([*BOWL0, 0.0], R.identity()), "sake": ([*SAKE0, 0.0], R.identity())}


# Poses at rest under gravity, recorded from the reference run: x, y, z in mm, then a quaternion xyzw.
REST = {
    "woven": {
        "bowl": [-112.0, -288.0, -0.26, -8.4e-05, -1.3e-05, -0.0, 1.0],
        "cup0": [-92.42, -117.97, -0.27, 6.2e-05, 2.7e-05, 0.000231, 1.0],
        "cup1": [98.59, -202.13, -0.27, 0.000194, -3.4e-05, 0.000732, 1.0],
        "cup2": [181.49, -12.37, -0.27, 0.000258, 5.7e-05, -0.005925, 0.999982],
        "cup3": [-7.93, 71.75, -0.27, 0.00024, -9e-05, -0.002025, 0.999998],
        "pair0": [-320.0, -50.0, 3.74, 0.0, 0.0, 0.737277, 0.67559],
        "pair1": [-364.0, -58.0, 3.74, 0.0, 0.0, 0.694658, 0.71934],
        "sake": [214.0, 92.0, -0.26, -0.000155, -5.1e-05, -1e-06, 1.0],
        "stick0": [9.36, -158.27, 67.81, -0.017992, 0.010355, 0.981307, 0.191325],
        "stick1": [138.36, -100.15, 67.85, 0.012386, 0.017041, -0.824836, 0.564979],
        "stick10": [111.56, -67.34, 87.03, 0.014618, -0.092305, 0.211039, -0.973],
        "stick11": [47.45, 3.38, 86.83, -0.076781, 0.059511, 0.530455, 0.842129],
        "stick2": [79.45, 27.64, 67.88, -0.008482, 0.02183, -0.183044, 0.982826],
        "stick3": [-48.39, -28.75, 67.75, -0.01942, 0.010198, 0.560427, 0.827913],
        "stick4": [-33.89, -59.81, 76.49, -0.033193, 0.002476, 0.828855, -0.558472],
        "stick5": [40.07, -143.92, 76.49, 0.02202, 0.022514, -0.185052, 0.982224],
        "stick6": [124.01, -70.22, 76.47, 0.001503, 0.033056, 0.562738, 0.825972],
        "stick7": [49.82, 14.14, 76.46, -0.022212, 0.024736, 0.980185, 0.195273],
        "stick8": [-20.48, -62.17, 87.45, -0.099228, -0.012917, 0.977226, 0.187126],
        "stick9": [41.57, -131.47, 87.1, -0.057787, -0.075351, 0.825031, -0.557052],
    },
    "served": {
        "bowl": [41.34, -65.23, 105.89, -0.013072, -0.000345, -0.003326, 0.999909],
        "cup0": [-92.42, -117.97, -0.28, -2e-05, -2.9e-05, 0.000228, 1.0],
        "cup1": [98.59, -202.13, -0.29, 0.000283, -4.2e-05, 0.000624, 1.0],
        "cup2": [181.49, -12.36, -0.28, 0.000232, 0.000104, -0.005884, 0.999983],
        "cup3": [-7.94, 71.75, -0.29, 0.00019, -7.9e-05, -0.001965, 0.999998],
        "pair0": [51.96, -77.74, 145.98, -0.01159, 0.002271, 0.174984, 0.9845],
        "pair1": [42.72, -53.98, 145.29, -0.015035, 0.001627, 0.170178, 0.985297],
        "sake": [42.66, -65.38, 149.27, -0.014977, -0.00072, 0.004779, 0.999876],
        "stick0": [9.34, -158.31, 67.62, -0.019609, 0.000674, 0.981327, 0.191343],
        "stick1": [138.42, -100.17, 67.67, 0.010326, 0.019498, -0.824807, 0.564983],
        "stick10": [112.23, -67.6, 86.26, 0.008452, -0.086254, 0.212866, -0.97323],
        "stick11": [47.84, 3.58, 86.09, -0.065437, 0.061355, 0.531961, 0.842004],
        "stick2": [79.47, 27.59, 67.73, -0.00656, 0.021292, -0.183219, 0.98282],
        "stick3": [-48.35, -28.74, 67.61, -0.0192, 0.010309, 0.560246, 0.828039],
        "stick4": [-33.89, -59.87, 76.12, -0.033746, 0.003554, 0.829059, -0.558131],
        "stick5": [40.09, -144.07, 76.11, 0.032883, 0.019816, -0.185179, 0.981955],
        "stick6": [124.11, -70.34, 76.17, 0.007641, 0.036793, 0.562586, 0.825884],
        "stick7": [49.94, 14.14, 76.15, -0.020944, 0.029407, 0.979992, 0.195737],
        "stick8": [-20.04, -62.72, 86.93, -0.086283, 0.027881, 0.978387, 0.18584],
        "stick9": [41.82, -131.66, 86.28, -0.053049, -0.074065, 0.826432, -0.555617],
    },
}
