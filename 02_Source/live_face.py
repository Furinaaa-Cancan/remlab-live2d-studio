"""Pack the expressions of 09_Face as an optional download for Sandrone's page.

The page keeps her usual tracker and painter untouched. This adds a switch,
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
    bend = _swap(bend, "const lit=gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),'flesh');",
                 "const lit=lit_??=gl.getUniformLocation(program,'flesh');", "mesh")
    return "let lit_;\n" + "\n".join((bend, surface, expressions, tongue, symbols)), toon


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
        "export async function dress(stage,art){\n'use strict';\nconst window={nbArt:art},{gl,program}=stage;",
        painter, _read(SOURCE / "live_face_kit.js"),
        "return createFaceKit(window,stage);\n}",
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
         "  if(out){last=out;s.track(tracker.calibrated?out:neutral)}\n  FaceTrial.observe(result,t);")
    swap("  engine.start(video,onResult);\n  restartBody();\n  window.Handcap?.start(video);",
         "  engine.start(video,onResult);\n  restartBody();\n  window.Handcap?.start(video);\n  FaceTrial.start({engine,video});")
    swap("  fitting.disconnect();\n  window.Handcap?.stop();", "  fitting.disconnect();\n  FaceTrial.stop();\n  window.Handcap?.stop();")
    swap("  fitting.cancel();tracker?.calibrate();restartBody();", "  fitting.cancel();tracker?.calibrate();restartBody();FaceTrial.calibrate();")
    return _read(SOURCE / "live_face.js") + runtime


def face_style():
    return _read(SOURCE / "live_face.css")
