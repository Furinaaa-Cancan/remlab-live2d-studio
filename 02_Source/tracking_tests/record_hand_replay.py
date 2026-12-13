"""Record the tracker's hands for every frame of the reference clip.

    python3 02_Source/tracking_tests/record_hand_replay.py replay.json

Plays the reference clip through 01_Player/Live.html as a fake camera at
60 Hz and writes, for each of the 635 frames, the list of tracked hands as
HandMapping receives them. fit_hand_prior.cjs and compare_occlusion.cjs
read this file. No real camera is used.
"""
import hashlib
import json
import sys
from pathlib import Path

from check_hands import REFERENCE, SHA, replay, sync_playwright

if __name__ == "__main__":
    out = Path(sys.argv[1])
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected reference clip")
    player = Path(__file__).resolve().parents[2] / "01_Player" / "Live.html"
    with sync_playwright() as pw, pw.chromium.launch(
        args=["--use-angle=metal", "--enable-gpu", "--mute-audio"]
    ) as browser:
        result = replay(browser, REFERENCE, "GPU", True, range(635), player)
    out.write_text(json.dumps([r["hands"] for r in result], separators=(",", ":")))
    print(len(result), sum(len(r["hands"]) for r in result))
