"""Compare a packed player with a Git revision or preview newly traced hand paths."""

import argparse
import base64
import json
import subprocess
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

import numpy as np

import dance
import glove_pack
import portal

HERE = Path(__file__).resolve().parent


ROOT = Path(__file__).resolve().parents[1]
STUDIO = "01_Player/index.html"
BASE = "f870d69"


def model(page):
    start = page.index('{"palmAngles":')
    return json.JSONDecoder().raw_decode(page[start:])[0]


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
        left, right = before.get("renders", {}), after.get("renders", {})
        for frame in left.keys() | right.keys():
            if left.get(frame) != right.get(frame):
                n = int(frame)
                changed[n] = changed.get(n, 0) | (1 << side)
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


def comparison(page, old, new, *, label=None):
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
    if label is not None:
        extra = extra.replace("优化前", escape(label)).replace("手部优化后", "手部修复后")
    else:
        extra = extra.replace("优化前", "已打包").replace("手部优化后", "重新描边")
        extra += "<style>#b-voice,#b-audio{display:none}</style>"
    if 132 not in changes and 419 in changes:
        start = "jump(132)" if "ready=true;jump(132)" in page else "jump(Math.min(132,frames-1))"
        replace("ready=true;" + start, "ready=true;jump(419)")
    replace("</title>", " · 手部对比</title>")
    replace("</body>", extra + "\n</body>")
    helper = (HERE / "hand_compare.js").read_text(encoding="utf-8")
    replace(
        "const started=init();",
        f"const comparison={data};\n{helper}\nconst started=init();",
    )
    replace(
        "hands=Gloves.create(gl,model.gloves);",
        "hands=Gloves.create(gl,model.gloves);beforeHands=Gloves.create(gl,comparison.gloves);await beforeHands.ready;",
    )
    replace(
        "HandDrag.create({canvas,model,hit:hands.hit",
        "HandDrag.create({canvas:{getBoundingClientRect:paneRect},model,hit:hands.hit",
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
        " function limb(s,upper",
        " function scene(hands){\n function limb(s,upper",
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


def build(base=BASE, label="Cancan 原版", target=None):
    original = subprocess.check_output(
        ["git", "show", f"{base}:{STUDIO}"], cwd=ROOT
    ).decode("utf-8")
    page = (ROOT / STUDIO).read_text(encoding="utf-8")
    old, new = model(original), model(page)
    if old["arms"] != new["arms"] or old["root"] != new["root"]:
        raise ValueError("A/B requires the same wrist tracks and scene transforms")
    page, changes = comparison(page, old["gloves"], new["gloves"], label=f"{label} · {base}")
    target = Path(target) if target else ROOT / "01_Player" / "HandCompare.html"
    target.write_text(page, encoding="utf-8")
    return target, sorted(changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="Git revision for the packed comparison")
    parser.add_argument("--label", default="Cancan 原版", help="Baseline pane label")
    parser.add_argument("--trace", action="store_true", help="Compare a fresh vector trace without audio")
    parser.add_argument("--out", type=Path, help="Output HTML (default: HandCompare.html or a temporary trace)")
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
    if not (args.trace or args.poses or args.hand_decisions):
        target, changed = build(args.base, args.label, args.out)
        print(target, "changed frames:", changed)
        raise SystemExit(0)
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
