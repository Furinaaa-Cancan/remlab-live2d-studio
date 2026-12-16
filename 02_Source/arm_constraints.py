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
        return _replace(source, HINGE, NEAR_SHOULDER)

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
