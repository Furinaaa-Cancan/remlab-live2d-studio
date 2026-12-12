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


def outline(cel):
    """Measure the exported 1/16-unit paths, not the pre-smoothing depth mask."""
    import cv2

    i = 1
    polygons = []
    for _ in range(cel[0]):
        end = i + 1 + 2 * int(cel[i])
        polygons.append(cel[i + 1:end].reshape(-1, 2).astype(np.float32) / 16)
        i = end
    areas = [cv2.contourArea(p) for p in polygons]
    return {"area": round(max(areas), 2), "loops": len(areas) - 1}
