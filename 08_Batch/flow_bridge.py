#!/usr/bin/env python3
"""Read finished Flow extracts, validate each portrait, and publish to the workbench."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image

import batch
import flow_extract
from flow_extract import event, require
from flow_ingest import _pair, _read_manifest


def stage_export(source, dest):
    """Copy only the referenced images and portable layout fields, without tool URLs."""
    require(source.is_dir(), f"找不到 {dest.name} 导出目录")
    root, meta, canvas, rows = _read_manifest(source)
    dest.mkdir()
    manifest = dict(canvas=canvas, frontToBack=rows)
    for key in ("labels", "sourceSize", "sourcePosition"):
        if key in meta:
            manifest[key] = meta[key]
    if meta.get("source"):
        manifest["source"] = Path(meta["source"]).name
    for row in rows:
        for field in ("file", "nativeFile"):
            if field == "nativeFile" and field not in row:
                continue
            name = row.get(field)
            require(isinstance(name, str) and name, f"{dest.name} 图层缺少 {field}")
            rel = Path(name)
            require(
                not rel.is_absolute()
                and not any(p.startswith(".") for p in rel.parts)
                and rel.suffix.lower() in batch.IMAGES,
                f"{dest.name} 图层路径无效",
            )
            image = (root / rel).resolve()
            require(
                image.is_relative_to(root) and image.is_file(),
                f"{dest.name} 图层缺失或越界",
            )
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image, target)
            if field == "nativeFile":
                with Image.open(target) as im:
                    require(
                        im.size == _pair(row.get("nativeSize")), "Flow 原件尺寸不符"
                    )
                    im.load()
    batch.save_json(dest / "原位.json", manifest)


def stage_job(job, base, temp, instance):
    sources, tabs = {}, []
    for part in ("actor", "eyes"):
        if part not in job:
            continue
        value = job[part]
        if type(value) is int:
            tabs.append(dict(name=part, tab=value))
            sources[part] = temp / part
        else:
            require(
                isinstance(value, str) and value.strip(),
                f"{part} 应为标签编号或导出目录",
            )
            sources[part] = base / value
    if tabs:
        flow_extract.validate(tabs, temp)
        with closing(flow_extract.Session(instance, tabs)) as session:
            for tab in tabs:
                session.export_tab(tab, sources[tab["name"]])

    ready = temp / "ready"
    ready.mkdir()
    for part, source in sources.items():
        stage_export(source, ready / part)
    # Use the workbench's exact canvas, pixel and eye replacement checks.
    image, _, _, layers = batch.base_image(ready)
    return ready, dict(canvas=list(image.size), layers=len(layers), eyes="eyes" in job)


def publish(ready, target):
    if not target.exists() and not target.is_symlink():
        try:
            ready.rename(target)
            return "delivered"
        except OSError:
            # Another invocation can win the race between checking and renaming.
            if not target.exists() and not target.is_symlink():
                raise
    if (
        not target.is_symlink()
        and target.is_dir()
        and batch.signature(ready) == batch.signature(target)
    ):
        return "unchanged"
    return "conflict"


def available_tools():
    """Only return available Flow tool tabs; never return navigation URLs."""
    with closing(flow_extract.Session(None, [])) as session:
        tools = []
        for tab in session.tabs:
            try:
                route = flow_extract.tab_route(tab)
            except (KeyError, flow_extract.Blocked):
                continue
            tools.append(
                dict(
                    id=tab["tabId"],
                    title=tab.get("title") or "Flow",
                    tool=route.rstrip("/").rsplit("/", 1)[-1][-6:],
                )
            )
        return tools


def run(jobs, base, inbox, instance=None, *, report=None):
    require(isinstance(jobs, list) and jobs, "清单必须是非空数组")
    inbox.mkdir(parents=True, exist_ok=True)
    counts = dict(delivered=0, unchanged=0, conflict=0, failed=0)
    seen = set()
    for index, job in enumerate(jobs, 1):
        result = dict(index=index)
        try:
            require(isinstance(job, dict), "每项必须是对象")
            name = job.get("name")
            flow_extract.validate_name(name)
            result["name"] = name
            require(
                "actor" in job and set(job) <= {"name", "actor", "eyes"},
                "每项需要 name、actor，可选 eyes",
            )
            key = unicodedata.normalize("NFC", name).casefold()
            require(key not in seen, "清单中名称重复")
            seen.add(key)
            # Hidden siblings stay invisible to batch.discover and on the same volume.
            with TemporaryDirectory(dir=inbox, prefix=".flow-") as tmp:
                ready, info = stage_job(job, base, Path(tmp), instance)
                result.update(info)
                state = publish(ready, inbox / name)
                if state == "conflict":
                    result["message"] = "同名目标内容不同，已保留原件。可改用新名称"
        except Exception as exc:
            # A malformed image, broken tab or unmatched eyes must not stop the next job.
            state = "failed"
            detail = exc.strerror if isinstance(exc, OSError) else str(exc)
            result["message"] = (detail or type(exc).__name__)[:240]
        counts[state] += 1
        if report is None:
            event(**result, state=state)
        else:
            report.append(dict(result, state=state))
    if report is None:
        event(state="summary", total=len(jobs), **counts)
    return 1 if counts["failed"] or counts["conflict"] else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--jobs", type=Path, required=True, help="JSON array of {name, actor, eyes?}"
    )
    parser.add_argument(
        "--inbox", type=Path, required=True, help="Workbench Inbox directory"
    )
    parser.add_argument(
        "--instance", help="Tabbit instance ID, used only for integer tab IDs"
    )
    args = parser.parse_args(argv)
    try:
        jobs = json.loads(args.jobs.read_text(encoding="utf-8-sig"))
        return run(
            jobs, args.jobs.resolve().parent, args.inbox.resolve(), args.instance
        )
    except (flow_extract.Blocked, OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
