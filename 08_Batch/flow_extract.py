#!/usr/bin/env python3
"""Read Google Flow Image Extract via the installed Tabbit skill CLI, Python 3.10+ / Pillow.

  python3 flow_extract.py export --out layers --tab A=123 --tab B=456
  python3 flow_extract.py queue --out layers --jobs jobs.json --dry-run
  python3 flow_extract.py queue --out layers --jobs jobs.json --execute --accept-credits --max-actions 3

jobs.json: [{"name":"A","tab":123,"image":"input.png","split":["Layer 2","Layer 2 · Front"]}]
Images resolve relative to jobs.json. Each job needs a different, already open, empty
Image Extract tool. No resets, automatic retries, payment prompts or project creation.
The action limit counts one upload or one split as one action. It is not a price.
If a job was interrupted, inspect the browser, then use export into a fresh directory.
Set TABBIT_PLAYWRIGHT_INSTANCE to the ID reported by tabbit-cli diagnose, or use --instance.
"""

import argparse
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
import uuid

from PIL import Image


class Blocked(Exception):
    pass


class MissingResponse(Blocked):
    pass


def require(ok, detail):
    if not ok:
        raise Blocked(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def event(**values):
    print(json.dumps(values, ensure_ascii=False), flush=True)


def numeric(value, label, low, high):
    require(
        type(value) in (int, float) and math.isfinite(value) and low <= value <= high,
        f"Invalid {label}",
    )
    return int(value) if value == int(value) else value


def store(obj, dest):
    """Publish a complete manifest only after the image bytes and geometry verify."""
    require(
        not dest.exists() and not dest.is_symlink(),
        f"Output already exists: {dest.name}",
    )
    canvas = obj["canvas"]
    require(
        len(canvas) == 2 and all(type(i) is int and 0 < i <= 32768 for i in canvas),
        "Invalid canvas",
    )
    parts = obj["frontToBack"]
    require(1 <= len(parts) <= 12, "Unexpected layer count")
    manifest = dict(url=obj["url"], canvas=canvas, frontToBack=[])
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".reading-") as temp:
        folder = Path(temp) / "output"
        folder.mkdir()
        for n, row in enumerate(parts, 1):
            head, encoded = row["data"].split(",", 1)
            kinds = {
                "data:image/png;base64": "PNG",
                "data:image/jpeg;base64": "JPEG",
                "data:image/webp;base64": "WEBP",
            }
            require(head in kinds, f"Unsupported source in layer {n}")
            blob = base64.b64decode(encoded, validate=True)
            ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[kinds[head]]
            name = row["name"].strip()
            stem = f"{n:02d}_" + re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name)[:50]
            wh = row["display"]
            require(
                len(wh) == 2
                and all(type(v) is int and 0 < v <= 32768 for v in wh)
                and math.prod(wh) <= 80_000_000,
                f"Invalid display dimensions at layer {n}",
            )
            x, y = [numeric(row[k], k, -100000, 100000) for k in ("x", "y")]
            opacity = numeric(row["opacity"], "opacity", 0, 100)
            item = dict(
                name=name, size=f"{wh[0]}×{wh[1]}", x=x, y=y, scale=100, opacity=opacity
            )
            with Image.open(io.BytesIO(blob)) as raw:
                require(
                    raw.format == kinds[head]
                    and list(raw.size) == row["native"]
                    and raw.width * raw.height <= 80_000_000,
                    f"Decoded dimensions differ at {n}",
                )
                raw.load()
                if n < len(parts):
                    require(
                        "A" in raw.getbands() or "transparency" in raw.info,
                        f"Foreground layer {n} lacks alpha",
                    )
                if list(raw.size) == wh:
                    item["file"] = stem + "." + ext
                    (folder / item["file"]).write_bytes(blob)
                else:
                    source = folder / "Flow原件"
                    source.mkdir(exist_ok=True)
                    item["nativeFile"] = f"Flow原件/{stem}.{ext}"
                    item["nativeSize"] = list(raw.size)
                    (folder / item["nativeFile"]).write_bytes(blob)
                    item["file"] = stem + ".png"
                    raw.convert("RGBA").resize(
                        tuple(wh), Image.Resampling.LANCZOS
                    ).save(folder / item["file"])
            manifest["frontToBack"].append(item)
        (folder / "原位.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        require(
            not dest.exists() and not dest.is_symlink(),
            f"Output appeared during export: {dest.name}",
        )
        folder.rename(dest)
    return len(parts)


# Read a single coherent DOM snapshot. The 3-D camera's zoom and rotate are viewer
# effects; use the untransformed plane content and original data URL instead.
PROLOGUE = r"""
const ensure=(cond,msg)=>{if(!cond)throw Error('FLOW_GUARD:'+msg)};
const root='iframe[src*="flow-applet-runner"]';
const route=()=>{const u=new URL(page.url());return u.origin+u.pathname};
ensure(route()===arg.route,'wrong_project');
ensure(await page.locator(root).count()===1,'missing_or_duplicate_applet');
const app=page.frameLocator(root), rows=app.locator('.fl-layer-row');
const blocked=/sign in|log in|verify your identity|captcha|insufficient credits|buy credits|登录|验证码|余额不足|额度不足/i;
async function safe(){
  ensure(route()===arg.route,'project_changed');
  for(const scope of [page,app]){
    ensure(await scope.locator('[role="dialog"]:not(#extractionStartModal):not(#extractionStartCard):visible,dialog[open]:visible').count()===0,'unexpected_dialog');
    ensure(await scope.locator('input[type=password]:visible,iframe[title*=captcha i]:visible').count()===0,'login_required');
    ensure(await scope.getByRole('button',{name:blocked}).count()===0,'login_or_credits');
    ensure(await scope.getByRole('link',{name:blocked}).count()===0,'login_or_credits');
  }
  ensure(await app.locator('#extractionStartTitle').count()===1 &&
      (await app.locator('#extractionStartTitle').textContent()).trim()==='Image Extract','wrong_tool');
  ensure(!await app.locator('#slicingStatusTitle').isVisible(),'busy');
}
async function read(full=false){
 await safe();
 const obj=await app.locator('body').evaluate((b,full)=>{
   const need=(f,msg)=>{if(!f)throw Error('FLOW_GUARD:'+msg)};
   const px=(v)=>{need(/^-?\d+(?:\.\d+)?px$/.test(v),'geometry');return parseFloat(v)};
   const list=[...b.querySelectorAll('.fl-layer-row')];
   const planes=[...b.querySelectorAll('.fl-plane')];
   need(list.length>0 && list.length<=12 && planes.length===list.length,'incomplete_layers');
   const camera=b.querySelector('#camera');
   need(camera,'camera');
   const ids=new Set();
   const frontToBack=list.map((row,i)=>{
     const id=row.dataset.id;
     need(id && !ids.has(id),'ambiguous_layer');ids.add(id);
     const matches=planes.filter(el=>el.dataset.id===id);
     need(matches.length===1,'missing_plane');
     const plane=matches[0];
     const el=plane.querySelector('.fl-plane-content');
     const im=el?.querySelector('img.fl-plane-img');
     need(im?.complete && im.naturalWidth && im.naturalHeight,'image_not_loaded');
     need(!el.style.transform && !im.style.transform,'custom_layer_transform');
     const name=row.querySelector('.fl-layer-name')?.textContent.trim();
     const size=row.querySelector('.fl-layer-sub')?.textContent.match(/(\d+)\s*×\s*(\d+)/);
     const w=px(el.style.width),h=px(el.style.height);
     need(name && size && w===+size[1] && h===+size[2],'display_dimensions');
     const data=im.getAttribute('src');
     need(/^data:image\/(png|jpeg|webp);base64,/.test(data),'not_an_original');
     const opacity=+getComputedStyle(plane).opacity*100;
     return {name,x:px(el.style.left),y:px(el.style.top),opacity,display:[w,h],
       native:[im.naturalWidth,im.naturalHeight],...(full?{data}:{})};
   });
   return {canvas:[px(camera.style.width),px(camera.style.height)],frontToBack};
 },full);
 return {...obj,url:arg.route};
}
async function checkEmpty(){
 await safe();
 ensure(await rows.count()===0 && await app.locator('.fl-plane').count()===0,'nonempty_project');
 ensure(await app.locator('#extractionStartCard').isVisible() &&
   await app.locator('#startUploadBtn').isVisible() && await app.locator('#startUploadBtn').isEnabled(),'not_start_screen');
 const files=app.locator('input#fileInput[type="file"]');
 ensure(await files.count()===1 && await files.isEnabled() &&
   await files.evaluate(el=>!el.files.length && el.accept==='image/*'),'upload_not_ready');
}
async function empty(){
 await checkEmpty();
 await new Promise(r=>setTimeout(r,900));
 await checkEmpty();
 return {empty:true};
}
"""


def tab_route(tab):
    u = urlsplit(tab["url"])
    require(
        u.scheme == "https"
        and u.netloc in ("flow.google.com", "labs.google")
        and re.fullmatch(
            r"(?:/fx(?:/[a-zA-Z-]+)?/tools/flow)?/project/[A-Za-z0-9_-]+/tool/[A-Za-z0-9_-]+/?",
            u.path,
        ),
        "Target tab must be an open Google Flow tool, not login or the project list",
    )
    return f"{u.scheme}://{u.netloc}{u.path}"


class Session:
    def __init__(self, instance, jobs):
        self.cli = Path.home() / ".local/bin/tabbit-cli"
        require(self.cli.is_file(), "Installed Tabbit CLI not found")
        self.env = os.environ.copy()
        if instance:
            self.env["TABBIT_PLAYWRIGHT_INSTANCE"] = instance
        info, diagnostic = self.call(["diagnose"])
        require(
            info.get("ok") and info.get("controller") == "running",
            "Tabbit is not connected",
        )
        selected = self.env.get("TABBIT_PLAYWRIGHT_INSTANCE")
        if not selected:
            match = re.findall(r"\b[0-9A-F]{16}\b", diagnostic)
            require(
                len(set(match)) == 1, "Pass --instance with the ID from Tabbit diagnose"
            )
            selected = match[0]
        require(re.fullmatch("[0-9A-F]{16}", selected), "Invalid Tabbit instance")
        self.env["TABBIT_PLAYWRIGHT_INSTANCE"] = selected
        available = info["available"]
        tabs = available.get("tabs", []) + [
            t for g in available.get("groups", []) for t in g["tabs"]
        ]
        self.tabs = tabs
        for j in jobs:
            matching = [t for t in tabs if t["tabId"] == j["tab"]]
            require(
                len(matching) == 1, f"{j['name']}: tab unavailable or already owned"
            )
            actual = tab_route(matching[0])
            require(
                actual == j.get("route", actual),
                "Tab destination changed after preflight",
            )
            j["route"] = actual
            if "image" in j:
                # A second view of the same tool can silently share its workspace.
                claimed = info.get("claimed", [])
                inv = [
                    available,
                    *(claimed if isinstance(claimed, list) else [claimed]),
                ]
                active_tabs = [
                    t
                    for section in inv
                    for group in [section, *section.get("groups", [])]
                    for t in group.get("tabs", [])
                ]
                require(
                    sum(
                        t.get("url", "").split("?")[0].split("#")[0].rstrip("/")
                        == actual.rstrip("/")
                        for t in active_tabs
                    )
                    == 1,
                    "Duplicate open tab for this tool",
                )
        require(
            len({j["route"].rstrip("/") for j in jobs}) == len(jobs),
            "Duplicate project/tool URL in the queue",
        )
        self.task = "Flow layers " + uuid.uuid4().hex[:10]
        self.active = False
        self.current = None

    def call(self, args, script=None, timeout=35):
        r = subprocess.run(
            [str(self.cli), *args],
            input=script,
            capture_output=True,
            encoding="utf-8",
            env=self.env,
            timeout=timeout,
        )
        try:
            obj = json.loads(r.stdout)
        except ValueError:
            raise MissingResponse(
                "No readable CLI response. Do not retry a write without checking its receipt."
            ) from None
        if r.returncode or obj.get("status") in ("failed", "error", "cancelled"):
            guard = re.search(r"FLOW_GUARD:([a-z_]+)", r.stdout)
            code = (
                guard[1]
                if guard
                else "CLI execution stopped. Check the receipt and browser state."
            )
            raise Blocked(code)
        return obj, r.stderr

    def run(self, job, js, args=None, request=None, timeout=30):
        payload = dict(args or {}, route=job["route"])
        source = (
            "const arg="
            + json.dumps(payload, ensure_ascii=True)
            + ";\n"
            + PROLOGUE
            + js
        )
        opts = ["nodejs", "--task", self.task, "--timeout-ms", str(timeout * 1000)]
        if job["tab"] != self.current:
            opts += ["--claim", "tab:" + str(job["tab"])]
        if request:
            opts += ["--request-id", request]
        self.active = True
        try:
            res, _ = self.call(opts, source, timeout=timeout + 30)
        except (MissingResponse, subprocess.TimeoutExpired):
            if not request:
                raise
            # Recover a lost write reply, never resubmit the action.
            res = {"status": "pending"}
        if res.get("status") in ("pending", "running", "queued"):
            key = request or res["result"]["requestId"]
            res, _ = self.call(
                [
                    "receipt",
                    "--task",
                    self.task,
                    "--request-id",
                    key,
                    "--wait-ms",
                    "150000",
                ],
                timeout=165,
            )
        require(
            res.get("status") == "succeeded",
            "Unknown receipt state. Stop and inspect the task.",
        )
        self.current = job["tab"]
        out = res["result"]
        if "value" in out:
            return out["value"]
        require(
            "path" in out and out.get("mimeType") == "application/json",
            "Missing result file",
        )
        return json.loads(Path(out["path"]).read_text(encoding="utf-8"))

    def export_tab(self, job, dest):
        """Read a finished extract without submitting an upload or split."""
        snap = self.run(job, "return await read(true);")
        count = store(snap, dest)
        return snap["canvas"], count

    def close(self):
        if self.active:
            done, _ = self.call(["finish", "--task", self.task])
            require(
                done.get("finished") is True,
                f"Tabbit finish not confirmed: {self.task}",
            )
            self.active = False
            self.current = None


def validate_name(name):
    require(
        isinstance(name, str)
        and 0 < len(name) <= 60
        and not name.startswith(".")
        and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
        and name.strip() == name,
        "Invalid job name",
    )


def validate(jobs, out):
    require(isinstance(jobs, list) and jobs, "Specify a non-empty list of jobs")
    require(not out.exists() or out.is_dir(), "Output root is not a directory")
    used = set()
    for j in jobs:
        require(
            isinstance(j, dict) and type(j.get("tab")) is int and j["tab"] > 0,
            "Invalid tab ID",
        )
        name = j.get("name")
        validate_name(name)
        require(name.casefold() not in used, "Duplicate job name")
        used.add(name.casefold())
        require(
            not (out / name).exists() and not (out / name).is_symlink(),
            f"{name}: output exists",
        )
    require(len({j["tab"] for j in jobs}) == len(jobs), "Duplicate tab ID")


# No calls below are reachable from 'export'. A queue runs only on fresh tools.
UPLOAD = """
await empty();
await app.locator('input#fileInput[type=file]').setInputFiles(arg.path,{timeout:10000});
"""
CUT = """
const before=await read();
ensure(JSON.stringify(before.frontToBack.map(r=>r.name))===JSON.stringify(arg.names),'layers_changed');
ensure(before.frontToBack.length<12,'layer_limit');
const label=arg.label;
const pos=arg.names.indexOf(label);
ensure(pos>=0 && arg.names.lastIndexOf(label)===pos,'ambiguous_target');
const selected=rows.nth(pos).locator('.fl-layer-name');
ensure((await selected.textContent()).trim()===label,'wrong_layer');
await selected.click({timeout:4000});
const active=app.locator('.fl-layer-row.selected .fl-layer-name');
ensure(await active.count()===1 && (await active.textContent()).trim()===label,'wrong_selection');
await safe();
const button=app.locator('#addLayerBtn');
ensure(await button.count()===1 && await button.isVisible() && await button.isEnabled() &&
  await button.getAttribute('title')==='Split "'+label+'" into smaller layers','split_unavailable');
await button.click({timeout:4000});
"""
WAIT_READY = """
const end=Date.now()+135000;
let stable='';
while(Date.now()<end){
 await new Promise(r=>setTimeout(r,650));
 ensure(route()===arg.route,'project_changed');
 const failure=/failed|out of credits|insufficient|try again|payment|try later|error|quota|sign in|失败|不足|重试|登录/i;
 for(const scope of [page,app]){
   const alerts=await scope.locator('[role=alert]:visible').allTextContents();
   ensure(!alerts.some(t=>failure.test(t)),'service_error');
   ensure(await scope.locator('input[type=password]:visible').count()===0,'sign_in');
 }
 if(await app.locator('#slicingStatusTitle').isVisible())continue;
 if(await app.locator('#extractionStartCard').isVisible())continue;
 const count=await rows.count();
 if(count<(arg.names?arg.names.length+1:2))continue;
 ensure(count<=12,'layer_limit');
 const complete=await app.locator('.fl-plane-img').evaluateAll((els,qty)=>
     els.length===qty && els.every(e=>e.complete&&e.naturalWidth>0),count);
 if(!complete)continue;
 const data=await read();
 const names=data.frontToBack.map(r=>r.name);
 if(arg.names){
   const expected=arg.names.filter(n=>n!==arg.label);
   expected.push(arg.label+' · Front',arg.label+' · Back');
   ensure(JSON.stringify(expected.sort())===JSON.stringify([...names].sort()),'unexpected_children');
 }
 const key=JSON.stringify(data);
 if(key===stable)return {names, canvas:data.canvas};
 stable=key;
}
throw Error('FLOW_GUARD:unfinished_operation');
"""


def parse_jobs(path):
    tasks = json.loads(path.read_text(encoding="utf-8"))
    require(
        isinstance(tasks, list) and len(tasks) > 0,
        "jobs.json must be a non-empty array",
    )
    for job in tasks:
        require(
            isinstance(job, dict)
            and {"image", "tab", "name"} <= job.keys()
            and job.keys() <= {"name", "tab", "image", "split"},
            "Expected name, tab, image and optional split",
        )
        require(isinstance(job["image"], str), "Image must be a local path")
        pic = (path.parent / job["image"]).resolve(strict=True)
        require(
            pic.is_file() and pic.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"),
            "Use a local PNG/JPEG/WebP file",
        )
        blob = pic.read_bytes()
        with Image.open(io.BytesIO(blob)) as img:
            require(
                img.format in ("PNG", "JPEG", "WEBP")
                and not getattr(img, "is_animated", False),
                "Unsupported image",
            )
            img.verify()
        job["image"] = str(pic)
        job["sha256"] = digest(blob)
        cuts = job.setdefault("split", [])
        require(
            isinstance(cuts, list)
            and len(cuts) <= 10
            and all(
                isinstance(c, str) and c and c.strip() == c and len(c) <= 180
                for c in cuts
            )
            and len(set(cuts)) == len(cuts),
            "split must be a short list of distinct exact layer names",
        )
    return tasks


def journal_path(out, job):
    key = digest(job["route"].rstrip("/").encode())
    return out / ".flow-journal" / (key + ".jsonl")


def write_job(s, job, out):
    """One durable reservation per tool; interruption never triggers automatic resubmission."""
    file = journal_path(out, job)
    file.parent.mkdir(exist_ok=True, parents=True)
    require(not file.parent.is_symlink(), "Journal cannot be a symlink")
    require(
        digest(Path(job["image"]).read_bytes()) == job["sha256"],
        "Input changed after preflight",
    )
    with file.open("x", encoding="utf-8") as log:

        def record(state, **extra):
            entry = dict(
                time=int(time.time()),
                job=job["name"],
                task=s.task,
                state=state,
                **extra,
            )
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
            log.flush()
            os.fsync(log.fileno())
            event(**entry)

        record("reserved", image=job["sha256"])
        names = None
        for step, label in enumerate([None, *job["split"]]):
            rid = "flow-" + uuid.uuid4().hex
            if step:
                require(
                    len(names) < 12 and names.count(label) == 1,
                    "Split target missing, ambiguous or at layer limit",
                )
                code = CUT
                args = {"label": label, "names": names}
            else:
                code = UPLOAD
                args = {"path": job["image"]}
            record(
                "attempt", step=step, action="split" if step else "upload", request=rid
            )
            try:
                result = s.run(job, code + WAIT_READY, args, request=rid, timeout=165)
                names = result["names"]
                require(
                    len(names) == len(set(names)) and 2 <= len(names) <= 12,
                    "Ambiguous resulting layers",
                )
                require(
                    len(names) + len(job["split"]) - step <= 12,
                    "Requested splits exceed 12 layers",
                )
            except BaseException:
                record("stopped_check_browser_no_retry", step=step, request=rid)
                raise
            record("verified", step=step, layers=len(names), request=rid)
        result = s.run(job, "return await read(true);")
        require(
            [r["name"] for r in result["frontToBack"]] == names,
            "Layer order changed before export",
        )
        count = store(result, out / job["name"])
        record("exported", layers=count)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="mode", required=True)
    for cmd in ("export", "queue"):
        p = sub.add_parser(cmd)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument(
            "--instance", help="16 hexadecimal characters from Tabbit diagnose"
        )
        if cmd == "export":
            p.add_argument("--tab", action="append", metavar="NAME=ID", required=True)
        else:
            p.add_argument("--jobs", type=Path, required=True)
            select = p.add_mutually_exclusive_group()
            select.add_argument(
                "--dry-run",
                action="store_true",
                help="Check files and empty target tabs only (default)",
            )
            select.add_argument(
                "--execute",
                action="store_true",
                help="Authorize the queued uploads and listed splits",
            )
            p.add_argument(
                "--accept-credits",
                action="store_true",
                help="Accept that the listed actions may consume credits",
            )
            p.add_argument(
                "--max-actions",
                type=int,
                help="Upper bound on uploads plus split clicks, not a price cap",
            )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    out = args.out.resolve()
    if args.mode == "export":
        jobs = []
        for spec in args.tab:
            label, sep, ident = spec.rpartition("=")
            require(sep and ident.isdecimal(), "Use --tab NAME=ID")
            jobs.append(dict(name=label, tab=int(ident)))
    else:
        jobs = parse_jobs(args.jobs.resolve())
        count = sum(1 + len(job["split"]) for job in jobs)
        if args.execute:
            require(
                args.accept_credits
                and args.max_actions is not None
                and count <= args.max_actions,
                "Execution requires --accept-credits and a sufficient --max-actions",
            )
        require(
            len({j["sha256"] for j in jobs}) == len(jobs),
            "Duplicate input image in one queue",
        )
        event(
            plan="execute" if args.execute else "dry-run", jobs=len(jobs), actions=count
        )
    validate(jobs, out)
    s = Session(args.instance, jobs)
    try:
        if args.mode == "export":
            for j in jobs:
                canvas, count = s.export_tab(j, out / j["name"])
                event(job=j["name"], state="exported", canvas=canvas, layers=count)
        else:
            for j in jobs:
                require(
                    not journal_path(out, j).exists(),
                    f"{j['name']}: previous attempt recorded, inspect browser first",
                )
                result = s.run(j, "return await empty();")
                require(result.get("empty") is True, "No proof of an empty tool")
                event(job=j["name"], state="empty_checked", actions=1 + len(j["split"]))
            if args.execute:
                instance = s.env["TABBIT_PLAYWRIGHT_INSTANCE"]
                s.close()
                for j in jobs:
                    s = Session(instance, [j])
                    write_job(s, j, out)
                    s.close()
            else:
                event(state="dry-run complete", uploads=0, splits=0)
    finally:
        s.close()


if __name__ == "__main__":
    try:
        main()
    except (
        Blocked,
        KeyError,
        ValueError,
        TypeError,
        OSError,
        subprocess.TimeoutExpired,
    ) as e:
        print("Stopped:", str(e)[:200], file=sys.stderr)
        sys.exit(2)
