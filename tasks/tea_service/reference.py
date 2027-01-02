"""Open-loop Franka waypoints. Positions and total jaw widths below are in mm."""


def move(*points):
    return dict(tool="move_xyzyaw", points=[[x / 1000, y / 1000, z / 1000, yaw] for x, y, z, yaw in points])


def grip(mm):
    return dict(tool="gripper", width=mm / 1000)


def actions():

    # Turn the teapot by its narrow shoulders.
    yield move((-9.6, 20.5, 209, -11.77), (-9.6, 20.5, 121, -11.77))
    yield grip(47)
    yield move(
        (-9.6, 20.5, 209, -11.77),
        (-32, 37, 200, -88),
        (-12.8, 22, 209, -180),
        (-12.8, 22, 123, -180),
    )
    yield grip(80)
    yield move((-12.8, 22, 209, -180))

    # Park the front cup to the left to clear a path for the notebook.
    yield grip(47)
    yield move((113.92, -157.46, 228, -42.83), (113.92, -157.46, 92, -42.83))
    yield grip(0)
    yield move((113.92, -157.46, 228, -42.83), (-416, -59, 228, 0), (-416, -59, 95, 0))
    yield grip(47)
    yield move((-416, -59, 228, 0))

    # Carry a cup by the rim to the back left.
    yield grip(47)
    yield move((224.34, 117.06, 228, -77.2), (224.34, 117.06, 92, -77.2))
    yield grip(0)
    yield move((224.34, 117.06, 228, -77.2), (-227.8, 249.75, 228, 0), (-227.8, 249.75, 95, 0))
    yield grip(47)
    yield move((-227.8, 249.75, 228, 0))

    # Put the far right cup in the other back position.
    yield grip(47)
    yield move((466.36, -121.31, 228, -149.96), (466.36, -121.31, 92, -149.96))
    yield grip(0)
    yield move((466.36, -121.31, 228, -149.96), (264.7, 239.06, 228, 0), (264.7, 239.06, 95, 0))
    yield grip(47)
    yield move((264.7, 239.06, 228, 0))

    # Move the pen clear of the notebook path.
    yield move((-143.2, -168, 205, -66.83), (-143.2, -168, 12.5, -66.83))
    yield grip(3)
    yield move(
        (-143.2, -168, 205, -66.83),
        (-225, -201, 201, 0),
        (-324, -181, 205, 60),
        (-324, -181, 14, 60),
    )
    yield grip(55)
    yield move((-324, -181, 205, 60))

    # Push the book down, pivot it at the short edge and slide it left.
    yield grip(80)
    yield move((363, 165, 187, -58), (441, 235, 122, -90), (441, 235, 14, -90))
    yield move((441, 34, 14, -90))
    yield move((441, 35, 115, -90))
    yield move((569, -23, 109, 0), (569, -23, 14, 0))
    yield move(
        (562, -23.5, 14, 0.0),
        (522.65, -4.27, 14, 12.86),
        (480.01, 5.72, 14, 25.71),
        (436.22, 5.97, 14, 38.57),
        (393.46, -3.53, 14, 51.43),
        (353.9, -22.31, 14, 64.29),
        (319.5, -49.42, 14, 77.14),
        (292, -83.5, 14, 90.0),
    )
    yield move((309, -76, 116, 90), (385, -176, 115, 0), (385, -176, 14, 0))
    yield move((274, -192, 14, 0), (135, -205, 14, 0), (-54, -209, 14, 0))
    yield move((-54, -209, 190, 0))

    # Line up the pen with the book.
    yield move((-323.5, -181.6, 211, 60.1), (-323.5, -181.6, 12.5, 60.1))
    yield grip(2)
    yield move((-323.5, -181.6, 211, 60.1), (13.7, -196.5, 211, 90), (13.7, -196.5, 14, 90))
    yield grip(49)
    yield move((13.7, -196.5, 211, 90))

    # Bring the remaining cup to the near right.
    yield grip(47)
    yield move((-421.73, -48.61, 228, -2.2), (-421.73, -48.61, 92, -2.2))
    yield grip(0)
    yield move((-421.73, -48.61, 228, -2.2), (251.1, -142.4, 228, 0), (251.1, -142.4, 95, 0))
    yield grip(47)
    yield move((251.1, -142.4, 228, 0))
    yield dict(tool="move_j", points=[[0.68, -0.4, 0, -2, 0, 1.6, 0.7853982]])
