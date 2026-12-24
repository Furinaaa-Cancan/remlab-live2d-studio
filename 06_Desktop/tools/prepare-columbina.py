"""Columbina for the desktop app: her player page as the website builds it.

The website's build (02_Source/site_capture.py) turns 01_Player/Columbina.html
into columbina/index.html with the shared camera card, hand bar and panel,
and moves her model, the recognition models and their wasm into separate
files next to it. The desktop app uses that page and only the files the
player needs (not the poster's pictures and videos):

    python3 tools/prepare-columbina.py [--dist <a built site>]
        -> build/site/columbina/index.html and build/site/<name>.bin

Without --dist it builds the site first (about a minute; needs numpy and
Pillow), in build/.site and removes it afterwards. tools/package-mac.sh runs
this script; main.js serves build/site from the repository (Resources/player/
site in the packaged app).
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parent
OUT = HERE / 'build' / 'site'
# Files the player loads: her scene and the recognition engines. Everything
# else the page links to belongs to the poster under the player.
PLAYER_FILE = re.compile(r'(?:bundle|columbina|face|hand|pose|loader|wasm)-[0-9a-f]{16}\.bin')
# 新表情 and the 3D head live in the website's camera card. The desktop app
# hides that card and has no switch for either, so it never asks for them.
CARD_FILE = re.compile(r'(?:expression|head3d)-[0-9a-f]{16}\.bin')


def build_site(dist):
    shutil.rmtree(dist, ignore_errors=True)
    print('building the site (02_Source/site_capture.py) …', flush=True)
    subprocess.run([sys.executable, str(REPO / '02_Source' / 'site_capture.py'), '--dist', str(dist)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--dist', type=Path, help='an already built site (default: build it now)')
    args = parser.parse_args()

    temporary = args.dist is None
    dist = args.dist or HERE / 'build' / '.site'
    if temporary:
        build_site(dist)
    page = dist / 'columbina' / 'index.html'
    html = page.read_text(encoding='utf-8')
    names = sorted(set(re.findall(r'\.\./([A-Za-z0-9_.\-]+\.bin)\b', html)))
    files = [n for n in names if PLAYER_FILE.fullmatch(n)]
    others = [n for n in names if n not in files and not CARD_FILE.fullmatch(n)]
    if not files or others:
        raise SystemExit(f'unexpected files in columbina/index.html: player {files}, other .bin {others}')
    missing = [n for n in files if not (dist / n).is_file()]
    if missing:
        raise SystemExit(f'missing from {dist}: {missing}')

    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / 'columbina').mkdir(parents=True)
    shutil.copyfile(page, OUT / 'columbina' / 'index.html')
    manifest = {}
    for name in ['columbina/index.html'] + files:
        if name != 'columbina/index.html':
            shutil.copyfile(dist / name, OUT / name)
        manifest[name] = hashlib.sha256((OUT / name).read_bytes()).hexdigest()
    commit = subprocess.run(['git', '-C', str(REPO), 'rev-parse', '--short', 'HEAD'],
                            capture_output=True, text=True).stdout.strip()
    (OUT / 'manifest.json').write_text(json.dumps({'commit': commit, 'files': manifest}, indent=1) + '\n')
    for leftover in OUT.rglob('._*'):
        leftover.unlink()
    if temporary:
        shutil.rmtree(dist, ignore_errors=True)
    size = sum((OUT / n).stat().st_size for n in manifest)
    print(f'{OUT}: {len(manifest)} files, {size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
