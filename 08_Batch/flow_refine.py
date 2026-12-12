"""Split one reviewed Flow layer and preserve before/after snapshots."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import uuid
from tempfile import TemporaryDirectory

from batch import signature, save_json
from flow_extract import (
    CUT,
    WAIT_READY,
    Session,
    require,
    store,
    event,
    digest,
    Blocked,
)


def split(tab, previous, target, label, execute=False):
    before = json.loads((previous / "原位.json").read_text(encoding="utf-8"))
    names = [p["name"] for p in before["frontToBack"]]
    require(
        1 < len(names) < 12 and names.count(label) == 1 and label != names[-1],
        "Select a unique foreground layer below the 12-layer limit",
    )
    require(
        not target.exists() and not target.is_symlink(),
        "Choose a fresh output directory",
    )
    job = {"tab": tab, "name": "refine", "route": before["url"]}
    with closing(Session(None, [job])) as tool:
        # Match every actual byte of the visible project to the reviewed export.
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "check"
            tool.export_tab(job, dest)
            require(
                signature(dest) == signature(previous),
                "Flow changed, export again and review",
            )
        event(layer=label, count=len(names), actions=int(execute))
        if not execute:
            return
        journal = previous.parent / ".flow-journal"
        journal.mkdir(exist_ok=True)
        require(not journal.is_symlink(), "Invalid journal")
        key = digest((job["route"] + signature(previous)).encode())
        receipt = journal / (key + ".split.json")
        record = dict(
            layer=label,
            task=tool.task,
            request="cut-" + uuid.uuid4().hex,
            state="started",
        )
        with receipt.open("x", encoding="utf8") as log:
            json.dump(record, log)
        result = tool.run(
            job,
            CUT + WAIT_READY,
            dict(names=names, label=label),
            request=record["request"],
            timeout=165,
        )
        snap = tool.run(job, "return await read(true);")
        require(
            [r["name"] for r in snap["frontToBack"]] == result["names"]
            and len(result["names"]) == len(names) + 1,
            "Unexpected split",
        )
        n = store(snap, target)
        save_json(receipt, dict(record, state="delivered", layers=n))
        event(layers=n, state="delivered")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tab", required=True, type=int)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--layer", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--accept-credits", action="store_true")
    args = parser.parse_args()
    if args.execute and not args.accept_credits:
        parser.error("Confirm credit use with --accept-credits")
    try:
        split(args.tab, args.previous, args.out, args.layer, args.execute)
    except (Blocked, OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"Stopped: {exc}\n")
