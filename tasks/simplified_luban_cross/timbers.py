"""A solid six-stick cross. Local box bounds and table coordinates in millimetres."""

CY = -55
START = {
    "front": (0, CY - 87, 80),
    "back": (0, CY + 66, 80),
    "saddle": (-185, CY, 18),
    "left": (-154, 106, 18),
    "right": (154, 106, 18),
    "key": (185, CY, 18),
}
GOAL = {
    "front": (0, CY - 20, 80),
    "back": (0, CY + 20, 80),
    "saddle": (0, CY, 60),
    "left": (-20, CY, 78),
    "right": (20, CY, 78),
    "key": (0, CY, 96),
}
# Grain axis and tint of each wooden stick.
WOOD = {
    "front": (2, (161, 73, 43)),
    "back": (2, (93, 52, 36)),
    "saddle": (0, (213, 158, 86)),
    "left": (1, (57, 123, 121)),
    "right": (1, (52, 85, 115)),
    "key": (0, (202, 67, 42)),
}


def cuts(name):
    """Disjoint boxes, with contacts at shared faces. No through pins or hidden supports."""
    w = (-18, 18)
    length = (-80, 80)
    ends = [(-80, -42), (42, 80)]
    if name == "key":
        return [(length, w, w)]
    if name == "saddle":
        return [(length, w, (-18, 0))] + [(end, w, (0, 18)) for end in ends]
    if name in ("front", "back"):
        ext, inside = ((-18, 0), (0, 18)) if name == "front" else ((0, 18), (-18, 0))
        return [(w, ext, length), (w, inside, (-80, -38)), (w, inside, (38, 80))]
    if name not in ("left", "right"):
        raise KeyError(name)
    # The outer rib remains intact. Its shoulders pass outside the vertical sticks.
    ext, inside = ((-18, 0), (0, 18)) if name == "left" else ((0, 18), (-18, 0))
    return [
        (ext, length, (-18, 0)),
        (ext, (-80, -22), (0, 18)),
        (ext, (22, 80), (0, 18)),
        (inside, w, (-18, 0)),
        *((inside, end, w) for end in ends),
    ]
