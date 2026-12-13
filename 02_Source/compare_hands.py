"""Build a silent, local A/B player for the bundled and freshly traced hand paths."""

import argparse
import base64
import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

import numpy as np

import dance
import glove_pack
import portal

HERE = Path(__file__).resolve().parent


def studio(*, poses=False, decisions=None):
    """Use one set of wrist tracks, anchors and ink code for both sets of paths."""
    raw = dance.TARGET.read_text(encoding="utf-8")
    marker = '<script id="model" type="application/json">'
    data = json.loads(raw.split(marker, 1)[1].split("</script>", 1)[0])
    data.pop("sound", None)
    data["lines"] = []
    selection = hand = None
    source = dance.DATA / "手套.npz"
    with np.load(dance.DATA / "关节.npz") as ref:
        _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
        if poses or decisions is not None:
            import glove_turn
            import hand_select

            hand = ref["hand"]
            selection = hand_select.evaluate(
                source, hand, ref["elbow"], arms, decisions
            )
            palms = glove_turn.palm_offsets(hand, selection.turns)
            data["palmAngles"] = (
                np.arctan2(palms[..., 1], palms[..., 0]).round(5).tolist()
            )
    np.testing.assert_allclose(arms.round(4), data["arms"], atol=1e-4, rtol=0)
    before = data["gloves"]
    data["gloves"] = glove_pack.pack(source, arms, selection=selection, hand=hand)
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "silent.html"
        dance.write(data, target)
        runtime = portal.runtime(target.read_text(encoding="utf-8"))
    template = (portal.HERE / "templates/Studio.html").read_text(encoding="utf-8")
    page = template.replace("<!--RUNTIME-->", runtime)
    return page, before, data["gloves"]


def cels(pack):
    raw = base64.b64decode(pack["xy"])
    return [raw[2 * i : 2 * j] for i, j in zip(pack["starts"], pack["starts"][1:])]


def differences(old, new):
    changed = {}
    for side, (before, after) in enumerate(zip(old, new, strict=True)):
        for key in (None, "cuff"):
            a, b = (cels(p[key] if key else p) for p in (before, after))
            for n, (x, y) in enumerate(zip(a, b, strict=True)):
                if x != y:
                    changed[n] = changed.get(n, 0) | (1 << side)
    return changed


def centres(pack):
    """Use the baseline silhouette for both cameras so a repair can't reframe itself."""
    result = []
    for cel in cels(pack):
        data = np.frombuffer(cel, "<i2")
        contours = []
        i = 1
        for _ in range(data[0]):
            end = i + 1 + 2 * int(data[i])
            contours.append(data[i + 1 : end].reshape(-1, 2))
            i = end
        points = np.concatenate(contours) / 16
        result.append(((points.min(0) + points.max(0)) / 2).round(1).tolist())
    return result


def comparison(page, old, new):
    changes = differences(old, new)
    data = json.dumps(
        dict(gloves=old, changes=changes, centres=list(map(centres, old))),
        separators=(",", ":"),
    )

    # As in verify_hands, instrument only the local copy. Fail loudly if the
    # embedded renderer changes, rather than silently comparing identical hands.
    def replace(marker, text):
        nonlocal page
        if page.count(marker) != 1:
            raise ValueError(f"Expected a single Studio marker: {marker}")
        page = page.replace(marker, text)

    extra = (HERE / "hand_compare.html").read_text(encoding="utf-8")
    replace("</title>", " · 手部对比</title>")
    replace("</body>", extra + "\n</body>")
    helper = (HERE / "hand_compare.js").read_text(encoding="utf-8")
    replace(
        "const started=init();",
        f"const comparison={data};\n{helper}\nconst started=init();",
    )
    replace(
        "hands=Gloves.create(gl,model.gloves);",
        "hands=Gloves.create(gl,model.gloves);beforeHands=Gloves.create(gl,comparison.gloves);",
    )
    replace(
        "HandDrag.create({canvas,model,hit:hands.hit,liveHit:liveGloves?.hit})",
        "HandDrag.create({canvas:{getBoundingClientRect:paneRect},model,hit:hands.hit,liveHit:liveGloves?.hit})",
    )
    replace(
        "const r=canvas.getBoundingClientRect(),m=model.root[index];",
        "const r=paneRect(),m=model.root[index];",
    )
    replace(
        "const r=canvas.getBoundingClientRect();\n   const clip",
        "const r=paneRect();\n   const clip",
    )
    replace(
        "canvas.width=Math.round(rect.width*scale);",
        "canvas.width=2*Math.round(rect.width*scale/2);",
    )
    replace(
        "ratio=thumbnail?1.25:canvas.width/canvas.height;",
        "ratio=thumbnail?1.25:canvas.width/2/canvas.height;",
    )
    replace(
        "const arms=thumbnail?model.arms[n]:",
        "if(!thumbnail&&!near)crop=compareCrop(n,ratio);\n const arms=thumbnail?model.arms[n]:",
    )
    # Sample animation, springs, face and drag exactly once. Only the
    # layer pass repeats; each pass binds its own glove paths and cuff masks.
    replace(
        " function limb(s,upper,cloth=true,glove=false){",
        " function scene(hands){\n function limb(s,upper,cloth=true,glove=false){",
    )
    replace(
        "}\nfunction label(n){",
        """ }
 if(thumbnail){scene(hands);return}
 const half=canvas.width/2;
 gl.viewport(0,0,half,canvas.height);
 scene(beforeHands);
 gl.viewport(half,0,half,canvas.height);
 scene(hands);
}
function label(n){""",
    )
    return page, changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="New HTML file (default: a temporary file)"
    )
    parser.add_argument(
        "--poses",
        action="store_true",
        help="Also preview the offline 2D pose corrections",
    )
    parser.add_argument(
        "--hand-decisions",
        type=Path,
        help="Apply a signed 2D review from hand_review.py",
    )
    args = parser.parse_args()
    decisions = (
        json.loads(args.hand_decisions.read_text(encoding="utf-8"))
        if args.hand_decisions
        else None
    )
    html, changed = comparison(*studio(poses=args.poses, decisions=decisions))
    with (
        args.out.open("x", encoding="utf-8")
        if args.out
        else NamedTemporaryFile(
            "w", prefix="HandCompare-", suffix=".html", encoding="utf-8", delete=False
        )
    ) as stream:
        stream.write(html)
    print(f"{stream.name}  Changed frames: {sorted(changed)}")
