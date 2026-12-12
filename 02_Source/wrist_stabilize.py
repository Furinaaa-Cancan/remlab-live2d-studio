"""Remove isolated wrist flips before sleeve binding and cel tracing."""

import numpy as np


def stabilize(points, axis):
    """Repair a one-frame wrist inversion in place. Return the same array.

    points are wrist-relative (pixel x, pixel y, source z). Use only the
    projected wrist band to detect outliers, before any sleeve correction.
    """
    band = points[:, np.abs(axis) < 0.015, :2]
    past, now, future = band[:-2], band[1:-1], band[2:]

    def energy(v):
        return np.sum(v * v, axis=(1, 2))

    # Demand a departure by > half a wrist radius and nearly matching
    # neighbors. A rapid sustained turn must pass through untouched.
    err = energy(now - (past + future) * 0.5)
    radius = energy(now)
    bad = (err > 0.25 * radius) & (energy(future - past) < 0.0625 * radius)
    for i in np.flatnonzero(bad) + 1:
        # Taper into the heel of the palm. Leave the fingers exactly intact.
        mask = axis < 0.030
        t = np.clip((0.030 - axis[mask]) / 0.006, 0, 1)[:, None]
        target = (points[i - 1, mask] + points[i + 1, mask]) * 0.5
        points[i, mask] += (target - points[i, mask]) * t * t * (3 - 2 * t)
    return points
