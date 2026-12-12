"""Build an offline contact sheet from a finished portrait's ordered PNG layers."""

from html import escape
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image


def write_sheet(folder, title):
    """Write layers.html beside preview.png, keeping all original PNGs in place."""
    folder = Path(folder)
    layers = folder / "layers"
    layout = layers / "layout.json"
    output = folder / "layers.html"
    if any(p.is_symlink() for p in (layers, layout, folder / "preview.png", output)):
        raise ValueError("分件一览不支持符号链接")
    data = json.loads(layout.read_text(encoding="utf-8"))
    width, height = map(int, data["canvas"])
    cards = []
    hidden = 0
    for index, row in enumerate(data["layers"], 1):
        name = row["file"]
        if (
            not isinstance(name, str)
            or not name.lower().endswith(".png")
            or any(c in "/\\:" or ord(c) < 32 for c in name)
            or (layers / name).is_symlink()
        ):
            raise ValueError(f"第 {index} 层的 PNG 文件名无效")
        # Read only the PNG header, so even the smallest highlight's size is exact.
        with Image.open(layers / name, formats=("PNG",)) as image:
            w, h = image.size
        url = "layers/" + quote(name, safe="")
        label = escape(row["name"] or "未命名图层")
        # Expression variants can be hidden in the neutral pose regardless of group.
        badge = ""
        if not row["visible"]:
            hidden += 1
            badge = " <em>默认隐藏</em>"
        cards.append(
            f'<button class="layer" type="button" aria-haspopup="dialog">'
            f'<span class="tile grid"><img src="{url}" loading="lazy" decoding="async" alt=""></span>'
            f'<span class="name"><b>{index:03d}</b> {label}</span>'
            f'<span class="meta">{w} × {h} px{badge}</span></button>'
        )
    count = len(cards)
    title = escape(str(title))
    output.write_text(
        f'<!doctype html><html lang="zh-Hans"><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title} · 分件一览</title><style>{_STYLE}</style>"
        '<body><main><header><a href="preview.png" title="查看完整立绘">'
        '<img src="preview.png" alt="完整立绘"></a><div>'
        f"<p>分件一览</p><h1>{title}</h1>"
        f'<div class="stats"><strong>{count} 层</strong><span>{count - hidden} 层可见</span>'
        f"<span>{hidden} 层默认隐藏</span><span>画布 {width} × {height} px</span></div>"
        "</div></header>"
        '<div class="tools"><input type="search" aria-label="搜索分件" placeholder="搜索分件名称或编号">'
        '<label><input type="checkbox"> 只看隐藏层</label></div>'
        '<section aria-label="分件，按图层顺序排列">\n' + "\n".join(cards) + _VIEWER,
        encoding="utf-8",
    )


_STYLE = """
*{box-sizing:border-box}
body{margin:0;color:#203431;background:#f4f7f6;font:14px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1500px;margin:auto;padding:clamp(16px,4vw,54px)}
header,.stats,.tools,.meta,footer{display:flex;align-items:center;gap:12px}
header{gap:clamp(16px,3vw,34px)}
header img{display:block;object-fit:contain;width:clamp(90px,12vw,160px);aspect-ratio:4/5;background:white;border-radius:10px}
h1,h2,p{margin:0;overflow-wrap:anywhere}
h1{margin:4px 0 10px;font-size:clamp(20px,2.5vw,32px);line-height:1.3}
p,b,strong,a{color:#126656;font-weight:600}
.stats{flex-wrap:wrap;gap:3px 20px;color:#536865}
button,input{font:inherit;color:inherit;border:1px solid #dce5e2;background:white;border-radius:8px;padding:8px 12px}
button,label,input[type=checkbox]{cursor:pointer;accent-color:#126656}
button:hover,button:focus-visible,input:focus-visible{border-color:#368471;outline:2px solid #a0cec2}
button:disabled{cursor:default;color:#87948f;outline:none}
.tools{margin:24px 0 16px;justify-content:space-between}
.tools label{white-space:nowrap;color:#536865}
input[type=search]{width:min(320px,60%)}
section{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:16px}
.layer{padding:0;overflow:hidden;text-align:left;display:flex;flex-direction:column;border-radius:12px}
.grid{display:grid;place-items:center;background:repeating-conic-gradient(#e8eeec 0 25%,#f9fbfa 0 50%) 0 0/20px 20px}
.tile{width:100%;height:180px;padding:14px}
.grid img{width:100%;height:100%;min-width:0;min-height:0;object-fit:contain}
.name,.meta{padding:0 13px;width:100%}
.name{margin:12px 0 6px;overflow-wrap:anywhere;font-weight:550}
b{margin-right:5px;font-size:12px}
.meta{margin:auto 0 12px;justify-content:space-between;flex-wrap:wrap;gap:3px;color:#5f706c;font-size:12px}
em{font-style:normal;border-radius:4px;background:#edf1f6;color:#59677e;padding:1px 5px}
dialog{padding:16px;color:inherit;width:min(830px,96vw);border:0;border-radius:14px}
dialog::backdrop{background:#0e211ed1}
body:has(dialog[open]){overflow:hidden}
dialog .grid{height:57vh;height:57dvh;border-radius:8px;padding:14px}
h2{font-size:16px;max-height:12vh;overflow:auto;margin:0 0 12px}
footer{margin-top:14px;gap:8px}
footer a{margin-right:auto}
[hidden]{display:none}
@media(max-width:540px){
  body{font-size:13px}
  section{gap:10px;grid-template-columns:repeat(2,minmax(0,1fr))}
  .tile{height:128px}
  .meta,.name{padding:0 8px;font-size:12px}
  footer button{padding:8px}
  dialog{padding:11px}
}
"""

_VIEWER = """
</section>
<p id="empty" role="status" hidden>没有符合条件的分件</p></main>
<dialog aria-labelledby="caption">
  <h2 id="caption"></h2>
  <div class="grid"></div>
  <footer><a target="_blank" rel="noopener">查看原图</a>
    <button id="prev">上一层</button><button id="next">下一层</button>
    <button id="close">关闭</button></footer>
</dialog>
<script>
const $ = selector => document.querySelector(selector);
const cards = [...document.querySelectorAll('.layer')];
const modal = $('dialog');
const preview = new Image();
let current, shown = cards;
function filter() {
  const query = $('input[type=search]').value.trim().toLowerCase();
  const hiddenOnly = $('input[type=checkbox]').checked;
  shown = cards.filter(card => {
    const hit = card.querySelector('.name').textContent.toLowerCase().includes(query);
    card.hidden = !hit || (hiddenOnly && !card.querySelector('em'));
    return !card.hidden;
  });
  $('#empty').hidden = !!shown.length;
}
function view(index) {
  current = index;
  const card = shown[index];
  const url = card.querySelector('img').getAttribute('src');
  const name = card.querySelector('.name').textContent;
  $('#caption').textContent = name + ' · ' + card.querySelector('.meta').innerText.replace(/\\n/g,' ');
  preview.src = url;
  preview.alt = name;
  $('dialog a').href = url;
  $('#prev').disabled = index === 0;
  $('#next').disabled = index === shown.length - 1;
  if (!modal.open) {
    $('dialog .grid').append(preview);
    modal.showModal();
  }
}
for (const card of cards) card.onclick = () => view(shown.indexOf(card));
$('.tools').oninput = filter;
$('#prev').onclick = () => view(current-1);
$('#next').onclick = () => view(current+1);
$('#close').onclick = () => modal.close();
modal.onkeydown = event => {
  if (event.key === 'ArrowLeft') $('#prev').click();
  if (event.key === 'ArrowRight') $('#next').click();
};
filter();
</script></body></html>
"""
