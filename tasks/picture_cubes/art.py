"""Six flat illustrations for a wooden picture-block puzzle, drawn from primitives in one shared palette.

Every picture is three tiles wide and three tiles high. Coordinates are in tiles, x right from 0 to 3 and y down
from -1 to 2.
"""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

NAVY, CORAL, MUSTARD = (28, 52, 92), (222, 84, 62), (240, 178, 52)
TEAL, CREAM, BROWN = (44, 142, 138), (250, 238, 212), (112, 66, 44)
PX, SS = 256, 3  # pixels per tile, supersampling


class Sheet:
    def __init__(self, ground):
        self.im = Image.new("RGB", (3 * PX * SS, 3 * PX * SS), ground)
        self.d = ImageDraw.Draw(self.im)

    def xy(self, pts):
        return [(x * PX * SS, (y + 1) * PX * SS) for x, y in pts]

    def poly(self, pts, c):
        self.d.polygon(self.xy(pts), fill=c)

    def disc(self, x, y, r, c, ry=None):
        self.d.ellipse(self.xy([(x - r, y - (ry or r)), (x + r, y + (ry or r))]), fill=c)

    def ring(self, x, y, r, w, c):
        self.d.ellipse(self.xy([(x - r, y - r), (x + r, y + r)]), outline=c, width=int(w * PX * SS))

    def box(self, x0, y0, x1, y1, c, r=0.0):
        self.d.rounded_rectangle(self.xy([(x0, y0), (x1, y1)]), radius=r * PX * SS, fill=c)

    def line(self, pts, w, c):
        self.d.line(self.xy(pts), fill=c, width=int(w * PX * SS), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.disc(x, y, w / 2, c)

    def pie(self, x, y, r, a, b, c):
        self.d.pieslice(self.xy([(x - r, y - r), (x + r, y + r)]), a, b, fill=c)

    def done(self):
        return np.asarray(self.im.resize((3 * PX, 3 * PX), Image.Resampling.LANCZOS))


def wave(x0, x1, y, amp, period, n=160, phase=0.0):
    x = np.linspace(x0, x1, n)
    return list(zip(x, y + amp * np.sin(2 * np.pi * (x / period) + phase)))


def train():
    s = Sheet(CREAM)
    s.disc(0.52, -0.58, 0.27, CORAL)  # balloon
    s.pie(0.52, -0.58, 0.27, 60, 120, MUSTARD)
    s.pie(0.52, -0.58, 0.27, 240, 300, MUSTARD)
    s.line([(0.36, -0.36), (0.45, -0.17)], 0.03, NAVY)
    s.line([(0.68, -0.36), (0.59, -0.17)], 0.03, NAVY)
    s.box(0.43, -0.19, 0.61, -0.06, BROWN, 0.02)
    for x, y, r in ((1.22, -0.10, 0.12), (1.42, -0.34, 0.17), (1.70, -0.62, 0.20)):
        s.disc(x, y, r, TEAL)
    s.box(2.22, -0.56, 2.80, -0.38, NAVY, 0.08)  # aeroplane
    s.poly([(2.22, -0.46), (2.12, -0.76), (2.26, -0.76), (2.40, -0.50)], CORAL)
    s.poly([(2.46, -0.44), (2.66, -0.44), (2.50, -0.18), (2.40, -0.18)], MUSTARD)
    s.box(2.82, -0.66, 2.87, -0.28, BROWN)
    s.disc(2.62, 0.36, 0.23, MUSTARD)
    s.poly([(0, 1.0), (0.55, 0.62), (1.2, 1.0), (1.9, 0.7), (3, 1.1), (3, 2), (0, 2)], TEAL)
    s.box(0, 1.74, 3, 2, BROWN)
    for x in np.arange(0.06, 3, 0.3):
        s.box(x, 1.80, x + 0.13, 2, MUSTARD)
    s.box(0, 1.70, 3, 1.77, NAVY)
    s.box(0.42, 0.42, 1.12, 1.42, CORAL)  # cab
    s.box(0.32, 0.32, 1.22, 0.47, NAVY, 0.04)
    s.box(0.56, 0.60, 0.98, 0.98, CREAM, 0.05)
    s.box(1.10, 0.80, 2.36, 1.42, NAVY, 0.10)  # boiler
    for x in (1.36, 1.72):
        s.box(x, 0.80, x + 0.07, 1.42, MUSTARD)
    s.disc(2.36, 1.11, 0.20, MUSTARD)
    s.disc(2.36, 1.11, 0.11, CREAM)
    s.poly([(1.98, 0.82), (2.20, 0.82), (2.28, 0.44), (1.90, 0.44)], CORAL)
    s.disc(1.54, 0.80, 0.13, MUSTARD)
    for x, y, r in ((1.96, 0.27, 0.13), (1.70, 0.18, 0.15), (1.38, 0.13, 0.11)):
        s.disc(x, y, r, TEAL)
    s.poly([(2.36, 1.40), (2.36, 1.68), (2.74, 1.68)], CORAL)
    s.box(0.36, 1.38, 2.42, 1.50, BROWN)
    for x, r in ((0.70, 0.27), (1.38, 0.21), (1.92, 0.21)):
        s.disc(x, 1.72 - r, r, CORAL if r < 0.25 else MUSTARD)
        s.disc(x, 1.72 - r, r * 0.68, CREAM)
        s.disc(x, 1.72 - r, r * 0.28, NAVY)
    return s.done()


def fish():
    s = Sheet(TEAL)
    s.pie(0.50, -0.42, 0.32, 180, 360, CREAM)  # jellyfish
    for x in (0.26, 0.42, 0.58, 0.74):
        s.line([(x + 0.04 * np.sin(8 * t), -0.40 + 0.34 * t) for t in np.linspace(0, 1, 20)], 0.05, CREAM)
    s.ring(1.50, -0.78, 0.10, 0.045, NAVY)  # anchor
    s.box(1.46, -0.68, 1.54, -0.12, NAVY)
    s.box(1.30, -0.62, 1.70, -0.55, NAVY)
    a = np.linspace(0.15, np.pi - 0.15, 30)
    s.line(list(zip(1.50 + 0.32 * np.cos(a), -0.40 + 0.28 * np.sin(a))), 0.08, NAVY)
    s.disc(2.44, -0.52, 0.28, MUSTARD, 0.17)
    s.poly([(2.66, -0.52), (2.90, -0.74), (2.90, -0.30)], MUSTARD)
    s.disc(2.30, -0.56, 0.04, NAVY)
    for y in (0.16, 1.88):
        s.line(wave(-0.1, 3.1, y, 0.05, 0.5), 0.05, CREAM)
    s.poly([(0.72, 1.0), (0.14, 0.46), (0.30, 1.0), (0.14, 1.56)], CORAL)
    s.poly([(1.1, 0.62), (1.55, 0.24), (2.1, 0.58)], MUSTARD)
    s.poly([(1.2, 1.4), (1.5, 1.76), (1.85, 1.42)], MUSTARD)
    s.disc(1.62, 1.0, 1.0, CORAL, 0.50)
    s.pie(2.10, 1.0, 0.50, -62, 62, CREAM)
    for x in (0.98, 1.32, 1.66):
        a = np.linspace(-1.35, 1.35, 30)
        s.line(list(zip(x + 0.13 * np.cos(a), 1.0 + 0.36 * np.sin(a))), 0.09, CREAM)
    s.disc(2.20, 0.84, 0.13, CREAM)
    s.disc(2.22, 0.84, 0.07, NAVY)
    s.line([(2.38, 1.18), (2.50, 1.13)], 0.04, NAVY)
    for x, y, r in ((2.80, 0.62, 0.10), (2.72, 0.36, 0.07), (0.62, 0.36, 0.08)):
        s.ring(x, y, r, 0.03, CREAM)
    for x in (0.34, 2.78):
        s.line([(x + 0.05 * np.sin(9 * t), 2.0 - 0.5 * t) for t in np.linspace(0, 1, 30)], 0.07, NAVY)
    return s.done()


def snail():
    s = Sheet(MUSTARD)
    for x, y, r in ((0.30, -0.52, 0.17), (0.52, -0.64, 0.22), (0.74, -0.50, 0.16)):
        s.disc(x, y, r, CREAM)
    s.box(0.18, -0.54, 0.86, -0.36, CREAM, 0.08)
    for x in (0.32, 0.54, 0.76):
        s.line([(x, -0.24), (x - 0.06, -0.10)], 0.045, TEAL)
    for side in (-1, 1):  # butterfly
        s.disc(1.50 + side * 0.19, -0.62, 0.17, CORAL)
        s.disc(1.50 + side * 0.15, -0.36, 0.12, NAVY)
        s.line([(1.50, -0.72), (1.50 + side * 0.09, -0.90)], 0.025, BROWN)
    s.line([(1.50, -0.74), (1.50, -0.24)], 0.07, BROWN)
    s.line([(3.0, -0.92), (2.50, -0.66), (2.16, -0.26)], 0.05, BROWN)
    for x, y in ((2.72, -0.58), (2.44, -0.36), (2.36, -0.74)):
        s.disc(x, y, 0.15, TEAL, 0.10)
    s.disc(2.18, -0.20, 0.09, CORAL)
    s.box(0, 1.62, 3, 2, TEAL)
    for x in np.arange(0.1, 3, 0.24):
        s.poly([(x, 1.64), (x + 0.05, 1.46), (x + 0.10, 1.64)], TEAL)
    s.line([(0.36, 1.58), (1.0, 1.55), (2.0, 1.55), (2.40, 1.45), (2.52, 1.1), (2.52, 0.92)], 0.26, CREAM)
    s.line([(2.46, 0.86), (2.34, 0.48)], 0.06, CREAM)
    s.line([(2.58, 0.86), (2.74, 0.50)], 0.06, CREAM)
    s.disc(2.34, 0.46, 0.07, NAVY)
    s.disc(2.74, 0.48, 0.07, NAVY)
    s.line([(2.52, 1.12), (2.63, 1.09)], 0.035, CORAL)
    s.disc(1.36, 0.88, 0.70, CORAL)
    t = np.linspace(0, 5.0 * np.pi, 240)
    r = 0.60 * (1 - t / t[-1]) + 0.02
    s.line(list(zip(1.36 + r * np.cos(t + 0.5), 0.88 + r * np.sin(t + 0.5))), 0.075, NAVY)
    s.disc(0.34, 0.40, 0.12, CREAM)
    for a in np.arange(0, 6.2, np.pi / 3):
        s.disc(0.34 + 0.16 * np.cos(a), 0.40 + 0.16 * np.sin(a), 0.075, CORAL)
    s.disc(0.34, 0.40, 0.08, CREAM)
    return s.done()


def boat():
    s = Sheet(CREAM)
    s.disc(0.50, -0.55, 0.20, MUSTARD)
    for a in np.arange(0, 6.2, np.pi / 4):
        c, d = np.cos(a), np.sin(a)
        s.line([(0.50 + 0.27 * c, -0.55 + 0.27 * d), (0.50 + 0.37 * c, -0.55 + 0.37 * d)], 0.05, MUSTARD)
    s.poly([(1.52, -0.90), (1.80, -0.56), (1.52, -0.22), (1.24, -0.56)], TEAL)  # kite
    s.poly([(1.52, -0.90), (1.80, -0.56), (1.52, -0.56)], CORAL)
    s.line([(1.52, -0.22), (1.44, -0.12), (1.56, -0.02)], 0.03, NAVY)
    for x, y, r in ((2.28, -0.42, 0.15), (2.50, -0.56, 0.21), (2.72, -0.42, 0.14)):
        s.disc(x, y, r, TEAL)
    s.box(2.16, -0.44, 2.84, -0.27, TEAL, 0.08)
    s.pie(2.42, 1.22, 0.42, 180, 360, CORAL)
    s.poly([*wave(0, 3, 1.24, 0.05, 0.6), (3, 2), (0, 2)], TEAL)
    s.line(wave(-0.1, 3.1, 1.62, 0.05, 0.6, phase=1.5), 0.05, CREAM)
    s.poly([*wave(0, 3, 1.80, 0.05, 0.6, phase=0.6), (3, 2), (0, 2)], NAVY)
    s.poly([(0.55, 1.14), (2.15, 1.14), (1.84, 1.52), (0.82, 1.52)], BROWN)
    s.box(0.55, 1.12, 2.15, 1.21, MUSTARD)
    s.box(1.30, 0.14, 1.36, 1.14, NAVY)
    s.poly([(1.40, 0.22), (1.40, 1.02), (2.06, 1.02)], CORAL)
    s.poly([(1.26, 0.30), (1.26, 1.02), (0.70, 1.02)], NAVY)
    s.poly([(1.36, 0.14), (1.36, 0.02), (1.62, 0.08)], MUSTARD)
    for x, y in ((0.30, 0.42), (0.58, 0.26), (2.52, 0.42)):
        s.line([(x - 0.10, y - 0.05), (x, y), (x + 0.10, y - 0.05)], 0.035, NAVY)
    return s.done()


def teapot():
    s = Sheet(MUSTARD)
    s.line([(1.50, -1.0), (1.50, -0.66)], 0.04, BROWN)  # lamp
    s.pie(1.50, -0.34, 0.34, 180, 360, CORAL)
    s.disc(1.50, -0.32, 0.09, CREAM)
    s.box(0.10, -0.24, 0.94, -0.15, BROWN)  # shelves
    s.box(2.08, -0.24, 2.92, -0.15, BROWN)
    s.box(0.22, -0.58, 0.52, -0.24, TEAL, 0.05)
    s.ring(0.56, -0.42, 0.11, 0.04, TEAL)
    s.box(0.70, -0.74, 0.86, -0.24, NAVY, 0.03)
    s.poly([(2.18, -0.52), (2.50, -0.52), (2.44, -0.24), (2.24, -0.24)], CORAL)
    s.line([(2.34, -0.52), (2.34, -0.80)], 0.035, TEAL)
    s.disc(2.26, -0.74, 0.09, TEAL, 0.05)
    s.disc(2.43, -0.82, 0.09, TEAL, 0.05)
    s.disc(2.72, -0.38, 0.14, CREAM)
    for x in np.arange(0.25, 3, 0.5):
        for y in (0.22, 0.72, 1.22):
            s.disc(x, y, 0.05, CREAM)
    s.box(0, 1.60, 3, 2, CORAL)
    for x in np.arange(0, 3, 0.3):
        s.box(x, 1.74, x + 0.15, 1.88, CREAM)
    s.ring(2.28, 0.98, 0.36, 0.11, NAVY)
    s.poly([(0.98, 1.24), (0.34, 0.64), (0.52, 0.52), (1.12, 0.86)], NAVY)
    s.disc(1.58, 1.08, 0.70, NAVY, 0.56)
    s.box(1.18, 1.56, 1.98, 1.66, NAVY, 0.03)
    s.disc(1.58, 0.56, 0.36, TEAL, 0.12)
    s.disc(1.58, 0.38, 0.09, CORAL)
    s.line(wave(0.98, 2.18, 1.10, 0.08, 0.4), 0.07, CREAM)
    for x in (1.22, 1.58, 1.94):
        s.disc(x, 1.34, 0.07, MUSTARD)
    for k in (0, 1):
        t = np.linspace(0, 1, 30)
        s.line(list(zip(0.32 + 0.17 * k + 0.05 * np.sin(8 * t), 0.44 - 0.36 * t)), 0.045, CREAM)
    return s.done()


def whale():
    s = Sheet(TEAL)
    s.disc(0.52, -0.52, 0.30, CREAM)  # moon
    s.disc(0.64, -0.60, 0.25, TEAL)
    for side in (-1, 1):  # spout
        a = np.linspace(0, np.pi, 24)
        s.line(list(zip(1.50 + side * (0.20 - 0.20 * np.cos(a)), -0.34 - 0.30 * np.sin(a))), 0.07, CREAM)
    s.line([(1.50, 0.02), (1.50, -0.36)], 0.08, CREAM)
    for x, y, r in ((2.34, -0.66, 0.16), (2.70, -0.34, 0.11)):
        a = np.arange(10) * np.pi / 5 - np.pi / 2
        k = np.where(np.arange(10) % 2, 0.42, 1.0) * r
        s.poly(list(zip(x + k * np.cos(a), y + k * np.sin(a))), MUSTARD)
    s.poly([*wave(0, 3, 1.50, 0.06, 0.75), (3, 2), (0, 2)], NAVY)
    s.line(wave(-0.1, 3.1, 1.80, 0.05, 0.75, phase=2.0), 0.05, TEAL)
    s.disc(0.42, 0.38, 0.22, MUSTARD)
    tail = [(2.30, 1.1), (2.60, 0.52), (2.34, 0.34), (2.68, 0.42), (2.92, 0.24), (2.80, 0.58), (2.66, 1.3)]
    s.poly(tail, CORAL)
    s.pie(1.50, 1.08, 1.0, 180, 360, CORAL)
    s.poly([(0.50, 1.06), (2.62, 1.06), (2.36, 1.44), (0.80, 1.46)], CORAL)
    s.poly([(0.52, 1.14), (1.72, 1.20), (1.50, 1.46), (0.80, 1.46)], CREAM)
    for x in (0.86, 1.10, 1.34):
        s.line([(x, 1.22), (x + 0.03, 1.42)], 0.03, BROWN)
    s.disc(0.92, 0.92, 0.08, CREAM)
    s.disc(0.92, 0.92, 0.045, NAVY)
    for side in (-1, 1):
        t = np.linspace(0, 1, 20)
        s.line(list(zip(1.5 + side * 0.24 * np.sin(1.6 * t), 0.05 + 0.03 * np.cos(9 * t))), 0.06, CREAM)
    s.poly([(1.70, 1.12), (2.08, 1.20), (1.80, 1.50)], BROWN)
    return s.done()


PICTURES = (train, fish, snail, boat, teapot, whale)
TARGET = 0


@lru_cache(maxsize=None)
def picture(i):
    return PICTURES[i]()


@lru_cache(maxsize=1)
def beech():
    rng = np.random.default_rng(11)
    n = PX
    fibre = gaussian_filter(rng.normal(size=(n, n)), (1.0, 26), mode="wrap")
    cloud = gaussian_filter(rng.normal(size=(n, n)), (14, 60), mode="wrap")
    fleck = gaussian_filter((rng.random((n, n)) > 0.996).astype(float), (0.7, 3.0), mode="wrap")
    tone = 1 + 0.035 * fibre / fibre.std() + 0.03 * cloud / cloud.std() - 0.9 * fleck
    return np.clip(np.array([226, 186, 138]) * tone[..., None], 0, 255).astype(np.uint8)


def label(i, slot, turn, margin=0.07):
    """Printed paper square on a beech face. Slots count from the top left, quarter turns anticlockwise."""
    row, col = divmod(slot, 3)
    tile = picture(i)[row * PX : (row + 1) * PX, col * PX : (col + 1) * PX]
    face = beech().copy()
    m = round(margin * PX)
    inner = Image.fromarray(tile).resize((PX - 2 * m,) * 2, Image.Resampling.LANCZOS)
    mask = Image.new("L", inner.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, inner.width - 1, inner.height - 1), radius=6, fill=255)
    out = Image.fromarray(face)
    out.paste(inner, (m, m), mask)
    return np.rot90(np.asarray(out), turn)
