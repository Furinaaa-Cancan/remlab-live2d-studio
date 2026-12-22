"""Columbina's mouth: it opens out of the closed smile, and the smile line is whole.

The packed rig fades between two drawings, a closed line (layer 33) and an open
mouth (34 to 38). Between them, where a relaxed face spends most of its time,
both show half transparent. Here the open mouth folds flat onto the closed line
first, so one becomes the other without a double contour. From about a third
open the shape is the original one.
"""
import base64
import io

SWAP = """    let swap=smooth((p.open-.04)/.155);
    f.opacity=i===33?1-swap:swap;
"""
UNFOLD = """    // How far the mouth has left the closed line. It unfolds from that line,
    // so the line only goes once the lips are apart, and the teeth come last.
    const part=smooth(p.open/.4),unfold=smooth(p.open/.25);
    f.opacity=i===33?1-smooth((p.open-.06)/.08):smooth((p.open-.02)/.04)*(i===36?smooth((p.open-.12)/.14):1);
"""
OPEN = """     if(i>=34){
      m[k+1]+=(498-y)*.78*(1-a)+a*2;
      m[k]+=(x-483)*(-.13+.11*p.joy+.09*a)
     }else m[k+1]+=-p.joy*2;
"""
FOLD = """     // The painted closed line. Folded, the mouth is a little narrower, inside its ends.
     const slim=i>=34?.13*(1-unfold):0,u=(x-483)*(1-slim)/29,line=503.75-.884*u*u-7.34*u*u*u*u;
     const rest=(498-line)*part-p.joy*2*(1-part);
     if(i>=34){
      const tall=(1-.78*(1-a))*unfold;
      m[k+1]+=line+rest-y+(y-498)*tall+a*2;
      m[k]+=(x-483)*((-.13+.11*p.joy+.09*a)*unfold-slim)
     }else m[k+1]+=rest;
"""


def wire_mouth(runtime):
    for old, new in ((SWAP, UNFOLD), (OPEN, FOLD)):
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Columbina mouth: {old[:44]}")
        runtime = runtime.replace(old, new)
    return runtime


def mend_smile(layers):
    """The closed line was cut out in two strokes. Join them with a light one."""
    import numpy as np
    from PIL import Image

    layer, = [l for l in layers if l["id"] == 33]
    head, data = layer["image"].split(",", 1)
    art = np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")).astype(float)
    if art.shape != (13, 61, 4) or (layer["x"], layer["y"]) != (453, 493):
        raise ValueError("Unexpected Columbina smile")
    x, y = np.arange(61) + 453.5, np.arange(13)[:, None] + 493.5
    u = (x - 483) / 29
    line = 503.75 - .884 * u**2 - 7.34 * u**4
    # The stroke keeps the weight it has a third of the way in, thinning a little.
    middle = np.clip(1 - np.abs(x - 482.5) / 14, 0, 1)
    middle = middle * middle * (3 - 2 * middle)
    ink = np.exp(-((y - line) / .8) ** 2) * 178 * np.minimum(1, middle * 1.6)
    alpha = np.maximum(art[..., 3], ink)
    add = np.clip((ink - art[..., 3]) / np.maximum(ink, 1), 0, 1)[..., None]
    art[..., :3] = art[..., :3] * (1 - add) + np.array([211., 88, 97]) * add
    art[..., 3] = alpha
    out = io.BytesIO()
    Image.fromarray(np.rint(art).clip(0, 255).astype("uint8")).save(out, "PNG")
    layer["image"] = head + "," + base64.b64encode(out.getvalue()).decode()
