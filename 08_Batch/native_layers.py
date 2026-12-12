"""Bind painted expression variants in place, retaining source stacking and alpha."""

from __future__ import annotations

import re

_REFERENCE = re.compile(r"草稿|参考|辅助线|备份|\b(?:draft|guide|reference|backup)\b")
_CLOSED = re.compile(
    r"闭[上合]?眼|闭目|眼睛?闭[上合]|眨眼|閉眼|\b(?:blink|closed|shut)\b"
)
_OPEN = re.compile(
    r"张开?[口嘴]|开[口嘴]|嘴巴?张开|口腔|開口|\b(?:open|opened|interior|cavity)\b"
)
_IRIS = re.compile(r"虹膜|瞳|高光|反光|\b(?:iris|pupils?|highlights?|glints?)\b")
_FIXED_EYE = re.compile(
    r"眼白|眼线|睫|眼皮|\b(?:sclera|eyeliner|lashes|eyelashes|eyelids?)\b"
)


def _near(layer, box, vertical_pad):
    # Compare complete, trimmed bounds. A combined left/right layer cannot be
    # assigned to one eye, even when a translated name labels it that way.
    x, y, w, h = box
    dx, dy = layer["x"] - x, layer["y"] - y
    lw, lh = layer["image"].size
    return (
        -0.25 * w <= dx
        and dx + lw <= 1.25 * w
        and -vertical_pad * w <= dy
        and dy + lh <= h + vertical_pad * w
    )


def bind_native(original, rig) -> list[dict] | None:
    """Return grouped copies only when both blinks and an open mouth are drawn."""
    if not original:
        return None
    eyes, mouth = rig["eyes"], rig["mouth"]
    if not mouth or len(eyes) != 2:
        return None

    _, fy, _, fh = rig["face"]
    required = {"eye0", "eye1", "lid0", "lid1", "mouth", "cavity"}
    bound = []
    for part in original:
        kind, visible = part["kind"], part["visible"]
        label = re.sub(r"[_\-.]+", " ", part["name"].casefold())
        group = "base" if visible else "hidden"
        if not visible and _REFERENCE.search(label):
            label = ""
        if kind == "eye" and (visible or _CLOSED.search(label)):
            sides = [i for i, box in enumerate(eyes) if _near(part, box, 0.24)]
            if len(sides) == 1:
                side = sides[0]
                if not visible:
                    group = f"lid{side}"
                elif _IRIS.search(label) and not _FIXED_EYE.search(label):
                    group = f"iris{side}"
                else:
                    group = f"eye{side}"
                # A highlight or a crease alone is not a complete pose.
                if part["image"].width >= 0.4 * eyes[side][2]:
                    required.discard(group)
        elif kind == "mouth" and _near(part, mouth, 0.55):
            if visible:
                group = "mouth"
            elif _OPEN.search(label):
                group = "cavity"
            if part["image"].width >= 0.4 * mouth[2]:
                required.discard(group)
        elif visible:
            if kind in ("brow", "ribbon", "bg"):
                group = kind
            elif kind in ("hair", "backhair", "bangs") and (
                part["y"] + part["image"].height > fy + 0.9 * fh
            ):
                group = "lock"
        bound.append(dict(part, group=group))
    return None if required else bound
