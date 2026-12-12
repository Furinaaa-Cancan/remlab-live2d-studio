"""Pack the model directly in memory. All vertex data uses little-endian arrays."""

import base64
from io import BytesIO

import numpy as np
from PIL import Image

from wind import modes


def encode_png(raw):
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG")
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def layer(name, scope, texture, grid):
    buf, vec = texture
    ny, nx = vec.shape[:2]
    if grid.shape != (9, ny, nx, 2) or not np.isfinite(grid).all():
        raise ValueError(f"Invalid pose grid for {name}")
    image = buf.copy()
    image[:, :, :3] /= np.maximum(0.00001, image[:, :, 3:])
    image[:, :, 3] *= 255
    raw = BytesIO()
    Image.fromarray(np.clip(image + 0.5, 0, 255).astype("uint8")).save(
        raw, format="PNG"
    )
    result = dict(
        image=encode_png(raw.getvalue()),
        poses=base64.b64encode(grid.astype("<f4", copy=False).tobytes()).decode(
            "ascii"
        ),
        nx=nx,
        ny=ny,
        name=name,
        scope=scope,
    )
    fields = modes(name, vec)
    if fields:
        packed = np.stack(list(fields.values())).tobytes()
        result.update(
            modes=list(fields), field=base64.b64encode(packed).decode("ascii")
        )
    return result
