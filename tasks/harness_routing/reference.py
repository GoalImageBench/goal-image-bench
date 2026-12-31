"""Open-loop reference. Millimetres and degrees."""

import numpy as np

import layout as L
from arms import Duo, down

T = L.TOP * 1000
Z = T + 15.0  # pad tips 2 mm above the board, below the middle of the cable
GRIP, FREE = 0.0, 24.0


class Hand:
    def __init__(self, duo, side):
        self.d, self.side, self.at = duo, side, None

    def go(self, x, y, z, gap=GRIP, n=0, yaw=90, step=25.0):
        """Straight, in short pieces, so that the soft arm never snatches the cable. z is above the grasp height."""
        a, b = self.at, np.array([x, y, Z + z], float)
        k = 1 if a is None or gap > 20 else max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        for i in range(1, k + 1):
            self.d.to(**{self.side: (b if k == 1 else a + (b - a) * i / k, down(yaw if self.side == "right" else -yaw), gap)})
        self.at = b
        self.d.hold(n)

    def grasp(self, x, y, yaw=90):
        self.go(x, y, 60, FREE, 1, yaw), self.go(x, y, 0, FREE, 1, yaw), self.go(x, y, 0, GRIP, 2, yaw)

    def release(self, x, y, yaw=90, lift=60):
        self.go(x, y, 2, GRIP, 2, yaw), self.go(x, y, 2, FREE, 1, yaw), self.go(x, y, lift, FREE, 0, yaw)

    def home(self):
        self.d.to(**{self.side: "home"})
        self.at = None


LOW, OVER = 14.0, 30.0

TAIL = (-55, 39, 82)  # where the east tail rests after the first pass, and the jaw direction across it


def actions():
    d = Duo()
    east, west = Hand(d, "right"), Hand(d, "left")
    cable = L.start() * 1000

    # East end: clockwise once round the east peg, over itself, then up to the north peg.
    x, y, _ = cable[-2]
    east.grasp(x, y)
    east.go(105, -75, 45), east.go(90, -60, 25), east.go(90, -30, LOW)
    yield d.flush()
    for x, y in [(100, 14), (140, 32), (195, 56), (224, 36), (230, -10), (214, -60), (178, -88), (140, -90)]:
        east.go(x, y, LOW)
    yield d.flush()
    for x, y, z in [(114, -90, OVER), (78, -72, OVER), (62, -45, LOW), (54, -10, LOW), (44, 28, LOW), (18, 54, LOW), (-32, 58, LOW), (-67, 43, LOW)]:
        east.go(x, y, z)
    east.release(-64, 42, lift=25)
    east.go(-30, 45, 60, FREE)
    east.home()
    yield d.flush()

    # West end: round the west peg from the front, then behind it to the front of the north peg and over the east half.
    x, y, _ = cable[1]
    west.grasp(x, y)
    for x, y, z in [(-100, -86, 25), (-140, -82, LOW), (-182, -68, LOW), (-194, -28, LOW), (-178, 12, LOW), (-140, 22, LOW)]:
        west.go(x, y, z)
    yield d.flush()
    for x, y, z in [(-90, -10, LOW), (-45, -34, LOW), (0, -40, LOW), (25, -42, OVER), (58, -34, OVER), (76, -4, OVER)]:
        west.go(x, y, z)
    west.release(70, 22, lift=45)
    west.home()
    yield d.flush()

    # East tail again: down the west side of the north peg and over the west half.
    x, y, yaw = TAIL
    east.go(-30, 45, 60, FREE, 0, yaw), east.go(x, y, 30, FREE, 1, yaw), east.go(x, y, 0, FREE, 1, yaw), east.go(x, y, 0, GRIP, 2, yaw)
    for x, y, z in [(-50, 14, 10), (-42, -6, 20), (-38, -26, 20)]:
        east.go(x, y, z, yaw=30)
    east.release(-37, -34, 30)
    east.home()
    yield d.flush()
