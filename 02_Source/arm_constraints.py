"""Share the packed Columbina joint constraints with Sandrone at export time."""

from mmap import ACCESS_READ, mmap
from pathlib import Path

COLUMBINA = Path(__file__).resolve().parents[1] / "01_Player/Columbina.html"
DRAG = "const HandDrag=(()=>{"


# Sandrone's painted opening needs a nonzero wrist span. Retain the continuous
# elbow arc and the reach test for long fingertip grips from her pointer solver.
PROJECTION = """  function solve(h,wx,wy){
    const {ax,ay,initial,base,q}=h,[l,m]=h.lengths;
    [wx,wy]=reachable(h,wx,wy);
    const d=hypot(wx-ax,wy-ay),bearing=atan2(wy-ay,wx-ax);
    const ramp=(a,b,t)=>{const s=clamp((t-a)/(b-a),0,1);return s*s*(3-2*s)};
    const move=hypot(wx-base[2],wy-base[3]);
    // Lift towards the viewer as the wrist crosses the chest or approaches
    // its own shoulder. A long fingertip grip already levers the wrist around
    // the elbow, so ease out the extra lift with the length of that lever.
    const inward=ramp(.12,.76,(ax<480?1:-1)*(wx-ax)/Math.max(1,d));
    const across=ramp(.44*l,.90*l,d);
    const lever=ramp(h.short,2*h.short,hypot(h.gx,h.gy));
    const tuck=Math.max(.49*inward*across*(1-lever),.22*(1-ramp(.1*l,.65*l,d)));
    const projected=h.upper+(l*(1-tuck)-h.upper)*ramp(0,90,move);
    // Keep a little bend at full reach and both sleeve caps clear of their
    // pivots. The cosine rule bounds flexion even if both depths are zero.
    const r=Math.min(1,Math.max(85/l,d/(l+.94*m),projected/l));
    const upper=l*r,short=Math.min(upper,h.short);
    const bound=Math.sqrt(Math.max(1,d*d-l*l+2*l*m*(foldLimit-.003)));
    const long=Math.min(.982*m*Math.max(r,.88*(1-across)),bound);
"""


# Columbina's pointer solver carries the elbow to within a few units of the
# shoulder as the hand crosses near her mouth. hinge() then pushes it out along
# whatever direction is left, so one unit of pointer travel could fling the
# elbow 100 units round the shoulder. Within a quarter of the upper arm, blend
# from the hinge on that circle to the elbow along the wrist line instead.
HINGE = "    [x,y]=hinge(x,y,dx,dy,l,m);\n    return [atan2(y,side*x),"
NEAR_SHOULDER = """    const r=hypot(x,y),near=.25*l;
    if(r<near){
      const ux=r>1e-9?x/r:d>0?dx/d:1,uy=r>1e-9?y/r:d>0?dy/d:0;
      const [ox,oy]=hinge(near*ux,near*uy,dx,dy,l,m);
      const [cx,cy]=d>0?hinge(near*dx/d,near*dy/d,dx,dy,l,m):[ox,oy];
      x=cx+r/near*(ox-cx);y=cy+r/near*(oy-cy);
    }else [x,y]=hinge(x,y,dx,dy,l,m);
    return [atan2(y,side*x),"""


# Columbina's elbow turns from its caught direction towards the wrist's as the
# hand leaves the shoulder. That turn used a fixed span of reach, 0.44 to 0.90 of
# the upper arm: lifting a hand from her cheek over her head swung the elbow
# about 95 degrees there, 5 units for each unit the hand travelled, so a quick
# lift threw the elbow from her side to above the shoulder in a few frames.
# Widen the span with the angle to cover, so the elbow moves at most about 2.5
# times as far as the hand. Small turns keep the old span.
BLEND = "    const blend=ramp(0,90,move)*ramp(.44*l,.90*l,d);\n"
TURN = "    const turn=aim+(2.35-aim)*(1-ramp(-PI,-1.67,bearing));\n"
SPREAD = TURN + """    const half=Math.min(.55*l,Math.max(.23*l,.3*l*Math.abs(turn-pole)));
    const blend=ramp(0,90,move)*ramp(.67*l-half,.67*l+half,d);
"""

# Raising a hand to her head swung the elbow round the shoulder at the full
# length of the upper arm, like a windmill in the picture plane: out past her
# side and up. A person lifting a hand brings the elbow forward as well, in
# the plane of the shoulder blade and more so with the hand at the head, so
# seen from the front the upper arm shortens. Shorten it as the arm rises from
# hanging to level, by up to FORWARD, and keep that while it is raised. The
# depth this gives the elbow is what spatial() already reads from the
# projected length. Crossing the chest keeps its own, larger shortening.
FORWARD = 0.3
RADIUS = "    const limit=Math.max(d-bound,l*(1-.49*inward*blend)-(l-startRadius)*(1-ramp(0,100,move)));\n"
RAISED_RADIUS = """    const lifted=ramp(0,90,move)*ramp(.35,1.45,PI/2-theta);
    const limit=Math.max(d-bound,l*(1-Math.max(.49*inward*blend,%s*lifted))-(l-startRadius)*(1-ramp(0,100,move)));
""" % FORWARD

# With the elbow raised, the armpit read heavier than the rest of her skin:
# a pink shadow with a fold line down its middle, the underarm sampled from the
# hanging-arm drawing with its own creases, and the arm's ink outline along the
# top of the web, which then lies across her chest. Keep each, lighter: the
# shadow and fold at ARMPIT_SHADE, the underarm texture at ARMPIT_TEXTURE, and
# the top edge of the outline at ARMPIT_CREST less. The web's lower edge
# against the dress keeps its full outline.
ARMPIT_SHADE, ARMPIT_TEXTURE, ARMPIT_CREST = 0.45, 0.5, 0.6
ARMPIT = [
    ("  float web=0.,pit=0.;\n", "  float web=0.,pit=0.,crest=0.;\n"),
    ("    float sideDist=min(root.x-edge,root.y+48.);\n",
     "    float sideDist=min(root.x-edge,root.y+48.);\n    crest=smoothstep(-6.,6.,root.x-edge-root.y-48.);\n"),
    ("    skin=mix(skin,underarm,web*(1.-blend));\n    skin-=vec3(.036,.116,.108)*pit*(1.-blend);\n",
     "    skin=mix(skin,underarm,%s*web*(1.-blend));\n    skin-=vec3(.036,.116,.108)*%s*pit*(1.-blend);\n"
     % (ARMPIT_TEXTURE, ARMPIT_SHADE)),
    ("  float ink=1.-smoothstep(.84,2.23,dist);\n",
     "  float ink=(1.-smoothstep(.84,2.23,dist))*(1.-%s*crest*spread);\n" % ARMPIT_CREST),
]

# The cuff and shoulder trim jumped from behind her hair and sleeve to the front
# layer in the frame the elbow rose 16 units above the shoulder. Draw them in
# both places as the elbow rises, the front copy fading in, eased over about
# 50 ms so a fast lift still crosses over several frames. Where nothing lies
# between the two copies the pair must look like one cuff: the copy behind is
# scaled per pixel by (1-r)/(1-r*a), which makes front over back exactly the
# cuff for any coverage a, including the sheer ruffle. Where hair covers the
# copy behind, the cuff fades in over it. At rest and fully raised it is drawn
# once, as before. The raised upper arm grows in front from the elbow in the
# shader and reaches the cuff, a third of the way down, once the elbow is about
# 60 units up: by then the front copy is opaque, or the arm would show through
# a half-faded cuff.
CUFF = "    if(clothes)(above?front:lift).push(clothes.cuff,clothes.trim)\n"
CUFF_FADE = """    if(clothes){
     const rise=above?A[1]-ey:0,k=1-Math.exp(-dt/.05);
     const goal=range(rise,16,56),floor=range(rise,40,60);
     a.raise=Math.max(floor,a.raise==null?goal:a.raise+(goal-a.raise)*(k>0?k:0));
     const r=a.raise,both=r>.002&&r<.998,parts=[clothes.cuff,clothes.trim];
     if(r<.998)lift.push(...parts.map(part=>both?{part,under:r}:part));
     if(r>.002)front.push(...parts.map(part=>both?{part,alpha:r}:part))
    }
"""
HIDDEN_CUFF = "    if(clothes)behind.push(clothes.cuff,clothes.trim)\n"
OPACITY = "   const f=frame[name],opacity=f?.opacity??L.opacity;\n"
ITEM_OPACITY = "   const f=frame[name],opacity=(f?.opacity??L.opacity)*(item.alpha??1);\n"
UNDER = [
    ("uniform int armPart; uniform sampler2D wrapAtlas; uniform bool worn;",
     "uniform int armPart; uniform sampler2D wrapAtlas; uniform bool worn; uniform float under;"),
    ("    frag=texture(tex,st)*opacity;\n",
     "    frag=texture(tex,st)*opacity;\n    if(under>0.)frag*=(1.-under)/max(.001,1.-under*frag.a);\n"),
    ("['view','blend','bone','opacity',", "['view','blend','bone','opacity','under',"),
    ("   gl.uniform1i(loc.armPart,item.raised?4:item.armFront?3:(f?.partId??0));\n",
     "   gl.uniform1i(loc.armPart,item.raised?4:item.armFront?3:(f?.partId??0));gl.uniform1f(loc.under,item.under||0);\n"),
]


def _before(text, first, last):
    i = text.index(first)
    return text[i:text.index(last, i)]


def _replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected arm binding at {old[:55]}")
    return text.replace(old, new)


def _reference_drag():
    # Read only the JS block as text. The rest of the offline player includes
    # the scene and large inline vision binaries that the publisher externalises.
    with COLUMBINA.open("rb") as player:
        with mmap(player.fileno(), 0, access=ACCESS_READ) as packed:
            i = packed.find(DRAG.encode())
            j = packed.find(b"\n})();", i)
            if i < 0 or j < i:
                raise ValueError("Missing Columbina hand solver")
            return packed[i:j].decode()


def wire_arm(runtime: str, columbina: bool) -> str:
    # A drag can take over a live pose with a very short projected upper arm.
    # The return can reveal more bone than was visible at the moment of capture.
    source = runtime if columbina else _reference_drag()
    cap = "      const len=Math.min(q,h.lengths[1]*foldLimit/"
    source = _replace(source, cap, """      if(h.live)h.lengths[0]=Math.max(h.lengths[0],upper);
""" + cap)
    if columbina:
        source = _replace(source, HINGE, NEAR_SHOULDER)
        source = _replace(source, BLEND, "")
        source = _replace(source, TURN, SPREAD)
        source = _replace(source, RADIUS, RAISED_RADIUS)
        source = _replace(source, CUFF, CUFF_FADE)
        source = _replace(source, HIDDEN_CUFF, HIDDEN_CUFF.replace("    if(clothes)", "    a.raise=0;if(clothes)"))
        for old, new in ARMPIT:
            source = _replace(source, old, new)
        for old, new in UNDER:
            source = _replace(source, old, new)
        return _replace(source, OPACITY, ITEM_OPACITY)

    start = runtime.index(DRAG)
    end = runtime.index("\n})();", start)
    drag = runtime[start:end]

    shared = _before(source, "  const foldLimit=", "  function solve(")
    drag = _replace(drag, _before(drag, "  // In the projection", "    // Near a fully folded"),
                   shared + PROJECTION)
    drag = _replace(drag, "clamp(long-q,40*margin,40)", "Math.min(long-upper,clamp(long-q,40*margin,40))")
    drag = _replace(drag, _before(drag, "  function restore(", "  // Roll of the hand"),
                   _before(source, "  function restore(", "  // Roll of the hand"))
    drag = _replace(drag, "slots[s]={...joint(s,base,turn),", """const lengths=old?.lengths??boneLengths(...model.anchors[s][0],base);
      slots[s]={...joint(s,base,turn),lengths,""")
    drag = _replace(drag, "gy:p[1]-base[3]};", """gy:p[1]-base[3]};
      slots[s].reach=Math.min(slots[s].reach,lengths[0]+.98*lengths[1]);""")
    drag = _replace(drag, "return {frame,gloveRoot,", _before(source, "return {space:", "down,move,up,"))
    runtime = runtime[:start] + drag + runtime[end:]

    # Keep the painted glove's cut and hit mask tangent to the projected lip,
    # just as the live glove is. Leave the untouched pose and thumbnails alone.
    runtime = _replace(runtime, """   const shape=joints?Elbow.profile(rest,span,facing):null;
   const breadth=shape?.breadth??(""", """   const manual=!thumbnail&&!joints&&arms[s]!==model.arms[n][s];
   const shape=joints||manual?Elbow.profile(rest,span,facing):null;
   const breadth=joints?shape.breadth:(""")
    clip = _before(runtime, "   if(joints){\n     // The glove clips", "\n }\n function upperSleeve(")
    return _replace(runtime, clip, """   const k=shape?.blend?rest*shape.tip/span:1;
   const edge=shape?.blend?bone(E,W,[wx+(ex-wx)*k,wy+(ey-wy)*k],wrist,breadth):mat;
   if(joints)liveGloves.draw(s,skins[s].deform(joints),wx,wy,crop,root,edge);
   else hands.draw(s,n,wx,wy,scale,crop,thumbnail?root:armDrag.gloveRoot(s),edge,thumbnail?0:armDrag.turn(s));""")
