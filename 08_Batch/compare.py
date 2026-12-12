"""Create a stand-alone, synchronized A/B viewer from two local batch outputs."""

import argparse
import base64
from html import escape
import json
import os
from pathlib import Path
import re
import struct
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
MODEL_TAG = '<script id="model" type="application/json">'
PNG = "data:image/png;base64,"


def read_model(folder):
    """Read only inert JSON. No markup or scripts from the input page are run."""
    source = (folder / "index.html").read_text(encoding="utf-8")
    if source.count(MODEL_TAG) != 1:
        raise ValueError(f"{folder.name} 缺少唯一的模型数据")
    raw, end, _ = source.partition(MODEL_TAG)[2].partition("</script>")
    if not end:
        raise ValueError(f"{folder.name} 的模型数据不完整")
    rig = json.loads(raw)
    if (
        not isinstance(rig, dict)
        or not isinstance(rig.get("layers"), list)
        or not rig["layers"]
    ):
        raise ValueError(f"{folder.name} 没有可比较的图层")
    if not all(
        key in rig for key in ("canvas", "mesh", "eyes", "face", "anchors", "title")
    ):
        raise ValueError(f"{folder.name} 缺少播放器参数")
    if "bg" in rig and not re.fullmatch(r"#[\da-fA-F]{6}", str(rig["bg"])):
        raise ValueError(f"{folder.name} 需要六位背景色")
    for i, layer in enumerate(rig["layers"], 1):
        src = layer.get("src") if isinstance(layer, dict) else None
        if not isinstance(src, str) or not src.startswith(PNG):
            raise ValueError(f"{folder.name} 第 {i} 层必须使用内嵌 PNG")
        image = base64.b64decode(src[len(PNG) :], validate=True)
        if (
            not image.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            or len(image) < 24
            or struct.unpack(">II", image[16:24]) != (layer["w"], layer["h"])
        ):
            raise ValueError(f"{folder.name} 第 {i} 层的 PNG 尺寸或格式不符")
    # Only link out to the original if its entire wrapper is the known player.
    # Different versions and extra markup never enter the comparison document.
    trusted = (HERE / "player.html").read_text(encoding="utf-8")
    return rig, source == trusted.replace("__RIG__", js_data(rig))


def static_check(old, new):
    """Compare previews with no resizing or registration, separately from neutralDiff."""
    from PIL import Image, ImageChops, ImageStat

    files = [folder / "preview.png" for folder in (old, new)]
    if any(not p.is_file() or p.is_symlink() for p in files):
        return "缺少预览图，未进行两图像素对照。"
    with (
        Image.open(files[0], formats=("PNG",)) as a,
        Image.open(files[1], formats=("PNG",)) as b,
    ):
        if a.size != b.size:
            return "两张预览图尺寸不同，未进行逐像素对照。"
        delta = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        mean = sum(ImageStat.Stat(delta).mean) / 3
        return f"预览图对照（{a.width} × {a.height}）RGB 每通道平均绝对差 {mean:.2f} / 255。"


def js_data(value):
    # Inert script elements still recognize a literal HTML closing tag.
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")


def player():
    # The original page's renderer is the single source of pose and physics logic.
    template = (HERE / "player.html").read_text(encoding="utf-8")
    if (
        template.count(MODEL_TAG + "__RIG__</script>") != 1
        or "window.Rig={pose,ready:" not in template
    ):
        raise ValueError("当前 player.html 未提供所需的模型占位符或 Rig.pose 接口")
    return template.replace("</head>", _CANVAS + "</head>").replace(
        "</body>", _BRIDGE + "</body>"
    )


def panel(folder, rig, side, output, can_link):
    reuse = {
        "painted": "原生分层 · 未复用",
        "automatic": "自动分件 · 未复用",
        "restored": "已复用同源精修稿",
    }.get(rig.get("binding"), "无精修复用记录")
    title = escape(str(rig["title"]))
    diff = rig.get("neutralDiff")
    audit = (
        f"正面差异 {diff:,} 像素"
        if type(diff) is int and diff >= 0
        else "无正面差异记录"
    )
    link = ""
    if can_link:
        href = quote(os.path.relpath(folder / "index.html", output.parent), safe="/")
        link = f'<a target="_blank" rel="noopener" href="{href}">原模型 ↗</a>'
    return (
        f"<article><header><b>{side}</b><h2>{title}</h2></header>"
        '<div class="scene"><iframe sandbox="allow-scripts" tabindex="-1" '
        f'title="{title}"></iframe><p role="status">载入分件…</p></div>'
        f"<footer><strong>{len(rig['layers'])} 层</strong><span>{reuse}</span>"
        f"<span>{audit}</span>{link}</footer>"
        f'<script type="application/json">{js_data(rig)}</script></article>'
    )


def compare(old, new, output):
    old, new = Path(old).resolve(), Path(new).resolve()
    output = Path(output).resolve()
    if (
        output.suffix.lower() != ".html"
        or output.parent in (old, new)
        and output.name.casefold() in ("index.html", "layers.html")
    ):
        raise ValueError("请指定独立的对照 HTML 文件，不能覆盖模型页")
    (a, can_link_a), (b, can_link_b) = read_model(old), read_model(new)
    page = (
        '<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
        "frame-src 'self' about:; base-uri 'none'; form-action 'none'\">"
        f"<title>双模型对照 · {escape(str(b['title']))}</title><style>{_STYLE}</style></head>"
        '<body><main><div class="top"><h1>双模型对照</h1><span>拖动任一画面，同步转头</span></div>'
        '<div class="workspace"><section aria-label="模型对照">'
        + panel(old, a, "参考", output, can_link_a)
        + panel(new, b, "新图", output, can_link_b)
        + "</section>"
        + _CONTROLS
        + f'<p class="note">{static_check(old, new)}正面差异来自制模记录，分别比较各自的正面合成与输入原画。复用指使用已有精修稿。</p>'
        + f'</main><script id="player" type="application/json">{js_data(player())}</script>'
        + f"<script>{_SYNC}</script></body></html>"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")


_CANVAS = """
<style>
html,body{margin:0;height:100%;overflow:hidden}
main,.viewer,#stage{display:block;width:100%;height:100%}
#stage{display:grid;place-items:center}
#stage canvas{width:min(100vw,100vh * var(--ratio));height:auto}
header,aside,footer,#failure{display:none}
</style>
"""

# The two opaque-origin frames accept only poses from their own parent. The same
# sampled pose (including time) is sent to both, even when rendering file://.
_BRIDGE = """
<script>
Rig.ready.then(()=>{
  Rig.pose({});
  window.onmessage=e=>{
    if(e.source===parent && e.data?.type==='pose') Rig.pose(e.data.values);
  };
  parent.postMessage({type:'ready'},'*');
}).catch(e=>parent.postMessage({type:'error',message:e.message},'*'));
</script>
"""

_STYLE = """
:root{font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;
  color:#213432;background:#f3f6f5;--accent:#116657;--quiet:#60736f;--edge:#dce5e2}
*{box-sizing:border-box}
h1,h2,h3,p,body{margin:0}
main{max-width:1780px;margin:auto;padding:clamp(14px,2.3vw,38px)}
.top,header,footer,label,.bar{display:flex;gap:10px;align-items:center}
.top,.bar{justify-content:space-between}
.top{margin-bottom:15px}
h1{font-size:21px;letter-spacing:.035em}
.top span,.note{color:var(--quiet);font-size:13px}
.workspace{display:grid;grid-template-columns:minmax(0,1fr) 252px;gap:17px;align-items:start}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
article,aside{background:white;border:1px solid var(--edge);border-radius:13px;overflow:hidden}
header{padding:14px}
header b{color:var(--accent);background:#e7f3ee;font-size:12px;padding:2px 7px;border-radius:5px;white-space:nowrap}
h2{font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.scene{position:relative;width:100%;aspect-ratio:4/5;max-height:calc(100dvh - 231px);min-height:245px;
  touch-action:none;user-select:none;cursor:grab;background:#e9eff1}
.scene:active{cursor:grabbing}
.scene p{position:absolute;inset:0;display:grid;place-items:center;color:var(--quiet);padding:10px;text-align:center}
.scene p[hidden]{display:none}
iframe{display:block;border:0;width:100%;height:100%;pointer-events:none}
footer{font-size:12px;padding:12px 15px;gap:4px 14px;flex-wrap:wrap;color:var(--quiet)}
strong,a{color:var(--accent);white-space:nowrap}
a{margin-left:auto;text-decoration:none}
a:hover{text-decoration:underline}
aside{padding:17px}
.controls{margin-top:16px}
h3{font-size:15px}
button,input{font:inherit;color:inherit;cursor:pointer;accent-color:var(--accent)}
button{font-size:13px;border:none;border-radius:7px;padding:10px 4px;background:#edf2f0;white-space:nowrap}
button:hover{color:var(--accent);background:#e1eee8}
button[aria-pressed=true]{color:white;background:var(--accent)}
button:disabled{opacity:.55;cursor:default}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
#reset{font-size:13px;padding:4px 9px;background:none;color:var(--accent)}
#views,.actions{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:10px}
#views b{font-size:14px;font-weight:400;margin-right:5px}
label{font-size:13px;margin-top:14px}
input{margin:0;flex:1;min-width:0}
output{width:34px;text-align:right;color:var(--quiet);font-variant-numeric:tabular-nums}
#play{margin-top:16px;width:100%;background:#dceee7;color:var(--accent);font-weight:600}
#play[aria-pressed=true]{background:var(--accent);color:white}
.note{margin-top:12px}
@media(max-width:950px){
 .workspace{display:block}
 aside{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:13px}
 .controls{margin-top:0}
 .scene{max-height:55dvh;min-height:0}
 footer{padding:10px;gap:3px 9px}
}
@media(max-width:590px){
 main{padding:12px}
 h1{font-size:17px}
 .top{margin-bottom:10px}
 .top span,.note{font-size:11px}
 section{gap:7px}
 header{align-items:flex-start;flex-direction:column;gap:4px;padding:9px}
 header b{font-size:11px}
 h2{font-size:12px;max-width:100%;white-space:normal;overflow-wrap:anywhere;height:3em;
    display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
 footer{font-size:11px;flex-direction:column;align-items:flex-start;padding:8px}
 footer a{margin:0}
 aside{display:block;margin-top:10px;padding:11px}
 #views,.actions{gap:5px;margin-top:6px}
 .actions{margin-top:11px}
 #views button,.actions button{padding:8px 3px}
 label{margin-top:10px}
 #play{margin-top:10px;padding:9px 0}
}
"""

_CONTROLS = """
<aside aria-label="同步控制">
  <div><div class="bar"><h3>同步转头</h3><button id="reset">复位</button></div>
    <div id="views" aria-label="九向转头"></div>
  </div>
  <div class="controls">
    <div class="actions">
      <button id="blink">眨眼</button>
      <button id="closed" aria-pressed="false">闭眼</button>
      <button id="mouth" aria-pressed="false">张口</button>
    </div>
    <label>风力<input type="range" min="0" max="150" step="5" value="0"><output>0%</output></label>
    <button id="play" aria-pressed="false">转头演示</button>
  </div>
</aside></div>
"""

_SYNC = """
'use strict';
const $ = s => document.querySelector(s);
const frames = [...document.querySelectorAll('iframe')];
const ready = new Set();
const state = {x:0, y:0, mouth:0, wind:0, blink:0, time:0};
const clamp = x => Math.max(-1, Math.min(1,x));
let playing=false, blinkStart=-1, demoStart=0, previous=0, drag=null;
const buttons=['左上','抬头','右上','向左','正面','向右','左下','低头','右下'].map((label,i)=>{
  const x=i%3-1, y=1-Math.floor(i/3);
  const button=document.createElement('button');
  const symbol=document.createElement('b');
  symbol.textContent=['↖','↑','↗','←','◎','→','↙','↓','↘'][i];
  symbol.setAttribute('aria-hidden','true');
  button.append(symbol,label);
  button.onclick=()=>{playing=false;state.x=x;state.y=y;update()};
  $('#views').append(button);
  return {x,y,button};
});
function draw(t=performance.now()){
  const pose={...state};
  if(blinkStart>=0){
    const step=Math.max(0,(t-blinkStart)/520);
    pose.blink=step>=1 ? 0 : Math.min(1, Math.sin(Math.PI*step)*1.5);
    if(step>=1)blinkStart=-1;
  }
  for(const frame of ready)frame.contentWindow.postMessage({type:'pose',values:pose},'*');
}
function update(){
  for(const {x,y,button} of buttons)button.setAttribute('aria-pressed',!playing&&x===state.x&&y===state.y);
  $('#closed').setAttribute('aria-pressed',!!state.blink);
  $('#mouth').setAttribute('aria-pressed',!!state.mouth);
  $('#play').setAttribute('aria-pressed',playing);
  $('#play').textContent=playing?'暂停演示':'转头演示';
  $('input').value=Math.round(state.wind*100);
  $('output').textContent=$('input').value+'%';
  draw();
}
function reset(){
  playing=false;blinkStart=-1;drag=null;
  for(const key of Object.keys(state))state[key]=0;
  update();
}
$('#reset').onclick=reset;
$('#closed').onclick=()=>{blinkStart=-1;state.blink=1-state.blink;update()};
$('#blink').onclick=()=>{state.blink=0;blinkStart=performance.now();update()};
$('#mouth').onclick=()=>{state.mouth=1-state.mouth;update()};
$('input').oninput=e=>{state.wind=Number(e.target.value)/100;update()};
$('#play').onclick=()=>{
  playing=!playing;
  if(playing)demoStart=performance.now();
  update();
};
function animate(t){
  requestAnimationFrame(animate);
  if((!playing&&!state.wind&&blinkStart<0)||t-previous<1000/36)return;
  previous=t;
  if(playing){
    const elapsed=(t-demoStart)/1000;
    state.x=.95*Math.sin(elapsed*1.21);
    state.y=.82*Math.sin(elapsed*1.77);
  }
  if(state.wind)state.time=t/1000;
  draw(t);
}
for(const scene of document.querySelectorAll('.scene')){
  scene.ondblclick=reset;
  scene.onpointerdown=e=>{
    if(e.button!==0||!e.isPrimary)return;
    scene.setPointerCapture(e.pointerId);
    playing=false;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,fromX:state.x,fromY:state.y};
    update();
  };
  scene.onpointermove=e=>{
    if(!drag||drag.id!==e.pointerId)return;
    const scale=Math.min(scene.clientWidth,scene.clientHeight)*.32;
    state.x=clamp(drag.fromX+(e.clientX-drag.x)/scale);
    state.y=clamp(drag.fromY-(e.clientY-drag.y)/scale);
    update();
  };
  scene.onpointercancel=scene.onlostpointercapture=scene.onpointerup=()=>{drag=null};
}
window.addEventListener('message',event=>{
  const frame=frames.find(f=>f.contentWindow===event.source);
  if(!frame)return;
  const status=frame.nextElementSibling;
  if(event.data?.type==='ready'){
    status.hidden=true;
    ready.add(frame);
    draw();
  }else if(event.data?.type==='error'){
    status.textContent=event.data.message||'模型载入失败';
  }
});
const template=JSON.parse($('#player').textContent);
$('#player').remove();
for(const frame of frames){
  const script=frame.closest('article').querySelector('script');
  frame.srcdoc=template.replace('__RIG__',()=>script.textContent);
  script.remove();
}
update();
requestAnimationFrame(animate);
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="参考模型成品目录")
    parser.add_argument("new", type=Path, help="新模型成品目录")
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="对照 HTML 路径"
    )
    args = parser.parse_args()
    try:
        compare(args.old, args.new, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(args.output.resolve())


if __name__ == "__main__":
    main()
