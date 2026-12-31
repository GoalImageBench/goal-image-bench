"""Finished cairn and starting places. Millimetres and degrees, z up from the tabletop."""

import numpy as np
import stones as st
from scipy.spatial.transform import Rotation as R

CENTER = np.array([0.0, -45.0])
YAW = 220.0  # heading of the base stone
SLAB_AZ = 172.0  # the long arm of the slab points left
LONG = np.array([np.cos(np.deg2rad(SLAB_AZ)), np.sin(np.deg2rad(SLAB_AZ)), 0.0])
SLAB_OUT, WEIGHT_IN, FAR_OUT = 21.0, 23.0, 66.0  # distances from the axis of the neck along the slab


def align(a, b):
    """Smallest rotation taking unit vector a to b."""
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -0.999999:
        return R.from_rotvec(np.pi * st.basis(a)[0])
    return R.from_quat([*v, 1 + c])


def rest_on(name, key, normal, point, yaw):
    """Stand a stone with one worn flat on a plane. Its centre of mass sits over `point`."""
    n, h = st.facet(name, key)
    com = st.inertia(name)[1]
    up = np.asarray(normal, float)
    r = align([0, 0, 1], up) * R.from_euler("z", yaw, degrees=True) * align(-n, [0, 0, 1])
    foot = com + (h - com @ n) * n  # below the centre of mass, on the flat
    p = np.asarray(point, float) - r.apply(foot)
    # The stone leans with the plane. Slide it so that the centre of mass is plumb over the point.
    d = p + r.apply(com) - point
    d = d - up * (d @ up)
    return p, r


def top(name, pose, xy, key="up"):
    """World normal of a flat and the point of its plane above xy."""
    n, h = st.facet(name, key)
    w = pose[1].apply(n)
    q = pose[0] + pose[1].apply(n * h)
    return w, np.array([*xy, q[2] - ((np.asarray(xy) - q[:2]) @ w[:2]) / w[2]])


def cairn():
    poses = {"base": rest_on("base", "down", [0, 0, 1], [*CENTER, 0], YAW)}
    axis = CENTER + [3.0, 2.0]
    n, p = top("base", poses["base"], axis)
    poses["neck"] = rest_on("neck", "down", n, p, YAW)
    com = poses["neck"][0] + poses["neck"][1].apply(st.inertia("neck")[1])
    mid = com[:2]
    n, p = top("neck", poses["neck"], mid)
    slab = rest_on("slab", "down", n, p, SLAB_AZ)
    c = slab[0] + slab[1].apply(st.inertia("slab")[1])
    poses["slab"] = (slab[0] + (mid + SLAB_OUT * LONG[:2] - c[:2]) @ np.eye(2, 3) - [0, 0, 0], slab[1])
    # Keep the slab in the plane of its seat after sliding it out.
    w, h = st.facet("slab", "down")
    low = poses["slab"][0] + poses["slab"][1].apply(w * h)
    poses["slab"][0][2] -= (low - p) @ n / n[2]
    n, p = top("slab", poses["slab"], mid - WEIGHT_IN * LONG[:2])
    poses["weight"] = rest_on("weight", "down", n, p, WEIGHT_YAW)
    n, p = top("slab", poses["slab"], mid + FAR_OUT * LONG[:2])
    poses["far"] = rest_on("far", "down", n, p, 65.0)
    c = poses["weight"][0] + poses["weight"][1].apply(st.inertia("weight")[1])
    n, p = top("weight", poses["weight"], c[:2])
    poses["cap"] = rest_on("cap", "down", n, p, 100.0)
    return poses


WEIGHT_YAW = 140.0
# name: (flat on the table, x, y, yaw)
START = {
    "neck": ("rest", -262, -92, 195.0),
    "slab": ("down", -205, 62, 205.0),
    "weight": ("rest", 255, -35, 165.0),
    "far": ("down", -178, -165, 70.0),
    "cap": ("down", 190, 82, 60.0),
}


def opening():
    poses = {"base": cairn()["base"]}
    for name, (key, x, y, yaw) in START.items():
        poses[name] = rest_on(name, key, [0, 0, 1], [x, y, 0], yaw)
    return poses


def balance(poses, on="neck", carried=("slab", "weight", "far", "cap")):
    """Combined centre of mass of the carried stones relative to the neck axis, along the slab."""
    c = [(st.inertia(k)[0], poses[k][0] + poses[k][1].apply(st.inertia(k)[1])) for k in carried]
    m = sum(a for a, _ in c)
    axis = poses[on][0] + poses[on][1].apply(st.inertia(on)[1])
    return float((sum(a * x for a, x in c) / m - axis) @ LONG), m
