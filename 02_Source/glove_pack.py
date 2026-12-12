"""Trace animated 2D glove cels from the original projected hand performance.
Visibility is solved here once. The viewer receives no hand mesh or depth values.
"""

from concurrent.futures import ThreadPoolExecutor
import cv2
from numba import njit
from scipy.sparse import csr_matrix

import base64
from collections import defaultdict
from pathlib import Path

import numpy as np
import glove_fist
import glove_turn
import hand_select
from wrist_stabilize import stabilize


def _encode(array, dtype):
    return base64.b64encode(np.asarray(array, dtype=dtype).tobytes()).decode("ascii")


def _surface(tri, kind, axis):
    # Split each face once. Store the subdivision stencil, not 635 dense meshes.
    edges, neighbors = defaultdict(list), defaultdict(set)
    for a, b, c in tri:
        for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
            edges[tuple(sorted((i, j)))].append(k)
            neighbors[i].add(j)
            neighbors[j].add(i)
    border = defaultdict(list)
    for (i, j), across in edges.items():
        if len(across) == 1:
            border[i].append(j)
            border[j].append(i)
    ids, weights, ends = [], [], []

    def stencil(indices, coeff):
        ids.extend(indices)
        weights.extend(coeff)
        ends.append(len(ids))
        return len(ends) - 1

    for i in range(len(axis)):
        if i in border:
            stencil([i, *border[i]], [0.75, 0.125, 0.125])
        else:
            n = len(neighbors[i])
            stencil([i, *neighbors[i]], [0.625, *([0.375 / n] * n)])
    mid = {}
    for (a, b), across in edges.items():
        if len(across) == 2:
            m = stencil([a, b, *across], [0.375, 0.375, 0.125, 0.125])
        else:
            m = stencil([a, b], [0.5, 0.5])
        mid[a, b] = mid[b, a] = m
    # Close the cut through the forearm. Other open edges belong to gold inlays.
    ring = [i for i in border if axis[i] < 0]
    center = stencil(ring, [1 / len(ring)] * len(ring))
    faces = [[], [], []]
    for (a, b, c), k in zip(tri, kind):
        x, y, z = mid[a, b], mid[b, c], mid[c, a]
        faces[k].extend((a, x, z, b, y, x, c, z, y, x, y, z))
        if k == 2:
            for i, j, h in ((a, b, x), (b, c, y), (c, a, z)):
                if i in ring and j in ring:
                    faces[2].extend((j, h, center, h, i, center))
    assert len(ring) == 12 and max(len(ends), len(ids)) < 65536
    stencil_matrix = csr_matrix(
        (np.array(weights, np.float32), ids, [0, *ends]), shape=(len(ends), len(axis))
    )
    triangles = np.asarray(sum(faces, []), np.int32).reshape(-1, 3)
    materials = np.repeat(np.array([1, 2, 1], np.uint8), [len(f) // 3 for f in faces])
    return stencil_matrix, triangles, materials


@njit(nogil=True)
def _visible(pts, triangles, materials, height, width):
    """Resolve frontmost faces and trace only the depth jumps inside a hand."""
    z = np.full((height, width), 1.0e6, np.float32)
    fill = np.zeros((height, width), np.uint8)
    for i in range(len(triangles)):
        ia, ib, ic = triangles[i]
        ax, ay, az = pts[ia]
        bx, by, bz = pts[ib]
        cx, cy, cz = pts[ic]
        det = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if det >= -0.00001:
            continue
        for y in range(int(np.ceil(min(ay, by, cy))), int(max(ay, by, cy)) + 1):
            for x in range(int(np.ceil(min(ax, bx, cx))), int(max(ax, bx, cx)) + 1):
                u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / det
                v = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / det
                if u < -0.00002 or v < -0.00002 or u + v > 1.00002:
                    continue
                value = az + (bz - az) * u + (cz - az) * v
                if value < z[y, x]:
                    z[y, x] = value
                    fill[y, x] = materials[i]
    return fill, _creases(fill, z)


@njit(nogil=True)
def _creases(fill, z):
    height, width = fill.shape
    interior = np.zeros_like(fill)
    # A jump in visibility draws the front finger over the fingers underneath.
    # Flat surfaces and UV seams must not receive lines.
    for y in range(height - 1):
        for x in range(width - 1):
            if fill[y, x] != 1:
                continue
            d = z[y, x]
            if (fill[y + 1, x] == 1 and abs(z[y + 1, x] - d) > 4.8) or (
                fill[y, x + 1] == 1 and abs(z[y, x + 1] - d) > 4.8
            ):
                interior[y, x] = 255
    return interior


def _paths(mask, origin, scale, epsilon, minimum, strokes=False):
    result = []

    def emit(points):
        if cv2.arcLength(points, not strokes) < minimum * scale:
            return
        xy = cv2.approxPolyDP(points, epsilon * scale, not strokes).reshape(-1, 2)
        if len(xy) < (2 if strokes else 3):
            return
        q = np.rint(16 * (xy / scale + origin)).astype("<i2")
        result.append(np.r_[np.int16(len(q)), q.ravel()])

    if not strokes:
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            emit(contour)
        return result

    # Sample each seam in hand coordinates. Join subpixel breaks, then follow
    # a single centre stroke through the visible finger overlap and its forks.
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components, dijkstra

    pixels = (
        cv2.resize(mask, None, fx=1 / scale, fy=1 / scale, interpolation=cv2.INTER_AREA)
        > 0
    )
    y, x = np.nonzero(pixels)
    if len(x) < minimum:
        return result
    xy = np.column_stack((x, y)).astype(np.float32)
    a, b = cKDTree(xy).query_pairs(2.5, output_type="ndarray").T
    d = np.linalg.norm(xy[a] - xy[b], axis=1)
    width = cv2.distanceTransform(pixels.astype("uint8"), cv2.DIST_L2, 3)[y, x]
    cost = d * (1 + 2 / (width[a] + width[b])) + 1.5 * (d > 1.5)
    graph = csr_matrix((cost, (a, b)), shape=(len(x), len(x)))
    graph = graph + graph.T
    count, labels = connected_components(graph)
    for i in range(count):
        idx = np.flatnonzero(labels == i)
        if len(idx) < minimum or np.linalg.norm(np.ptp(xy[idx], axis=0)) < minimum:
            continue
        segment = graph[idx][:, idx]
        used = [np.argmax(dijkstra(segment, indices=0))]
        while True:
            dist, prev, _ = dijkstra(
                segment, indices=used, min_only=True, return_predecessors=True
            )
            last = np.argmax(dist)
            if dist[last] < minimum:
                break
            branch = [last]
            while prev[branch[-1]] >= 0:
                branch.append(prev[branch[-1]])
            used.extend(branch[:-1])
            line = xy[idx[branch]]
            if np.linalg.norm(np.ptp(line, axis=0)) >= minimum:
                emit((line + 0.5) * float(scale) - 0.5)
    return result


def _raster(inputs, sampling=1):
    pts, tri, mat, screen_scale = inputs
    pts = pts.copy()
    # Keep the silhouette operation fully inside the raster.
    sc = 3.25 * screen_scale * sampling
    origin = np.floor(pts[:, :2].min(axis=0)) - 8
    pts[:, :2] = (pts[:, :2] - origin) * sc
    width, height = np.ceil(pts[:, :2].max(axis=0) + 8 * sc).astype(int)
    return pts, tri, mat, height, width, origin, sc


def _trace(inputs, rendered=None, sampling=1):
    pts, tri, mat, height, width, origin, sc = _raster(inputs, sampling)
    screen_scale = inputs[3]
    if rendered is None:
        fill, occlusion = _visible(pts, tri, mat, height, width)
    else:
        fill, depth = rendered
        if fill.shape != (height, width) or depth.shape != fill.shape:
            raise ValueError("Blender raster and sleeve projection disagree")
        occlusion = _creases(fill, depth)

    def disk(r):
        return cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (round(sc * r) * 2 + 1,) * 2
        )

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * round(2 * sampling) + 1,) * 2)
    trim = cv2.morphologyEx(
        (fill == 2).astype("uint8"), cv2.MORPH_CLOSE, kernel, iterations=2
    )
    trim = cv2.morphologyEx(trim, cv2.MORPH_OPEN, kernel)
    # Ignore detached slivers of trim seen through a folded finger.
    islands, _ = cv2.findContours(trim, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(islands) > 1:
        for island in islands:
            if (
                min(cv2.minAreaRect(island)[1]) < 2.5 * sc
                and cv2.arcLength(island, True) < 40 * sc
            ):
                cv2.drawContours(trim, [island], -1, 0, cv2.FILLED)
    # Keep the two edges of open finger webs near the projected contour.
    # A larger closing radius only applies inside the fist, where tiny
    # enclosed gaps pop in and out as fingers cross in depth.
    def silhouette(radius):
        exterior = (fill > 0).astype("uint8")
        if radius:
            exterior = cv2.morphologyEx(exterior, cv2.MORPH_CLOSE, disk(radius))
        full = cv2.morphologyEx(exterior, cv2.MORPH_CLOSE, disk(5.6))
        cv2.floodFill(exterior, None, (0, 0), 2)
        full[exterior == 2] = 0
        full = cv2.morphologyEx(full, cv2.MORPH_OPEN, disk(1.8))
        blurred = cv2.GaussianBlur(full.astype("float32"), (0, 0), sc * 1.05)
        return (blurred > 0.5).astype("uint8")

    # Compare enclosed gaps with the outside of the original depth mask.
    # Keep genuine finger contacts and reject gaps too narrow for the ink.
    def background(mask):
        flood = (mask > 0).astype("uint8")
        cv2.floodFill(flood, None, (0, 0), 2)
        return flood

    threshold = 50 * sc**2  # Area in local glove units, scaled to pixels.

    def fits_ink(paths, outside):
        # Simplification and 1/16-unit quantization change narrow web widths.
        # Test the exported polygons at 2x, not the pre-trace mask.
        polygons = [
            np.rint((p[1:].reshape(-1, 2) / 16 - origin) * (2 * sc)).astype(np.int32)
            for p in paths
        ]
        raster = np.zeros((2 * height, 2 * width), np.uint8)
        cv2.fillPoly(raster, polygons, 1)
        distance = cv2.distanceTransform(1 - raster, cv2.DIST_L2, 5)
        # gloves.js stroke half-width, plus a second check with 10% margin.
        radius = 2 * sc * 1.01 / np.sqrt(screen_scale)
        for r in (radius, 1.1 * radius):
            enclosed = background(distance <= r)[::2, ::2] == 0
            if np.count_nonzero(enclosed & outside) >= threshold:
                return False
        return True

    body = None
    full = silhouette(1.8)
    holes = background(full) == 0
    if holes.any():
        outside = background(fill) == 2
        if np.count_nonzero(holes & outside) >= threshold:
            candidate = silhouette(0)
            paths = _paths(candidate, origin, sc, 0.4, 8)
            if paths and fits_ink(paths, outside):
                full = candidate
                body = paths
    # Replace hairline gaps inside a fist by a crease, leaving V/open fingers apart.
    occlusion[fill == 0] = 255
    occlusion[cv2.erode(full, disk(1.7)) == 0] = 0
    occlusion[cv2.dilate(trim, kernel) > 0] = 0
    shapes = [
        body if body is not None else _paths(full, origin, sc, 0.4, 8),
        _paths(trim, origin, sc, 0.44, 13),
        _paths(occlusion, origin, sc, 0.92, 11, strokes=True),
    ]
    if not shapes[0]:
        raise ValueError("Empty hand outline")
    return np.concatenate(
        [item for group in shapes for item in [np.array([len(group)], "<i2"), *group]]
    )


def _socket(inputs):
    """Visible proximal glove only. Fingers crossing a bent wrist stay in front."""
    points, tri, region, k = inputs
    pts = points.copy()
    scale = 2.25 * k
    origin = np.floor(pts[:, :2].min(axis=0)) - 5
    pts[:, :2] = (pts[:, :2] - origin) * scale
    width, height = np.ceil(pts[:, :2].max(axis=0)).astype(int) + 10
    mask, _ = _visible(pts, tri, region, height, width)
    # Cover the ink stroke at the open end of the wrist.
    joint = cv2.dilate(
        (mask == 1).astype("uint8"),
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)),
    )
    paths = _paths(joint, origin, scale, 0.42, 5)
    return np.concatenate([np.array([len(paths)], "<i2"), *paths])


def surfaces(path, arms, indexes, selection, hand):
    """Bind the open hand ring to the actual centre of the sleeve opening.
    The sleeve correction fades before the first row of finger joints.
    """

    with np.load(path) as g:
        verts, wrists = g["verts"], g["wrist"]
        for s, weld in enumerate(g["weld"]):
            _, keep = np.unique(weld, return_index=True)
            tri = weld[g["tri"][s]]
            kind = g["kind"][s].copy()
            rgb = g["rgb"][s].astype(float)
            kind[(kind == 1) & (rgb[:, 0] - rgb[:, 2] < 10)] = 0
            project, faces, materials = _surface(tri, kind, g["axis"][s, keep])
            wrist = wrists[:, s, None]
            points = verts[:, s, keep] - wrist
            axis = g["axis"][s, keep]
            stabilize(points, axis)
            if selection.fists[s]:
                glove_fist.articulate(points, hand[:, s], tri, s)
            glove_turn.rotate(points, wrists[:, s], selection.turns[:, s])
            rim = axis < -0.016
            direction = arms[:, s, 2:4] - arms[:, s, :2]
            # Extend the hidden wrist inside the silk, beyond the near lip.
            # Compress the cut ring axially, keeping the full transverse width.
            k = arms[:, s, 4:5]
            unit = direction / np.linalg.norm(direction, axis=1, keepdims=True)
            relative = points[:, :, :2] - points[:, rim, :2].mean(axis=1, keepdims=True)
            along = (relative * unit[:, None, :]).sum(axis=2, keepdims=True)
            end = -49 * direction / (346 * k)
            anchor = points[:, rim, :2].mean(axis=1)
            weight = np.clip((0.013 - axis) / 0.029, 0, 1)
            weight = (weight * weight * (3 - 2 * weight))[None, :, None]
            points[:, :, :2] += weight * (
                (end - anchor)[:, None, :] - 0.85 * along * unit[:, None, :]
            )
            residual = (points[:, rim, :2].mean(axis=1) - end) * k
            assert np.max(np.abs(residual)) < 0.005
            region = np.where(
                (project @ axis)[faces].mean(axis=1) < 0.009, 1, 2
            ).astype("uint8")
            # Depth is consumed by the offline occlusion test only.
            points[..., 2] *= 960 / wrist[..., 2]
            inputs = [
                (project @ points[i], faces, materials, arms[i, s, 4]) for i in indexes
            ]
            yield inputs, region


def pack(path, arms, frames=None, *, selection=None, hand=None):
    if hand is None or selection is None:
        with np.load(Path(path).with_name("关节.npz")) as joints:
            if hand is None:
                hand = joints["hand"]
            if selection is None:
                selection = hand_select.evaluate(path, hand, joints["elbow"], arms)
    indexes = list(range(len(hand)) if frames is None else frames)
    hands = []
    for s, (inputs, region) in enumerate(surfaces(path, arms, indexes, selection, hand)):
        first = _trace(inputs[0])
        with ThreadPoolExecutor(max_workers=5) as pool:
            cels = [first, *pool.map(_trace, inputs[1:])]
            masks = list(
                pool.map(_socket, [(p, tri, region, k) for p, tri, _, k in inputs])
            )
        for i, n in enumerate(indexes):
            if (s, n) in selection.rendered:
                from hand_quality import silhouette_delta

                candidate = selection.rendered[s, n]
                if not silhouette_delta(cels[i], candidate)["safe"]:
                    raise ValueError(f"Unsafe Blender silhouette at {'RL'[s]}{n}")
                cels[i] = candidate
        seams = np.cumsum([0] + [len(c) for c in masks])
        offsets = np.cumsum([0] + [len(c) for c in cels])
        hands.append(dict(
            starts=offsets.tolist(),
            xy=_encode(np.concatenate(cels), "<i2"),
            cuff=dict(starts=seams.tolist(), xy=_encode(np.concatenate(masks), "<i2")),
        ))
    return hands
