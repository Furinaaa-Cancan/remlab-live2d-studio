"""Build a local-only, offline A/B Studio: a baseline revision (default f870d69, Cancan's) against the current player."""

import argparse
import base64
import json
from pathlib import Path
import subprocess

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
STUDIO = "01_Player/index.html"
BASE = "f870d69"


def model(page):
    start = page.index('{"palmAngles":')
    return json.JSONDecoder().raw_decode(page[start:])[0]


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


def build(base=BASE, label="Cancan 原版", target=None):
    original = subprocess.check_output(
        ["git", "show", f"{base}:{STUDIO}"], cwd=ROOT
    ).decode("utf-8")
    page = (ROOT / STUDIO).read_text(encoding="utf-8")
    old, new = model(original), model(page)
    if old["arms"] != new["arms"] or old["root"] != new["root"]:
        raise ValueError("A/B requires the same wrist tracks and scene transforms")
    changes = differences(old["gloves"], new["gloves"])
    data = json.dumps(
        dict(gloves=old["gloves"], changes=changes, centres=list(map(centres, old["gloves"]))),
        separators=(",", ":"),
    )

    # As in verify_hands, instrument only the local copy. Fail loudly if the
    # embedded renderer changes, rather than silently comparing identical hands.
    def replace(marker, text):
        nonlocal page
        if page.count(marker) != 1:
            raise ValueError(f"Expected a single Studio marker: {marker}")
        page = page.replace(marker, text)

    extra = Path(__file__).with_name("hand_compare.html").read_text(encoding="utf-8")
    extra = extra.replace("优化前", f"{label} · {base}").replace("手部优化后", "手部修复后")
    if 132 not in changes and 419 in changes:
        # When comparing two builds with the same V sign, open on the changed fists.
        replace("ready=true;jump(132);", "ready=true;jump(419);")
    replace("</title>", " · 手部对比</title>")
    replace("</body>", extra + "\n</body>")
    helper = Path(__file__).with_name("hand_compare.js").read_text(encoding="utf-8")
    replace("const started=init();", f"const comparison={data};\n{helper}\nconst started=init();")
    replace("hands=Gloves.create(gl,model.gloves);",
            "hands=Gloves.create(gl,model.gloves);beforeHands=Gloves.create(gl,comparison.gloves);await beforeHands.ready;")
    replace("HandDrag.create({canvas,model,hit:hands.hit})",
            "HandDrag.create({canvas:{getBoundingClientRect:paneRect},model,hit:hands.hit})")
    replace("const r=canvas.getBoundingClientRect(),m=model.root[index];",
            "const r=paneRect(),m=model.root[index];")
    replace("const r=canvas.getBoundingClientRect();\n   const clip",
            "const r=paneRect();\n   const clip")
    replace("canvas.width=Math.round(rect.width*scale);",
            "canvas.width=2*Math.round(rect.width*scale/2);")
    replace("ratio=thumbnail?1.25:canvas.width/canvas.height;",
            "ratio=thumbnail?1.25:canvas.width/2/canvas.height;")
    replace("const arms=thumbnail?model.arms[n]:",
            "if(!thumbnail&&!near)crop=compareCrop(n,ratio);\n const arms=thumbnail?model.arms[n]:")
    # Sample animation, springs, face, sound and drag exactly once. Only the
    # layer pass repeats; each pass binds its own glove paths and cuff masks.
    replace(" function limb(s,upper){", " function scene(hands){\n function limb(s,upper){")
    replace("}\nfunction label(n){", """ }
 if(thumbnail){scene(hands);return}
 const half=canvas.width/2;
 gl.viewport(0,0,half,canvas.height);
 scene(beforeHands);
 gl.viewport(half,0,half,canvas.height);
 scene(hands);
}
function label(n){""")
    target = Path(target) if target else ROOT / "01_Player" / "HandCompare.html"
    target.write_text(page, encoding="utf-8")
    return target, sorted(changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="git revision of the baseline player")
    parser.add_argument("--label", default="Cancan 原版", help="name shown above the baseline pane")
    parser.add_argument("--out", type=Path, help="default: 01_Player/HandCompare.html (ignored by git)")
    args = parser.parse_args()
    target, changed = build(args.base, args.label, args.out)
    print(target, "changed frames:", changed)
