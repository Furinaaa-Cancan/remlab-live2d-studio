"""Rest-space depth of the crown, scallops, and bow anchors, projected about a common head pivot."""

import numpy as np
from scipy.interpolate import PchipInterpolator

# Depth falls from the central emblem, past the white wings, into the bows.
# Shared coordinates on the seam keep the hairline and scallops together.
section = PchipInterpolator(
    [0, 55, 91, 139, 177, 210, 243, 281, 380], [119, 116, 102, 77, 44, 19, 4, -7, -15]
)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def arc(p, x, y):
    dx = x - 482.0
    dy = y - 333.0
    r = np.abs(dx)
    z = section(r) - 26 * (1 - ease(y, 2, 124)) - 15 * ease(y, 229, 407)
    # The forward edge of the wings and the ends of the bows are on different
    # radii. This retains a nearly planar central rhombus at oblique angles.
    z += 6 * np.exp(-(((r - 147) / 38) ** 2) - ((y - 128) / 59) ** 2)
    yaw = 0.34 * p.u
    pitch = 0.213 * p.v
    s, c = np.sin(yaw), np.cos(yaw)
    a, b = np.sin(pitch), np.cos(pitch)
    # Split the pitch about the yaw so the upper tip travels with the hair part.
    z1 = z * np.cos(pitch * 0.25) + dy * np.sin(pitch * 0.25)
    projected_x = c * dx + s * z1
    projected_y = b * dy - a * (z * c - 0.75 * s * dx)
    # Weak perspective, relative to the original frontal projection.
    depth = (c * z - s * dx) * b + a * dy
    scale = 1 + (depth - z) / 3480
    return 482 + 3 * p.u + scale * projected_x, 333 + 2 * p.v + scale * projected_y


def link_to_hair(x, y):
    top = 1 - ease(y, 152, 310)
    side = ease(abs(x - 482), 132, 206) * (1 - ease(y, 394, 496))
    return top + (1 - top) * side
