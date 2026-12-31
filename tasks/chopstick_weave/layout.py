"""Shared dimensions, millimetres. Stick i runs from its cup towards the middle and rests on stick i+1."""
import numpy as np
from scipy.spatial.transform import Rotation as R

CENTER = np.array([0.0, -55.0])
W, L = 8.0, 225.0          # square section and length of a chopstick
RIN = 22.0                 # distance of each stick axis from the centre
CUP_H, CUP_TOP, CUP_BOT = 72.0, 23.0, 35.0
T_CUP, T_IN = 164.0, -54.0 # cup centre and inner tip along the stick, from the foot of the perpendicular
CROSS = RIN * np.sqrt(3)
SLOPE = W / (2 * CROSS)
BOWL_Z = CUP_H + W + SLOPE * (T_CUP - CUP_TOP) + 3.0
PHASE = [150.0, 270.0, 30.0]
CHIRAL = 1                 # mirror the weave with -1

def frame(i):
    a = np.deg2rad(PHASE[i]); d = np.array([np.cos(a), np.sin(a)])
    n = CHIRAL * np.array([-d[1], d[0]])
    return d, n

def axis_point(i, t):
    d, n = frame(i)
    return CENTER + RIN * n + t * d

def cup(i):
    return axis_point(i, T_CUP)

def height(t):
    """Axis height of a woven stick. It pivots on the near edge of its cup."""
    near = T_CUP - CUP_TOP
    return CUP_H + W / 2 + SLOPE * (near - t)

def stick_pose(i):
    d, n = frame(i); tm = T_IN + L / 2
    xy = axis_point(i, tm)
    yaw = np.arctan2(d[1], d[0])
    q = R.from_euler("z", yaw) * R.from_euler("y", np.arctan(SLOPE))
    return [*xy, height(tm)], q

# Start poses: centre and yaw. The +x end of a stick goes on its cup.
START = [((-285, -55), 80.0), ((300, -90), 285.0), ((255, 60), 60.0)]
BOWL0 = (-228.0, 100.0)

def start_pose(i):
    (x, y), yaw = START[i]
    return [x, y, W / 2], R.from_euler("z", yaw, degrees=True)

# Poses at rest under gravity, recorded from the reference run: x, y, z in mm, then a quaternion xyzw.
REST = {
    "woven": {
        "bowl": [-228.0, 100.0, -0.26, 0.0, 0.0, 0.0, 1.0],
        "cup0": [-153.03, 7.95, -0.26, -1.8e-05, 8.2e-05, -3.5e-05, 1.0],
        "cup1": [22.0, -219.01, -0.26, 1e-05, 9.6e-05, -2.2e-05, 1.0],
        "cup2": [131.04, 46.05, -0.26, -1.8e-05, 8.8e-05, -3.2e-05, 1.0],
        "stick0": [-63.56, -44.89, 87.69, -0.053575, 0.012793, 0.963143, 0.26329],
        "stick1": [26.24, -111.24, 88.6, 0.021331, -0.103618, 0.709793, -0.696421],
        "stick2": [47.11, -7.48, 88.19, -0.060202, 0.041467, 0.272596, 0.959348],
    },
    "served": {
        "bowl": [-0.08, -51.59, 100.47, 0.019436, 0.019938, -0.090172, 0.995537],
        "cup0": [-153.03, 7.95, -0.27, -0.000135, 3.2e-05, 5.1e-05, 1.0],
        "cup1": [22.0, -219.01, -0.27, 0.000216, 0.000127, -5.1e-05, 1.0],
        "cup2": [131.04, 46.05, -0.27, -0.000103, 0.00017, -4.8e-05, 1.0],
        "stick0": [-63.32, -44.42, 87.22, -0.04581, 0.03441, 0.962907, 0.263682],
        "stick1": [26.52, -110.85, 87.96, 0.014296, -0.093805, 0.712059, -0.695679],
        "stick2": [47.7, -6.94, 87.54, -0.051452, 0.041881, 0.270682, 0.96038],
    },
}
