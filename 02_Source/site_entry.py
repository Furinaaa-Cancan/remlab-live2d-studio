"""Wrap verified Pages builds in a small, same-URL loader for both CDNs."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
PACKS = HERE.parent / "03_Assets/Web"
PLAYERS = (("sandrone", ""), ("columbina", "columbina"))
REPO = "/gh/Furinaaa-Cancan/remlab-live2d-studio@"
SITE = "https://furinaaa-cancan.github.io/remlab-live2d-studio/"


def contents(page):
    html = page.read_text(encoding="utf-8")
    manifest = json.loads(re.search(r"const files=(\{[^\n]+\});", html)[1])
    (url, size), = manifest["scene"]
    scene = (page.parent / url).read_bytes()
    if len(scene) != size or sha256(scene).hexdigest()[:16] not in url:
        raise ValueError("Unexpected scene archive")
    # This copy already carries the scene. Never trigger a duplicate preload.
    html, n = re.subn(r'<link rel="preload" href="[^"]+" as="fetch" crossorigin fetchpriority="high">', "", html)
    if n != 1:
        raise ValueError("Expected exactly one portrait preload")
    # On the standalone origin page the poster covers the scene transfer.
    # The CDN player already has the complete scene by the time it mounts.
    html, n = re.subn(r'<img id="live-poster" [^>]*>', "", html)
    if n != 1:
        raise ValueError("Expected exactly one static portrait")
    return html.encode(), scene


def prepare(dist, revision):
    if revision and not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a full Git commit ID")
    entries, launchers = {}, {}
    for name, folder in PLAYERS:
        page = dist / folder / "index.html"
        html, scene = contents(page)
        asset = PACKS / (name + ".bin")
        if not revision:
            # Only maintainers generate the two tracked archives. Never write
            # build outputs into the working tree from a Pages workflow.
            PACKS.mkdir(exist_ok=True)
            zipped = gzip.compress(html, compresslevel=9, mtime=0)
            asset.write_bytes(struct.pack("<I", len(zipped)) + zipped + scene)
            continue
        data = asset.read_bytes()
        offset = 4 + struct.unpack_from("<I", data)[0]
        if gzip.decompress(data[4:offset]) != html or data[offset:] != scene:
            # Never serve old code after an edit to the player or the poster.
            print(f"::warning::{name} CDN pack differs from build. Keeping the current full page.")
            continue
        digest = sha256(data).hexdigest()
        filename = f"{name}-{digest[:16]}.bin"
        (page.parent / filename).write_bytes(data)
        config = dict(site=SITE, path=f"{REPO}{revision}/03_Assets/Web/{asset.name}",
                      local="./" + filename, sha=digest, size=len(data))
        launchers[name] = dict(config, page=SITE + (folder + "/" if folder else ""))
        prefix = html.decode().split("<style", 1)[0]
        if "</head>" in prefix or "<script" in prefix:
            raise ValueError("Expected only page metadata before the first style")
        loader = (HERE / "site_entry.html").read_text(encoding="utf-8")
        start, metadata = prefix.split("<title>", 1)
        entry = start + loader.replace("__METADATA__", "<title>" + metadata)
        entry = entry.replace("__ENTRY__", json.dumps(config, separators=(",", ":")))
        entries[folder + "/" if folder else ""] = entry
        page.write_text(entry, encoding="utf-8", newline="\n")
        print(f"Packed {name}: {len(entry.encode())} bytes of HTML, {len(data)} bytes on CDN")

    if len(launchers) == len(PLAYERS):
        # The launcher contains verified URLs and digests, never camera data.
        configs = json.dumps(launchers, separators=(",", ":"))
        select = "[new URLSearchParams(location.search).get('role')==='columbina'?'columbina':'sandrone']"
        launcher = start + loader.replace("__METADATA__", "<title>REM Lab Live2D</title>")
        launcher = launcher.replace("__ENTRY__", configs + select)
        (dist / "REM-Lab.html").write_text(launcher, encoding="utf-8", newline="\n")
        with ZipFile(dist / "REM-Lab.zip", "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("REM-Lab.html", launcher)
    if revision:
        # Both tiny pages travel with the worker, including when only one role
        # has been visited. A new build replaces the pair in one atomic update.
        worker = (HERE / "entry_worker.js").read_text(encoding="utf-8")
        worker = worker.replace("__ENTRIES__", json.dumps(entries, ensure_ascii=False))
        (dist / "entry-worker.js").write_text(worker, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--pack", action="store_true", help="Refresh the two tracked CDN archives")
    action.add_argument("--revision", help="Wrap an already tested dist for this exact commit")
    args = parser.parse_args()
    prepare(args.dist, args.revision)
