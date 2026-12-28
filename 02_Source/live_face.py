"""Pack the expressions of 09_Face as an optional download for both players.

Each page keeps its usual tracker and painter untouched. This adds a switch,
新表情（试用）, off by default. With the switch on and the camera running, the
page downloads one file built here (algorithm, painter, tables and symbols)
and swaps it in; switching off, or any failure, swaps it back out.

09_Face stays the only copy of the algorithm. Its data is in 03_Assets/Face,
written by 09_Face/工程/site_data.py. The mood model is not in the repository:
pass its folder to `site_capture.py --mood` for a local build that has it.
"""

import gzip
import importlib
import json
import struct
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
FACE = ROOT / "09_Face"
DATA = ROOT / "03_Assets/Face"
CODE = FACE / "工程"
# Downloaded only with 情绪识别 on. See 09_Face/README.md for where they come from.
MOOD = {"ort-lib": "ort.wasm.bundle.min.mjs", "ort-wasm": "ort-wasm-simd-threaded.wasm",
        "mood-model": "emotion.onnx", "glr-a": "glr_a.json", "glr-b": "glr_a.bin", "glr-c": "glr_b.onnx"}


def _read(path):
    return path.read_text(encoding="utf-8")


def _swap(text, old, new, what="player"):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected {what} source for the expressions pack: {old[:80]!r}")
    return text.replace(old, new)


def _between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@contextmanager
def _face_modules():
    """Import 09_Face's patch scripts without their local folders or weights."""
    names = ("shared", "render_face", "flesh", "rig", "detail", "mesh", "接入")
    kept = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    path, bytecode = sys.path[:], sys.dont_write_bytecode
    with TemporaryDirectory() as folder:
        run = Path(folder)

        def stub(name, **values):
            sys.modules[name] = ModuleType(name)
            vars(sys.modules[name]).update(values)

        stub("shared", RUN=run, HERE=CODE, BASE=FACE)
        stub("render_face", REPO=ROOT, RUNTIME=run)
        stub("flesh", payload=lambda: json.loads(_read(DATA / "flesh.json")))
        sys.path[:0] = [str(CODE), str(FACE / "基础"), str(FACE / "平涂")]
        sys.dont_write_bytecode = True
        try:
            yield {name: importlib.import_module(name) for name in ("detail", "mesh", "接入")}
        finally:
            sys.path[:], sys.dont_write_bytecode = path, bytecode
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(kept)


def _painter(runtime):
    """Her eyelids, brows, mouth and symbols, patched from the player's own code."""
    surface = _between(runtime, "const FaceSurface=(()=>{", "\n})();") + "\n})();\n"
    with _face_modules() as face:
        expressions = _read(face["detail"].build_detail())
        end = expressions.index("\n})();", expressions.index("const Expressions = (() => {"))
        expressions = expressions[expressions.index("const Expressions = (() => {"):end] + "\n})();\n"
        bend = _read(CODE / "mesh.js").replace("/*FLESH*/", json.dumps(face["mesh"].flesh.payload()))
        toon = face["mesh"].TOON
        # The flat-colour patch expects one page holding all of these parts.
        cut = "\n/*@part*/\n"
        page = cut.join(("<body>", "await window.Sand.ready;", surface, expressions,
                         _read(CODE / "tongue3d.js"), _read(CODE / "fx.js")))
        face["接入"].loader = lambda: ""
        parts = face["接入"].patch(page).split(cut)
    if len(parts) != 6:
        raise ValueError("Unexpected painter parts")
    surface, expressions, tongue, symbols = parts[2:]
    # Symbols are drawn over a region of the full stage instead of a square page.
    symbols = _swap(symbols, "bc.drawImage(src,0,0,960,960)", "bc.drawImage(src,...window.fxCrop,0,0,960,960)", "symbol")
    symbols = _swap(symbols, "[[tex,ctx.canvas],", "[[tex,window.fxFace],", "symbol")
    # The same painters draw Columbina from her own artwork: RIG moves their
    # windows, lash lines and irises. Without it every value is Sandrone's.
    for old, new in (
        ("X=327+180*side, Y=370;", "X=RIG?RIG.X[side]:327+180*side, Y=RIG?RIG.Y[side]:370;"),
        ("=lids[side].map(v=>", "=(RIG?RIG.lids:lids)[side].map(v=>"),
        ("const cx=side?49:82, cy=side?43:47;", "const [cx,cy]=RIG?RIG.iris[side]:side?[49,43]:[82,47];"),
        ("art.drawImage(part.image,part.x-447,part.y-475);",
         "art.drawImage(part.image,part.x-(RIG?RIG.mouth[0]:447),part.y-(RIG?RIG.mouth[1]:475));"),
        ("async function decode(src) {", "async function decode(src) {\n    if(typeof src!=='string')return src;"),
        ("ctx.fillStyle=`rgba(70,40,36,${.66*K})`", "ctx.fillStyle=`rgba(${RIG?.brow||'70,40,36'},${.66*K})`"),
        ("return c.map(v=>{v.sort((a,b)=>a-b);return Math.round(v[v.length>>1])});",
         "if(!c[0].length)return RIG&&keep.length?median(src):[150,70,72];\n"
         "      return c.map(v=>{v.sort((a,b)=>a-b);return Math.round(v[v.length>>1])});"),
    ):
        expressions = _swap(expressions, old, new, "painter")
    # Columbina's jaw shadow needs the offsets that were just uploaded.
    bend = _swap(bend, "    gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);\n  };",
                 "    gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);\n    return delta;\n  };", "mesh")
    bend = _swap(bend, "const lit=gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),'flesh');",
                 "const lit=lit_??=gl.getUniformLocation(program,'flesh');", "mesh")
    return "let lit_,RIG=null;\n" + "\n".join((bend, surface, expressions, tongue, symbols)), toon


# (player shader text, replacement). Checked here and applied in the browser,
# because the player's shaders are assembled at run time.
def _shader_edits(toon):
    return {
        "vertex": [("in vec2 p00,p10,p01,p11,uv,offset;", "in vec2 p00,p10,p01,p11,uv,offset;\nin vec4 slope;out vec4 hill;"),
                   (" tex=uv;world=part>0.5?xy:hinge;", " tex=uv;world=part>0.5?xy:hinge;hill=slope;")],
        "fragment": [("in vec2 tex,world;", "in vec2 tex,world;\nin vec4 hill;uniform vec3 flesh;uniform vec4 mood;"),
                     (" if(skin==0){frag=base;return;}", " " + toon)],
    }


def _worker_tools():
    """The two frame measurements, as text that can run beside the face model."""
    code = _read(CODE / "live_engine.js")
    mouth = _between(code, "  function mouthTool(){", "  // 量像素。").strip()
    pixels = _between(code, "  function pixelTool(){", "\n  function workerMain(").strip()
    return (f"()=>{{const flat=({mouth})(),measure=({pixels})(),"
            f"see=(({_between(_read(CODE / 'tongue_read.js'), 'function makeTongueRead', chr(10) + 'if(typeof module')})"
            f"({_read(CODE / 'tongue_net.json').strip()})).net;\n"
            "return (img,pts,mat)=>{const w=img.videoWidth||img.width,h=img.videoHeight||img.height,m=flat(img,w,h,pts,mat);"
            "return {px:measure(img,w,h,pts),mouth:m&&see(m),w,h}}}")


def face_pack(runtime):
    """One gzip file: length, symbol images, then JSON with the code and tables."""
    painter, toon = _painter(runtime)
    edits = _shader_edits(toon)
    solver = "\n".join(_read(CODE / name) for name in (
        "live.js", "emotion_fuse.js", "tongue_read.js", "puff_read.js", "face_read.js", "real_read.js",
        "glr_gpu.js", "emotion_engine.js"))
    code = "\n".join((
        "const EDITS=" + json.dumps(edits, ensure_ascii=False) + ";",
        """export function shaders(vertex,fragment){
  const edit=(text,list)=>list.reduce((s,[a,b])=>{
    if(s.split(a).length!==2)throw Error('播放器的着色器变了');
    return s.replace(a,()=>b);
  },text);
  return [edit(vertex,EDITS.vertex),edit(fragment,EDITS.fragment)];
}""",
        "export const probe=()=>" + json.dumps(_worker_tools(), ensure_ascii=False) + ";",
        "export async function dress(stage,art){\n'use strict';\nconst window={nbArt:art},{gl}=stage;",
        "const TOON=" + json.dumps(toon, ensure_ascii=False) + ";",
        "const program=stage.program??=columbinaProgram(gl);",
        painter, _read(SOURCE / "live_face_kit.js"), _read(SOURCE / "live_face_columbina.js"),
        "return stage.columbina?createColumbinaKit(window,stage):createFaceKit(window,stage);\n}",
        solver, _read(SOURCE / "live_face_solver.js"),
        "export {createFaceSolver,EmotionEngine as moodEngine};",
    ))
    images, art = b"", {}
    for file in sorted((DATA / "marks").glob("*.webp")):
        if file.name.startswith("."):
            continue
        data = file.read_bytes()
        art[file.stem] = [len(images), len(data)]
        images += data
    if len(art) != 13:
        raise ValueError(f"Expected 13 symbol images in {DATA / 'marks'}, found {len(art)}")
    tables = {key: json.loads(_read(path)) for key, path in {
        "head": DATA / "head.json", "tongue": CODE / "tongue_net.json", "puff": CODE / "puff_net.json",
        "face": CODE / "face_net.json", "real": CODE / "real_net.json"}.items()}
    head = json.dumps({"code": code, "tables": tables, "art": art}, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode()
    return gzip.compress(struct.pack("<I", len(images)) + images + head, 9, mtime=0)


def head_pack():
    """The 3D head of the camera card: the mesh in 03_Assets with its renderer."""
    raw = gzip.decompress((DATA / "head3d.bin.gz").read_bytes())
    size, = struct.unpack("<I", raw[:4])
    info = json.loads(raw[4 + size:])
    info["code"] = _read(CODE / "head3d.js") + _read(SOURCE / "live_head3d_pack.js")
    text = json.dumps(info, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    return gzip.compress(raw[:4 + size] + text, 9, mtime=0)


def _switch():
    """The part of the pack that is inlined in both pages."""
    return _read(SOURCE / "live_head3d.js") + _read(SOURCE / "live_face.js")


def mood_files(folder):
    """The optional mood model, compressed for a local build."""
    folder = Path(folder)
    return {key: gzip.compress((folder / name).read_bytes(), 9, mtime=0) for key, name in MOOD.items()}


def wire_live_face(runtime):
    """Let the player change painters, and pass camera results to the switch."""
    def swap(old, new):
        nonlocal runtime
        runtime = _swap(runtime, old, new)

    # The painter, its shader and its uniform locations change together.
    swap("function setup(){\n if(!gl)", "function setup(vs=vertex,fs=fragment){\n if(!gl)")
    swap("[[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]", "[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]")
    swap("['p00','p10','p01','p11','uv','offset'].forEach(", "['p00','p10','p01','p11','uv','offset','slope'].forEach(")
    swap("let renderedSample=null;", """let renderedSample=null,liveFace=null,plainFace=null;
function useFace(kit){
 if(kit===liveFace)return;
 if(!liveFace)plainFace={face,program,loc};
 else liveFace.hide();
 ({face,program,loc}=kit||plainFace);
 liveFace=kit;
 show(index);
}
async function buildFace(code,art){
 const own=loc,next={};
 try{next.program=setup(...code.shaders(vertex,fragment));next.loc=loc}
 finally{loc=own;gl.useProgram(program)}
 const kit=await code.dress({gl,canvas,program:next.program,layers:model.layers,reference:model.reference},art);
 return Object.assign(kit,next);
}""")
    # A solved frame replaces the tracked expression, never the head or hands.
    swap(" const capture=tracked&&!thumbnail,body=", " const capture=tracked&&!thumbnail,kit=capture&&liveFace?.sample?liveFace:null,body=")
    swap("     const live={...tracked.face,clock:trackClock,", "     const live={...(kit?kit.channels(current,window.Facecap.mic.running?tracked.face.open:0):tracked.face),clock:trackClock,")
    swap("     const tune={...current,gazeX:current.gazeX+tracked.gazeX,gazeY:current.gazeY+tracked.gazeY};",
         "     const gaze=kit?kit.sample:tracked;\n"
         "     const tune={...current,gazeX:current.gazeX+gaze.gazeX,gazeY:current.gazeY+gaze.gazeY};")
    swap(" function paint(name,matrix=identity,front=0,shape=null,bend=null,twist=0){",
         " liveFace?.begin(kit&&{x,y,roll,root,crop,tilt:tracked.roll+current.roll});\n"
         " function paint(name,matrix=identity,front=0,shape=null,bend=null,twist=0){")
    swap("   gl.bindTexture(gl.TEXTURE_2D,face.get(name)||texture);\n",
         "   gl.bindTexture(gl.TEXTURE_2D,face.get(name)||texture);\n   liveFace?.layer(name);\n")
    swap("   if(!/^(上臂|宽袖|袖口)/.test(name))paint(name);\n }",
         "   if(!/^(上臂|宽袖|袖口)/.test(name)){liveFace?.before(name);paint(name);liveFace?.after(name,paint)}\n }")
    swap("   if(lower>0&&lower<1)gl.uniform3f(loc.sleevePlane,0,0,1);\n }\n}",
         "   if(lower>0&&lower<1)gl.uniform3f(loc.sleevePlane,0,0,1);\n }\n if(!thumbnail)liveFace?.finish();\n}")
    # The springs run at display rate. Anything thrown inside returns to the
    # usual face on the next frame.
    swap("   if(!bodyFrame&&tracked===renderedSample&&", "   if(!liveFace&&!bodyFrame&&tracked===renderedSample&&")
    swap(" if(n!==index)show(n,h);\n else if(drift||h||interacting||tracked)render(n,mode,zoom,h);",
         " try{\n"
         "  if(liveFace&&tracked)liveFace.advance(dt,tracked);\n"
         "  if(n!==index)show(n,h);\n"
         "  else if(drift||h||interacting||tracked)render(n,mode,zoom,h);\n"
         " }catch(e){\n"
         "  if(!liveFace)throw e;\n"
         "  const kit=liveFace;useFace(null);kit.failed(e);\n"
         " }")
    swap("   faceSurface:()=>facePoints,", "   faceSurface:()=>facePoints,\n   faceKit:{build:buildFace,use:useFace},")

    # The camera controller reports to the switch, which may be off.
    swap("  if(out){last=out;s.track(tracker.calibrated?out:neutral)}",
         "  if(out){last=out;s.track(tracker.calibrated?out:neutral)}\n  FaceTrial.observe(result,t,window.Handcap?.last());")
    swap("  engine.start(video,onResult);\n  restartBody();\n  window.Handcap?.start(video);",
         "  engine.start(video,onResult);\n  restartBody();\n  window.Handcap?.start(video);\n  FaceTrial.start({engine,video});")
    swap("  fitting.disconnect();\n  window.Handcap?.stop();", "  fitting.disconnect();\n  FaceTrial.stop();\n  window.Handcap?.stop();")
    swap("  fitting.cancel();tracker?.calibrate();restartBody();", "  fitting.cancel();tracker?.calibrate();restartBody();FaceTrial.calibrate();")
    return _switch() + runtime


# MediaPipe's own outlines: face, eyes, lips outside and inside, nose, brows.
CONTOURS = [
    [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
     148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10],
    [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7, 33],
    [362, 398, 384, 385, 386, 387, 388, 466, 263, 249, 390, 373, 374, 380, 381, 382, 362],
    [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146, 61],
    [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95, 78],
    [168, 6, 197, 195, 5, 4, 1], [70, 63, 105, 66, 107], [336, 296, 334, 293, 300],
]


def wire_columbina_face(runtime):
    """The same switch on Columbina's page, over her own stage."""
    def swap(old, new):
        nonlocal runtime
        runtime = _swap(runtime, old, new, "Columbina")

    swap("   return {draw,close,gl};", "   return {draw,close,gl,layers};")
    # Her skeleton preview gets full contours, as fine as Sandrone's.
    swap("""for(const ids of [[10,338,284,356,454,361,397,377,152,148,172,132,234,127,54,109,10],
    [33,159,133,145,33],[362,386,263,374,362],[61,0,291,17,61],[168,1],[70,105,107],[336,334,300]]){""",
         "for(const ids of " + json.dumps(CONTOURS, separators=(",", ":")) + "){")
    swap("function frameFor(dt,p){", """let liveFace=null;
function useFace(kit){if(kit===liveFace)return;liveFace?.hide();liveFace=kit}
function buildFace(code,art){
 return code.dress({columbina:true,gl:stage.gl,canvas,stage,layers,bodyMotion,cell:NineGrid.cell},art);
}
function drawFrame(dt){
 const p=sample(dt),kit=liveFace;
 try{
  if(kit&&p.tracked)kit.advance(dt,p);
  stage.draw(frameFor(dt,p));
  if(kit){if(p.tracked)kit.finish();else kit.hide()}
 }catch(e){
  if(!kit)throw e;
  useFace(null);kit.failed(e);
 }
}
function frameFor(dt,p){""")
    swap(" chinLight(pose,p);chestMotion", " const kit=p.tracked&&liveFace?.sample?liveFace:null;p.dt=dt;\n"
         " kit?.dress(pose,p,state.params);\n chinLight(pose,p);chestMotion")
    swap("palms.place(pose,p,dt);trackLocks(pose);return pose", "palms.place(pose,p,dt);trackLocks(pose);kit?.place(pose);return pose")
    swap("  return {...c,yaw:p.yaw?", "  return {...c,tracked:true,yaw:p.yaw?")
    swap("if(current?.running)resetTrack(current)}", "if(current?.running){resetTrack(current);FaceTrial.calibrate()}}")
    swap("stage.draw(frameFor(dt,sample(dt)));", "drawFrame(dt);")
    swap("window.Columbina={\n", "window.Columbina={\n faceKit:{build:buildFace,use:useFace},\n")
    swap("globalThis.ColumbinaCam?.onFace?.(result,t,s.result)\n   });",
         "globalThis.ColumbinaCam?.onFace?.(result,t,s.result);FaceTrial.observe(result,t,{hands:s.hands,t:s.handAt})\n   });\n"
         "   FaceTrial.start({engine:tasks.face,video});")
    swap("  current=null;latest=null;error=why;", "  current=null;latest=null;error=why;FaceTrial.stop();")
    return _switch() + runtime


def face_style():
    return _read(SOURCE / "live_face.css")
