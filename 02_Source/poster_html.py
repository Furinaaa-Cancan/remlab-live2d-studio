"""Assemble the same interactive conference poster for direct offline viewing."""
import argparse
from base64 import b64encode
from pathlib import Path
from site_workflow import ROOT, workflow_section

DEFAULT = ROOT / '00_Start' / 'Poster' / 'index.html'


def inline_asset(key, data, extension):
    mime = {'webp': 'image/webp', 'jpg': 'image/jpeg', 'mp4': 'video/mp4'}[extension]
    return f"data:{mime};base64," + b64encode(data).decode()


# Tells site_system.py to embed the recorded readings as well.
inline_asset.embeds = True


def render(path):
    # No player scripts or camera permissions are needed by the poster.
    board = workflow_section(inline_asset)
    links = {
        './columbina/': '../../01_Player/Columbina.html',
        './layers/': '../../05_Artwork/Layers.html',
        './': '../../01_Player/Live.html',
    }
    for ref, local in links.items():
        board = board.replace(f'href="{ref}"', f'href="{local}"')
    board = board.replace('href="#">Back to the control panel ↑',
                          'href="../../01_Player/Live.html">Sandrone player ↗')
    board = board.replace('href="data:image/jpeg;', 'download="figure.jpg" href="data:image/jpeg;')
    page = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>From One Illustration to a Character That Performs With You · REM Lab</title>
<style>*{box-sizing:border-box}body{margin:0;background:#fffdf8}
button,input,select{font:inherit}button{cursor:pointer}img,video{max-width:100%}
</style></head><body>""" + board + '</body></html>'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding='utf-8', newline='\n')
    print('Interactive poster', path.stat().st_size, 'bytes')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=DEFAULT)
    render(p.parse_args().out)
