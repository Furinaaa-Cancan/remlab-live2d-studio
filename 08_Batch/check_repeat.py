"""Rebuild one frozen input offline, in a fresh process, and compare every output."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import batch


def check(source, reference):
    if source.is_symlink() or not source.exists():
        raise ValueError("请选择实际输入文件或分件目录")
    if source.is_dir() and any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("分件目录不能包含符号链接")
    signature = batch.signature(source)
    version = batch.build_version()
    if not batch.cached_output(reference, signature, version):
        raise ValueError("基准目录有文件损坏、输入或程序版本不匹配")
    expected = json.loads((reference / "complete.json").read_text("utf8"))["files"]
    with TemporaryDirectory(prefix="portrait-rebuild-") as work:
        inbox = Path(work) / "Inbox"
        output = Path(work) / "Output"
        if inbox.resolve().is_relative_to(source.resolve()):
            raise ValueError("请指定单个输入，不能包含临时工作目录")
        inbox.mkdir()
        if source.is_dir():
            shutil.copytree(source, inbox / source.name)
        else:
            shutil.copyfile(source, inbox / source.name)
        subprocess.run(
            [sys.executable, batch.__file__, inbox, "-o", output],
            check=True,
            stdout=sys.stderr,
        )
        (job,) = json.loads((output / "report.json").read_text("utf8"))["jobs"]
        folder = output / job["folder"]
        if job["state"] != "done" or job["maskCache"] or job["reused"]:
            raise ValueError("未完成独立重建")
        if not batch.cached_output(folder, signature, version):
            raise ValueError("重建后校验未通过")
        actual = json.loads((folder / "complete.json").read_text("utf8"))["files"]
        changes = sorted(
            k
            for k in expected.keys() | actual.keys()
            if expected.get(k) != actual.get(k)
        )
        return dict(
            signature=signature,
            version=version,
            files=len(expected),
            changes=changes,
            **{
                k: job[k]
                for k in (
                    "seconds",
                    "layers",
                    "neutralDiff",
                    "maskCache",
                    "reused",
                    "sourceMatch",
                )
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="收件箱中的单个任务")
    parser.add_argument("reference", type=Path, help="含 complete.json 的成品目录")
    args = parser.parse_args()
    try:
        result = check(args.source, args.reference)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"无法比对：{exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if result["changes"] else 0)
