"""Identify verified inputs from the Sandrone production history (README, fig. 1).

A neutral render cannot establish provenance: the 15, 28 and 104-layer stages
are pixel-identical. Pin both the source assets and the actual imported stack.
"""

from __future__ import annotations

from hashlib import file_digest, sha256
import json
from pathlib import Path
from struct import pack

from flow_ingest import _read_manifest

MASTER = Path(__file__).resolve().parents[1] / "05_Artwork" / "Sandrone.psd"
_MASTER_SHA = "a1b4e0faceaa21c9121cdcb5b867b911fd443214d1d193b6eca1c285783e5656"

# (imported layer count, file or Flow manifest digest) -> provenance for the UI
_SOURCES = {
    (
        0,
        "ee2dddad54e80661658f8e394edde783d6bd6548ae4d8ae8bbeb824d5c0abe78",
    ): "桑多涅原画",
    (
        12,
        "46518e3783f0f2ea7d4b050d033a5162e58a6af36693916c1edb1e9e9297ce0f",
    ): "桑多涅 Flow 12 层 PSD",
    (
        12,
        "8b13ba51eb5c398648ccf05a0228a3b2cbac72262fb07b7502bdcde0a0a1e9e4",
    ): "桑多涅 Flow 主图 12 层",
    (
        15,
        "c58aa887ace126628247c9311fe2ca637dbf87daa49dc5b545cb1f827ade94f0",
    ): "桑多涅 Flow 主图与双眼 15 层",
    (
        28,
        "adbb666e0c9f8ddceef258dd48bf0bf1d0d578080409baf70128c7efd5a5ff83",
    ): "桑多涅 28 层细分稿",
}

# The unmodified actor extract and the Flow PSD share a stack despite relabeling.
_STACKS = {
    12: "7fc834afaa71090a1fa664aaf36133adfe744029e0e14d84985cfc794e2dd6a2",
    15: "0a55f162613f9bed79c67930690c23a747f945d548717940a3046076661fb6e5",
    28: "d74e93cea4ab538bd086f991521374c9abc08b38975e371a794ffa22f51c6f6f",
}


def _sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def master_version() -> str:
    """Track edits and removals in the build cache, even if no linkage is possible."""
    try:
        return _sha(MASTER)
    except OSError:
        return "0" * 64


def _flow_sha(path):
    # Include the original combined eye layer that load_flow replaces, and
    # unscaled eye exports. The bridge strips the editor URL and repacks JSON.
    actor = path / "actor" if (path / "actor").is_dir() else path
    folders = [actor]
    if (path / "eyes").is_dir():
        folders.append(path / "eyes")
    manifests = []
    for folder in folders:
        root, meta, _, rows = _read_manifest(folder)
        meta.pop("url", None)
        for row in rows:
            for field in ("file", "nativeFile"):
                if field in row:
                    asset = (root / row[field]).resolve()
                    if not asset.is_relative_to(root) or not asset.is_file():
                        return None
                    row[field] = _sha(asset)
        manifests.append(meta)
    return sha256(
        json.dumps(manifests, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _stack_sha(original):
    h = sha256()
    for layer in original:
        image = layer["image"]
        h.update(pack(">iiii?", layer["x"], layer["y"], *image.size, layer["visible"]))
        h.update(image.tobytes())
    return h.hexdigest()


def match_source(path: Path, original: list[dict]) -> str | None:
    """Describe an exact source match. No input layers are modified or replaced."""
    count = len(original)
    if count and count not in _STACKS:
        return None
    try:
        digest = _flow_sha(path) if path.is_dir() else _sha(path)
    except (OSError, TypeError, ValueError):
        return None
    name = _SOURCES.get((count, digest))
    if not name or (count and _stack_sha(original) != _STACKS[count]):
        return None
    return name if master_version() == _MASTER_SHA else None
