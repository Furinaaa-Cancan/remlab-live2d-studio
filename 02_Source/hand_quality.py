"""Motion and surface measurements for offline triage. No browser or Blender."""

import numpy as np
from scipy.spatial import cKDTree

import glove_turn


def acceleration(points):
    """Wrist-relative RMS acceleration in source px; row 0 is frame 1."""
    second = np.diff(points[..., :2], n=2, axis=0)
    return np.sqrt(np.mean(np.sum(second**2, axis=-1), axis=1))


def wrist_angle(joints, elbow, turns):
    xyz = glove_turn._camera(joints)
    forearm = xyz[:, 0] - glove_turn._camera(elbow)
    palm = np.einsum("ni,nij->nj", xyz[:, 9] - xyz[:, 0], turns)
    lengths = np.linalg.norm(forearm, axis=-1) * np.linalg.norm(palm, axis=-1)
    cosine = (forearm * palm).sum(-1) / np.maximum(lengths, 1e-12)
    return np.degrees(np.arccos(np.clip(cosine, -1, 1)))


def crossings(xyz, faces):
    """Count non-adjacent triangle pairs with a transverse edge/face crossing."""
    triangles = xyz[faces]
    centres = triangles.mean(axis=1)
    radius = np.linalg.norm(triangles - centres[:, None], axis=-1).max()
    i, j = cKDTree(centres).query_pairs(2 * radius, output_type="ndarray").T
    separate = ~(faces[i, :, None] == faces[j, None, :]).any(axis=(1, 2))
    a, b = triangles[i[separate]], triangles[j[separate]]

    def pierces(edges, target):
        start = edges[:, :, None]
        end = np.roll(start, 1, axis=1)
        normal = np.cross(target[:, 1] - target[:, 0], target[:, 2] - target[:, 0])
        heights = ((edges - target[:, :1]) * normal[:, None]).sum(-1)
        straddle = heights * np.roll(heights, 1, axis=1) < 0
        vectors = target[:, None] - start
        signs = (np.cross(vectors, np.roll(vectors, 1, axis=2)) * (end - start)).sum(-1)
        inside = (signs > 0).all(axis=2) | (signs < 0).all(axis=2)
        return (straddle & inside).any(axis=1)

    return int(np.count_nonzero(pierces(a, b) | pierces(b, a)))


def paths(cel):
    """Decode the same three 1/16-unit path groups as gloves.js."""
    i = 0
    for minimum in (3, 3, 2):
        count = int(cel[i])
        i += 1
        group = []
        for _ in range(count):
            n = int(cel[i])
            if n < minimum:
                raise ValueError("Invalid hand path length")
            end = i + 1 + 2 * n
            group.append(cel[i + 1:end].reshape(n, 2).astype(np.float32) / 16)
            i = end
        if count < 0:
            raise ValueError("Invalid hand path count")
        yield group
    if i != len(cel):
        raise ValueError("Trailing hand data")


def silhouette_delta(reference, candidate):
    """Compare projected body, holes and trim at twice local resolution."""
    import cv2

    a, b = [list(paths(c)) for c in (reference, candidate)]
    points = np.concatenate(a[0] + b[0])
    origin = points.min(0)
    size = tuple(np.ceil(np.ptp(points, axis=0)[::-1] * 2).astype(int) + 2)

    def mask(polygons):
        im = np.zeros(size, np.uint8)
        if polygons:
            cv2.fillPoly(im, [np.rint(2 * (p - origin)).astype(np.int32) for p in polygons], 1)
        return im

    left, right = mask(a[0]), mask(b[0])
    area = max(1, int(left.sum()))
    delta = np.count_nonzero(left ^ right) / area
    trim = np.count_nonzero((mask(a[1]) & left) ^ (mask(b[1]) & right)) / area
    safe = (len(a[0]) == len(b[0]) and delta < .025 and trim < .015
            and bool(a[2]) == bool(b[2]))
    return dict(body=round(delta, 6), trim=round(trim, 6), safe=safe)
