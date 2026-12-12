"""Offline, single-portrait SAM 3 masks. Masks describe visible pixels and may overlap.

Each input must be a PIL RGB image with any alpha composited before resizing.
Use segment(image, path_to_npz) for generation or load_cache(image, path_to_npz)
for a cache-only lookup. Neither a cache hit nor validation imports PyTorch.
"""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

import numpy as np
from PIL import Image

_MODEL = "facebook/sam3"
_VERSION = 3
# (text prompt, minimum confidence, maximum fraction of face area).
# Resolve the semantic masks in one pass over a shared vision embedding.
_DETAILS = {
    "lashes": ("eyelashes", 0.48, 0.24),
    "iris": ("iris", 0.51, 0.05),
    "pupil": ("pupil", 0.40, 0.011),
    "clip": ("hair clip", 0.62, 0.26),
    "bow": ("ribbon bow", 0.56, 0.52),
    "belt": ("belt", 0.64, 0.38),
    "buckle": ("buckle", 0.64, 0.055),
    "button": ("button", 0.73, 0.027),
    "collar": ("collar", 0.59, 0.68),
    "sleeve": ("sleeve", 0.73, 2.3),
    "cuff": ("cuff", 0.67, 0.6),
    "skirt": ("skirt", 0.46, 2.8),
    "bang": ("bangs", 0.49, 0.88),
}
_KEYS = {
    "full",
    "head",
    "face",
    "hair",
    "eyes",
    "mouth",
    "clothes",
    "brows",
    "hands",
    "arms",
    "ribbon",
    "neck",
    "headdress",
    *_DETAILS,
}
_REQUIRED = {"full", "face", "head"}


def _identity(image):
    if not isinstance(image, Image.Image) or image.mode != "RGB" or min(image.size) < 1:
        raise ValueError("segment expects a nonempty PIL RGB image")
    return {
        "model": _MODEL,
        "version": _VERSION,
        "size": list(image.size),
        "mode": "RGB",
        "sha256": sha256(image.tobytes()).hexdigest(),
    }


def _hashes(masks, size):
    if not (_REQUIRED <= masks.keys() <= _KEYS):
        raise ValueError("Incomplete or unexpected mask set")
    result = {}
    for name, a in masks.items():
        if (
            a.dtype != np.uint8
            or a.shape != size[::-1]
            or not np.all((a == 0) | (a == 255))
        ):
            raise ValueError(f"Invalid mask format: {name}")
        if not a.any():
            raise ValueError(f"Empty mask: {name}")
        result[name] = sha256(a.tobytes()).hexdigest()
    return result


def load_cache(image: Image.Image, cache: Path) -> dict[str, np.ndarray] | None:
    """Read only local, validated masks. File names and EXIF do not affect reuse."""
    identity = _identity(image)
    try:
        with Path(cache).open("rb") as stream:
            with ZipFile(stream) as archive:
                manifest = json.loads(archive.comment)
                if not isinstance(manifest, dict) or manifest.get("image") != identity:
                    return None
                entries = archive.infolist()
                if len(entries) > len(_KEYS) or len(set(archive.namelist())) != len(
                    entries
                ):
                    return None
                if any(
                    e.filename not in {k + ".npy" for k in _KEYS}
                    or e.file_size > image.width * image.height + 4096
                    for e in entries
                ):
                    return None
            stream.seek(0)
            with np.load(stream, allow_pickle=False) as arrays:
                masks = {name: arrays[name] for name in arrays.files}
        if _hashes(masks, image.size) == manifest.get("masks"):
            return masks
    except (
        BadZipFile,
        OSError,
        ValueError,
        EOFError,
        KeyError,
        TypeError,
        RuntimeError,
        ZlibError,
        AttributeError,
    ):
        pass
    return None


def _save(image, path, masks):
    manifest = {"image": _identity(image), "masks": _hashes(masks, image.size)}
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".npz", delete=False) as stream:
        tmp = Path(stream.name)
    try:
        np.savez_compressed(tmp, **masks)
        # A ZIP comment keeps the public NPZ keys limited to H×W uint8 masks.
        with ZipFile(tmp, mode="a") as archive:
            archive.comment = json.dumps(manifest, sort_keys=True).encode()
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def _engine():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "3")
    import torch
    from transformers import AttentionInterface, Sam3Model, Sam3Processor
    from transformers.integrations.sdpa_attention import sdpa_attention_forward

    torch.set_num_threads(min(3, torch.get_num_threads()))
    device = (
        "cuda"
        if torch.cuda.is_available()
        else "mps"
        if torch.backends.mps.is_available()
        else "cpu"
    )
    dtype = torch.float32 if device == "cpu" else torch.float16
    processor = Sam3Processor.from_pretrained(_MODEL, local_files_only=True)
    model = (
        Sam3Model.from_pretrained(_MODEL, local_files_only=True, dtype=dtype)
        .eval()
        .to(device)
    )

    # Only slice the global vision queries. Every query still sees every key.
    # This avoids allocating the full 16 × 5184 × 5184 attention matrix on MPS.
    def sliced(module, q, k, v, *args, **kwargs):
        if q.shape[-2] <= 648:
            return sdpa_attention_forward(module, q, k, v, *args, **kwargs)
        parts = [
            sdpa_attention_forward(module, part, k, v, *args, **kwargs)[0]
            for part in q.split(648, dim=-2)
        ]
        return torch.cat(parts, dim=1), None

    if device != "cuda":
        AttentionInterface.register("portrait_sam3", sliced)
        model.vision_encoder.backbone.set_attn_implementation("portrait_sam3")
    return torch, processor, model, device, dtype


def release():
    """Free the loaded SAM model after the last image in a batch."""
    if not _engine.cache_info().currsize:
        return
    torch, processor, model, device, _ = _engine()
    _engine.cache_clear()
    del model, processor
    if device == "mps":
        torch.mps.empty_cache()
    elif device == "cuda":
        torch.cuda.empty_cache()


def _predict(image):
    torch, processor, model, device, dtype = _engine()
    words = (
        "person",
        "head",
        "face",
        "hair",
        "eyes",
        "mouth",
        "clothing",
        "headdress",
        "neck",
        "eyebrows",
        "hand",
        "bare forearm",
        "long ribbon",
        *(word for word, _, _ in _DETAILS.values()),
    )
    result = {}
    with torch.inference_mode():
        pixels = processor(images=image, return_tensors="pt").pixel_values
        vision = model.get_vision_features(
            pixel_values=pixels.to(device=device, dtype=dtype)
        )
        for word in words:
            inputs = processor(text=word, return_tensors="pt").to(device)
            out = model(
                vision_embeds=vision,
                input_ids=inputs.input_ids,
                attention_mask=inputs.attention_mask,
            )
            # Same confidence product as Sam3Processor.post_process_instance_segmentation.
            scores = (
                (out.pred_logits[0].sigmoid() * out.presence_logits[0].sigmoid())
                .float()
                .cpu()
                .numpy()
            )
            ids = np.argsort(-scores)[:4]
            masks = out.pred_masks[0, ids].sigmoid().float().cpu().numpy()
            result[word] = list(zip(scores[ids], masks))
            del out
        del vision
    if device == "mps":
        torch.mps.empty_cache()
    return result


def _parts(image, predictions):
    import cv2

    cv2.setNumThreads(2)
    w, h = image.size
    y, x = np.ogrid[:h, :w]
    blank = np.zeros((h, w), bool)

    def components(m, area):
        _, labels, stats, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
        sizes = stats[:, cv2.CC_STAT_AREA]
        keep = sizes >= area
        keep[0] = False
        return keep[labels]

    def candidates(word, confidence, cutoff=0.4):
        for score, prob in predictions[word]:
            if score >= confidence:
                yield cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR) > cutoff

    def first(word, confidence, cutoff=0.4):
        return next(candidates(word, confidence, cutoff), blank)

    def box(m):
        return cv2.boundingRect(m.astype(np.uint8))

    full = components(first("person", 0.3, 0.36), w * h * 0.00004)
    face = components(first("face", 0.3, 0.32) & full, w * h * 0.0002)
    fx, fy, fw, fh = box(face)
    if min(fw, fh) < 12 or full.mean() < 0.015:
        raise ValueError("没有识别到清晰的单人正脸，请换用正面半身图")
    chin, cx = fy + fh, fx + 0.5 * fw
    unit = max(1, fw * fh)
    head_zone = (y < chin + 0.03 * fh) & (abs(x - cx) < 1.6 * fw)
    hair = components(first("hair", 0.3, 0.33) & full, unit * 0.00025)
    accessory = first("headdress", 0.45, 0.25) & full & head_zone
    # Keep ornaments attached to the crown. Long detached tails are handled below.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(accessory.astype(np.uint8))
    keep = (stats[:, cv2.CC_STAT_TOP] < fy + 0.5 * fh) & (
        stats[:, cv2.CC_STAT_AREA] > unit * 0.002
    )
    keep[0] = False
    accessory = keep[labels]
    # SAM may return both long hair and a compact head. Prefer the one ending at the chin.
    heads = [m for m in candidates("head", 0.25, 0.31) if box(m)[2] >= fw * 1.1]
    head = min(heads, key=lambda m: abs(sum(box(m)[1::2]) - chin)) if heads else blank
    head = (head | accessory | hair | face) & full & head_zone
    # Restore contiguous details at headgear and ear edges.
    radius = max(1, round(fw * 0.10))
    vicinity = (
        cv2.dilate(head.astype("uint8"), np.ones((radius * 2 + 1,) * 2, np.uint8)) > 0
    )
    head |= vicinity & full & (y < fy + 0.67 * fh) & head_zone
    head = components(head, unit * 0.001)

    def in_face(word, zone, confidence, cutoff, max_fraction):
        out = blank.copy()
        for m in candidates(word, confidence, cutoff):
            count = m.sum()
            if 0 < count < unit * max_fraction and (m & zone).sum() > 0.85 * count:
                out |= m & zone & full
        return components(out, max(3, unit * 0.00015))

    center = abs(x - cx) < 0.72 * fw
    eyes = in_face("eyes", center & (y > fy) & (y < fy + 0.8 * fh), 0.32, 0.42, 0.30)
    mouth = in_face(
        "mouth",
        (abs(x - cx) < 0.44 * fw) & (y > fy + 0.43 * fh) & (y < chin),
        0.3,
        0.5,
        0.12,
    )
    # A closed mouth often spans only a few dark pixels. Remove the included
    # skin halo using a local color reference, preserving full open-mouth masks.
    mx, my, mw, mh = box(mouth)
    if 0 < mh < 0.4 * mw:
        pad = max(2, round(0.02 * fw))
        roi = np.s_[max(0, my - pad) : my + mh + pad, max(0, mx - pad) : mx + mw + pad]
        patch = mouth[roi]
        lab = cv2.cvtColor(np.asarray(image)[roi], cv2.COLOR_RGB2LAB)
        ring = (
            cv2.dilate(
                patch.astype(np.uint8), np.ones((pad * 2 + 1,) * 2, np.uint8)
            ).astype(bool)
            & ~patch
        )
        if ring.any():
            contrast = np.linalg.norm(lab[patch] - np.median(lab[ring], axis=0), axis=1)
            line = patch.copy()
            line[patch] = contrast > max(8, 0.33 * np.percentile(contrast, 95))
            if box(line)[2] >= 0.75 * mw and line.sum() >= 0.15 * patch.sum():
                mouth[roi] = line
    brow_limit = box(eyes)[1] if eyes.any() else fy + 0.4 * fh
    brows = in_face(
        "eyebrows",
        center & (y > fy - 0.2 * fh) & (y < brow_limit - 0.03 * fh),
        0.3,
        0.52,
        0.04,
    )
    face |= eyes | mouth
    head |= face | brows
    hair &= ~(eyes | mouth)

    def limbs(word):
        masks = blank.copy()
        for m in candidates(word, 0.44):
            bx, by, bw, bh = box(m)
            if (
                min(bw, bh) > 0.045 * fw
                and m.sum() < unit * 2.5
                and (m & head).sum() < 0.25 * m.sum()
            ):
                masks |= m
        return components(masks & full, unit * 0.002)

    hands, arms = limbs("hand"), limbs("bare forearm")
    arms &= ~hands
    ribbon = blank.copy()
    # Occluded strips may appear in separate instances below a sleeve.
    # Keep only narrow components beside the head or aligned with an upper strip.
    pieces = []
    for m in candidates("long ribbon", 0.225, 0.38):
        _, labels, stats, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
        for index, (bx, by, bw, bh, area) in enumerate(stats[1:], 1):
            if bh > 0.27 * fh and bh > 1.8 * bw and unit * 0.001 < area < unit * 0.4:
                pieces.append((bx + bw / 2, by, labels == index))
    anchors = [ax for ax, ay, _ in pieces if ay < chin + 0.6 * fh]
    for ax, ay, part in pieces:
        if (
            any(abs(ax - origin) < 0.5 * fw for origin in anchors)
            and (part & full).sum() > 0.45 * part.sum()
        ):
            ribbon |= part
    ribbon &= ~face
    full |= ribbon
    hair &= ~ribbon
    head &= ~ribbon
    accessory &= ~ribbon
    neck = (
        first("neck", 0.42)
        & full
        & ~face
        & (abs(x - cx) < 0.65 * fw)
        & (y >= chin - 0.15 * fh)
    )
    clothes = blank.copy()
    for m in candidates("clothing", 0.30, 0.30):
        if (m & (y >= chin)).sum() > 0.6 * m.sum():
            clothes |= m
    clothes = components(
        clothes & full & ~(head | hair | neck | ribbon | arms | hands), unit * 0.001
    )
    masks = dict(
        full=full,
        head=head,
        face=face,
        hair=hair,
        eyes=eyes,
        mouth=mouth,
        brows=brows,
        hands=hands,
        arms=arms,
        ribbon=ribbon,
        clothes=clothes,
        neck=neck,
        headdress=accessory,
    )
    for key, (word, confidence, limit) in _DETAILS.items():
        if key in ("lashes", "iris", "pupil"):
            zone = eyes
        elif key in ("clip", "bang"):
            zone = head
        elif key == "bow":
            zone = full & (y > chin - fh * 0.45)
        else:
            zone = full & (y > chin - fh * 0.05)
        detail = blank.copy()
        for candidate in candidates(word, confidence, 0.48):
            area = candidate.sum()
            if 0 < area <= limit * unit and (candidate & zone).sum() > area * 0.75:
                detail |= candidate & zone
        masks[key] = components(detail, max(4, unit * 0.00025))
    return {k: m.astype(np.uint8) * 255 for k, m in masks.items() if m.any()}


def segment(image: Image.Image, cache: Path) -> dict[str, np.ndarray]:
    """Generate visible semantic masks on a cache miss. No external services or downloads."""
    masks = load_cache(image, cache)
    if masks is not None:
        return masks
    masks = _parts(image, _predict(image))
    _save(image, Path(cache), masks)
    return masks
