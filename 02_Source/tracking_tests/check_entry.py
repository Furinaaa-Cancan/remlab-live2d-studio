"""Exercise the deployed entry offline, including a same-length corrupt response."""

import json
from pathlib import Path
import re
import sys

from playwright.sync_api import sync_playwright

SITE = "https://furinaaa-cancan.github.io/remlab-live2d-studio/"


def check(browser, dist):
    for role in ("", "columbina/"):
        root = dist / role
        landing = (root / "index.html").read_text(encoding="utf-8")
        if "const entry=" not in landing:
            # The previous step keeps the already-tested full player if a
            # future source edit no longer matches a tracked CDN pack.
            assert "const files=" in landing and "window.LiveAssets=" in landing
            print(f"Full player retained for {role or 'root'}")
            continue
        config = json.loads(re.search(r"const entry=(.+);", landing)[1])
        packed = (root / config["local"]).read_bytes()
        faults, local, cdn = [], [], []
        page = browser.new_page()
        page.on("pageerror", lambda error: faults.append(str(error)))

        def serve(route):
            url = route.request.url
            if url in {"https://" + domain + config["path"]
                       for domain in ["cdn.jsdmirror.com", "cdn.jsdelivr.net"]}:
                cdn.append(url)
                # Both CDN copies for the second player fail verification.
                data = packed if not role else bytes([packed[0] ^ 1]) + packed[1:]
                return route.fulfill(body=data, headers={"Access-Control-Allow-Origin": "*"})
            if url == SITE + role:
                return route.fulfill(body=landing, content_type="text/html; charset=utf-8")
            if url == SITE + role + Path(config["local"]).name:
                local.append(url)
                return route.fulfill(body=packed)
            if url.startswith(SITE + "icon-"):
                return route.fulfill(path=dist / url.split("/")[-1])
            faults.append("Unexpected startup request: " + url[:120])
            route.abort()

        page.route("**/*", serve)
        page.goto(SITE + role, wait_until="domcontentloaded")
        page.wait_for_function("""window.LiveAssets && !document.querySelector('main[data-loading]') &&
            document.querySelector('#cam-toggle:enabled') && (window.Sand || window.Columbina)""", timeout=60_000)
        assert cdn and len(local) == int(bool(role)), (cdn, local)
        assert not page.evaluate("!!document.querySelector('.preview video')?.srcObject")
        assert not faults, faults
        page.close()
        print(f"Verified {role or 'root'} entry, {len(local)} origin fallback(s)")


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch() as browser:
        check(browser, Path(sys.argv[1]))
