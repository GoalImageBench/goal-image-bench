"""Finished bridge and starting places. Millimetres and degrees, z up from the tabletop."""

import numpy as np
import stones as st
from scipy.spatial.transform import Rotation as R

HALF = 103.0  # the base stones stand this far to either side
DEPTH = -45.0
YAW = 220.0  # heading of the left base, mirrored on the right
SLAB_AZ = 172.0  # heading of the right slab, mirrored on the left. The long arms point at each other.
WEIGHT_YAW = 140.0  # right counterweight, mirrored on the left
SLAB_OUT, WEIGHT_IN, REACH = 21.0, 23.0, 74.0  # distances from the axis of the neck along the slab
SIDES = {"_l": -1, "_r": 1}


def along(s):
    """Unit vector from the neck towards the middle of the bridge."""
    a = np.deg2rad(SLAB_AZ)
    return np.array([s * np.cos(a), np.sin(a), 0.0])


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


def half(k):
    s, poses = SIDES[k], {}
    u = along(s)[:2]
    centre = np.array([s * HALF, DEPTH])
    poses["base" + k] = rest_on("base" + k, "down", [0, 0, 1], [*centre, 0], -s * YAW)
    n, p = top("base" + k, poses["base" + k], centre + [3.0 * s, 2.0])
    poses["neck" + k] = neck = rest_on("neck" + k, "down", n, p, -s * YAW)
    mid = (neck[0] + neck[1].apply(st.inertia("neck" + k)[1]))[:2]
    n, p = top("neck" + k, neck, mid + SLAB_OUT * u)
    poses["slab" + k] = rest_on("slab" + k, "down", n, p, s * SLAB_AZ)
    n, p = top("slab" + k, poses["slab" + k], mid - WEIGHT_IN * u)
    poses["weight" + k] = rest_on("weight" + k, "down", n, p, s * WEIGHT_YAW)
    return poses, top("slab" + k, poses["slab" + k], mid + REACH * u)


def bridge():
    left, (nl, pl) = half("_l")
    right, (nr, pr) = half("_r")
    d = (pr - pl) / np.linalg.norm(pr - pl)
    n = nl + nr
    n = n - (n @ d) * d  # the plane through both tips
    poses = left | right
    poses["span"] = rest_on("span", "down", n / np.linalg.norm(n), (pl + pr) / 2, SPAN_YAW)
    c = poses["span"][0] + poses["span"][1].apply(st.inertia("span")[1])
    n, p = top("span", poses["span"], c[:2])
    poses["cap"] = rest_on("cap", "down", n, p, 100.0)
    return poses


SPAN_YAW = 0.0
# name: (flat on the table, x, y, yaw)
START = {
    "neck_l": ("rest", -262, -125, 195.0),
    "weight_l": ("rest", -262, -10, 15.0),
    "slab_r": ("down", -205, 92, 200.0),
    "neck_r": ("rest", 262, -125, -15.0),
    "weight_r": ("rest", 262, -10, 165.0),
    "slab_l": ("down", 205, 92, 160.0),
    "base_r": ("down", 45, -178, 165.0),
    "span": ("down", -45, 85, 20.0),
    "cap": ("down", 62, 88, 60.0),
}


def opening():
    poses = {k: v for k, v in bridge().items() if k == "base_l"}
    for name, (key, x, y, yaw) in START.items():
        poses[name] = rest_on(name, key, [0, 0, 1], [x, y, 0], yaw)
    return poses


def balance(poses, k, carried):
    """Combined centre of mass of the carried stones relative to the axis of one neck, towards the middle.

    `carried` maps a stone to the share of its weight that rests on this half.
    """
    c = [(share * st.inertia(n)[0], poses[n][0] + poses[n][1].apply(st.inertia(n)[1])) for n, share in carried.items()]
    m = sum(a for a, _ in c)
    neck = "neck" + k
    axis = poses[neck][0] + poses[neck][1].apply(st.inertia(neck)[1])
    return float((sum(a * x for a, x in c) / m - axis) @ along(SIDES[k])), m
