#!/usr/bin/env python3
"""Local-only console and unattended Inbox processing for batch.py."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit
import webbrowser

from batch import SOURCES, build_version, discover, input_files, signature


HERE = Path(__file__).resolve().parent
LIMIT = 1024**3
RESULTS = {
    "preview": ("preview.png", "image/png"),
    "player": ("index.html", "text/html; charset=utf-8"),
    "psd": ("artwork.psd", "application/octet-stream"),
    "qa": ("QA.jpg", "image/jpeg"),
    "sheet": ("layers.html", "text/html; charset=utf-8"),
}


def safe_name(name):
    return (
        bool(name)
        and not name.startswith(".")
        and not any(c in "/\\:" or ord(c) < 32 or ord(c) == 127 for c in name)
    )


def file_stamp(path):
    s = path.stat()
    return path, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def publish(temp, inbox, name):
    """Claim a new name exclusively, including on case-insensitive volumes."""
    src = Path(name)
    for number in range(1, 10001):
        target = inbox / (name if number == 1 else f"{src.stem} ({number}){src.suffix}")
        try:
            target.touch(exist_ok=False)
        except FileExistsError:
            continue
        try:
            os.replace(temp, target)
        except OSError:
            target.unlink(missing_ok=True)
            raise
        return target.name
    raise ValueError("同名文件过多，请更改文件名")


class BatchServer(ThreadingHTTPServer):
    def __init__(self, root, port, watch):
        self.inbox, self.output = root / "Inbox", root / "Output"
        for folder in (self.inbox, self.output):
            folder.mkdir(parents=True, exist_ok=True)
        self.check_dirs()
        self.lock = threading.Lock()
        self.process = None
        self.uploading = 0
        self.watch = watch
        self.next_scan = 0
        self.observed = self.due = None
        self.error = ""
        self.hashes = {}
        self.version = build_version()
        super().__init__(("127.0.0.1", port), Handler)

    def check_dirs(self):
        if any(p.is_symlink() or not p.is_dir() for p in (self.inbox, self.output)):
            raise OSError("Inbox 和 Output 必须是工作目录内的普通文件夹")

    def running(self):
        if self.process is None:
            return False
        code = self.process.poll()
        if code is None:
            return True
        self.process = None
        if code == 1:
            self.error = "部分素材未能完成，请查看失败项或启动窗口中的提示。"
        elif code:
            self.error = f"批处理退出码 {code}，请检查失败项或启动窗口"
        return False

    def snapshot(self):
        self.check_dirs()
        return {
            p: tuple(file_stamp(f) for f in input_files(p))
            for p in discover(self.inbox)
        }

    def report(self):
        path = self.output / "report.json"
        if not path.exists() or path.is_symlink():
            return {}
        rows = json.loads(path.read_text(encoding="utf-8"))["jobs"]
        return {row["source"]: row for row in rows}

    def jobs(self, snapshot, running):
        report = self.report()
        jobs = []
        for old in self.hashes.keys() - snapshot.keys():
            del self.hashes[old]
        for path, stamp in snapshot.items():
            row = report.get(path.name, {})
            state = row.get("state", "pending")
            message = row.get("message") or "等待制作"
            if row and not running and row.get("signature"):
                if path not in self.hashes or self.hashes[path][0] != stamp:
                    self.hashes[path] = (stamp, signature(path))
                if self.hashes[path][1] != row.get("signature"):
                    state, message = "pending", "素材已更新"
                elif (
                    state == "done" and row.get("version", self.version) != self.version
                ):
                    state, message = "pending", "制模程序已更新"
            if state == "running" and not running:
                state, message = "failed", "上次制作中断，请重试"
            links = {k: "" for k in RESULTS}
            if state == "done":
                folder = row.get("folder", "")
                base = self.output / folder
                if safe_name(folder) and not base.is_symlink():
                    for key, (file, _) in RESULTS.items():
                        if (base / file).is_file() and not (base / file).is_symlink():
                            links[key] = f"/results/{quote(folder, safe='')}/{file}"
                if not all(links.values()):
                    state, message = "pending", "成品不完整，等待重新制作"
            jobs.append(
                {
                    "id": row.get("id")
                    or hashlib.sha256(path.name.encode()).hexdigest()[:12],
                    "name": row.get("name")
                    or (path.stem if path.is_file() else path.name),
                    "state": state,
                    "message": message,
                    "layers": row.get("layers", 0) if state != "pending" else 0,
                    "warnings": row.get("warnings", []) if state != "pending" else [],
                    **links,
                }
            )
        return jobs

    def status(self):
        running = self.running()
        return {
            "inputDir": str(self.inbox),
            "running": running,
            "watch": self.watch,
            "elapsed": int(time.monotonic() - self.started) if running else 0,
            "error": self.error,
            "jobs": self.jobs(self.snapshot(), running),
        }

    def start(self, snapshot, automatic=False):
        args = [
            sys.executable,
            str(HERE / "batch.py"),
            str(self.inbox),
            "-o",
            str(self.output),
        ]
        if automatic:
            args.append("--skip-failed")
        self.observed, self.due = snapshot, None
        self.version = build_version()
        self.process = subprocess.Popen(args, cwd=HERE, stdin=subprocess.DEVNULL)
        self.started = time.monotonic()
        self.error = ""

    def service_actions(self):
        # serve_forever calls this even without a browser. Arm once per change,
        # so a failed process cannot continuously relaunch on unchanged inputs.
        with self.lock:
            if (
                self.running()
                or not self.watch
                or self.uploading
                or time.monotonic() < self.next_scan
            ):
                return
            self.next_scan = time.monotonic() + 0.5
            try:
                current = self.snapshot()
                if current != self.observed:
                    self.observed, self.due = current, time.monotonic() + 3
                elif self.due is not None and time.monotonic() >= self.due:
                    self.due = None
                    if any(j["state"] == "pending" for j in self.jobs(current, False)):
                        self.start(current, automatic=True)
            except (OSError, ValueError, KeyError) as exc:
                self.error = f"无法自动处理，请检查工作目录。{exc}"


class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, fmt, *args):
        pass  # Polling and upload names need not be logged.

    def headers_for(self, code, mime, length):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            (
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "img-src 'self' data: blob:; object-src 'none'; base-uri 'none'; "
                "frame-ancestors 'self'; form-action 'none'"
            ),
        )

    def reply(self, code=200, **data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.headers_for(code, "application/json; charset=utf-8", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, mime):
        if path.is_symlink() or not path.is_file():
            return self.reply(404, error="文件不存在")
        with path.open("rb") as f:
            self.headers_for(200, mime, os.fstat(f.fileno()).st_size)
            if path.name == "artwork.psd":
                filename = quote(path.parent.name + ".psd", safe="")
                self.send_header(
                    "Content-Disposition", f"attachment; filename*=UTF-8''{filename}"
                )
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, 1024 * 1024)

    def local(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        return (
            self.headers.get_all("Host") == [host]
            and host in (f"127.0.0.1:{port}", f"localhost:{port}")
            and self.headers.get_all("Origin") in (None, ["http://" + host])
            and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")
        )

    def do_GET(self):
        if not self.local():
            return self.reply(403, error="仅限本机同源访问")
        server = self.server
        try:
            path = unquote(urlsplit(self.path).path, errors="strict")
            if path == "/":
                return self.send_file(HERE / "console.html", "text/html; charset=utf-8")
            if path == "/api/status":
                with server.lock:
                    status = server.status()
                return self.reply(**status)
            parts = path.split("/")
            if (
                len(parts) in (4, 5)
                and parts[:2] == ["", "results"]
                and safe_name(parts[2])
            ):
                folder, filename = parts[2], parts[-1]
                server.check_dirs()
                base = server.output / folder
                if not base.is_symlink() and any(
                    r.get("folder") == folder and r.get("state") == "done"
                    for r in server.report().values()
                ):
                    if len(parts) == 5:
                        layers = base / "layers"
                        if (
                            parts[3] == "layers"
                            and re.fullmatch(r"[0-9]{3,}_[a-z0-9]+[.]png", filename)
                            and not layers.is_symlink()
                            and not (layers / "layout.json").is_symlink()
                        ):
                            rows = json.loads(
                                (layers / "layout.json").read_text(encoding="utf-8")
                            )["layers"]
                            if any(item.get("file") == filename for item in rows):
                                return self.send_file(layers / filename, "image/png")
                        return self.reply(404, error="没有这个分件")
                    for file, mime in RESULTS.values():
                        if filename == file:
                            return self.send_file(base / file, mime)
            self.reply(404, error="找不到此资源")
        except (ConnectionError, TimeoutError):
            return
        except (OSError, ValueError, KeyError) as exc:
            self.reply(500, error=f"读取工作目录失败。{exc}")

    def upload(self, name):
        if not safe_name(name) or Path(name).suffix.lower() not in SOURCES:
            return self.reply(400, error="请选择 PNG、JPEG、WebP、PSD 或 PSB 文件")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isdigit():
            return self.reply(411, error="文件大小未知")
        left = int(lengths[0])
        if left < 1 or left > LIMIT:
            return self.reply(413, error="单个文件须大于 0 字节且不超过 1 GiB")
        server = self.server
        with server.lock:
            server.check_dirs()
            if server.running():
                return self.reply(409, error="制作中，请在结束后添加素材")
            server.uploading += 1
        try:
            # Hidden until complete; a dropped connection never queues partial data.
            with TemporaryDirectory(dir=server.inbox, prefix=".upload-") as staging:
                temp = Path(staging) / "upload"
                with temp.open("xb") as f:
                    while left:
                        chunk = self.rfile.read(min(left, 1024 * 1024))
                        if not chunk:
                            raise ValueError("上传中断")
                        f.write(chunk)
                        left -= len(chunk)
                with server.lock:
                    server.check_dirs()
                    saved = publish(temp, server.inbox, name)
        finally:
            with server.lock:
                server.uploading -= 1
        self.reply(201, ok=True, name=saved)

    def flow(self, route):
        from flow_bridge import run, available_tools

        server = self.server
        if route == "/api/flow/tabs":
            try:
                return self.reply(tabs=available_tools())
            except Exception as exc:
                return self.reply(
                    503,
                    error=f"无法连接 Tabbit，请先打开已登录的 Flow 工具页。{str(exc)[:120]}",
                )
        sizes = self.headers.get_all("Content-Length", [])
        if len(sizes) != 1 or not sizes[0].isdigit() or not 0 < int(sizes[0]) <= 32768:
            return self.reply(400, error="需要非空的导入清单，最大 32 KiB")
        jobs = json.loads(self.rfile.read(int(sizes[0])).decode("utf-8"))
        # The CLI also accepts local paths. The HTTP endpoint must only accept
        # positive tab ids: it has no file reading or submission privileges.
        if (
            not isinstance(jobs, list)
            or not 1 <= len(jobs) <= 32
            or not all(
                isinstance(j, dict)
                and set(j) in ({"name", "actor"}, {"name", "actor", "eyes"})
                and isinstance(j["name"], str)
                and all(type(v) is int and v > 0 for k, v in j.items() if k != "name")
                for j in jobs
            )
        ):
            return self.reply(400, error="每批 1 到 32 组，请选择主图和可选双眼标签")
        with server.lock:
            server.check_dirs()
            if server.running() or server.uploading:
                return self.reply(409, error="正在导入或制作，请稍后再试")
            server.uploading += 1
        report = []
        try:
            run(jobs, HERE, server.inbox, report=report)
        finally:
            with server.lock:
                server.uploading -= 1
        self.reply(jobs=report)

    def do_POST(self):
        if not self.local() or self.headers.get_all("X-Local-Batch") != ["1"]:
            return self.reply(403, error="仅限本机控制台操作")
        if "Transfer-Encoding" in self.headers:
            return self.reply(400, error="不支持分块请求")
        server = self.server
        try:
            route = urlsplit(self.path)
            query = parse_qs(
                route.query, keep_blank_values=True, errors="strict", max_num_fields=4
            )
            if route.path in ("/api/flow/tabs", "/api/flow/import"):
                return self.flow(route.path)
            if route.path == "/api/upload":
                names = query.get("name", [])
                return self.upload(names[0] if len(names) == 1 else "")
            with server.lock:
                if route.path == "/api/watch":
                    if query.get("enabled") not in (["0"], ["1"]):
                        return self.reply(400, error="监控开关需为 0 或 1")
                    server.watch = query["enabled"] == ["1"]
                    server.observed = None
                    return self.reply(ok=True, watch=server.watch)
                if route.path == "/api/start":
                    if server.running() or server.uploading:
                        return self.reply(409, error="正在上传或制作，请稍后再试")
                    current = server.snapshot()
                    if not current:
                        return self.reply(400, error="请先添加素材")
                    server.start(current)
                    return self.reply(202, ok=True)
            self.reply(404, error="找不到此操作")
        except (ConnectionError, TimeoutError):
            return
        except ValueError as exc:
            self.reply(400, error=str(exc))
        except OSError as exc:
            self.reply(500, error=f"操作失败。{exc}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE / "Workshop")
    parser.add_argument("--port", type=int, default=8786)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument(
        "--watch", action="store_true", help="自动处理稳定 3 秒的新素材"
    )
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("端口需在 0 到 65535 之间，0 表示自动选择空闲端口")
    try:
        httpd = BatchServer(args.root.expanduser().resolve(), args.port, args.watch)
    except OSError as exc:
        parser.error(f"启动失败。{exc}（端口被占用时可用 --port 0）")
    with httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(
            f"互动立绘批处理  {url}\n素材目录  {httpd.inbox}\n按 Control-C 停止",
            flush=True,
        )
        if not args.no_open:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            if httpd.running():
                httpd.process.terminate()
                httpd.process.wait()


if __name__ == "__main__":
    main()
