"""Run from 08_Batch with python3 -m unittest -v test_workshop.

Set PORTRAIT_SLOW=1 for the real Portrait.png build and Chromium interaction.
Optionally set PORTRAIT_MASK_CACHE to a validated .npz from an earlier run.
All Inbox, Output and cache writes go to an isolated temporary directory.
"""

import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import time
import unittest
from urllib.parse import quote

import batch
from server import BatchServer

PORTRAIT = Path(__file__).resolve().parent.parent / "05_Artwork" / "Portrait.png"


class WorkshopTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.server = self.enterContext(BatchServer(root, 0, watch=False))
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.05,))
        self.thread.start()
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join()
        if self.server.running():
            worker = self.server.process
            worker.terminate()
            worker.wait(timeout=10)

    def request(self, path, data=None, expected=200):
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=10
        )
        try:
            method = "GET" if data is None else "POST"
            conn.request(method, path, data, {"X-Local-Batch": "1"})
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, body[:200])
            return body
        finally:
            conn.close()

    def upload(self, name, data):
        path = "/api/upload?name=" + quote(name)
        return json.loads(self.request(path, data, 201))["name"]

    def status(self):
        return json.loads(self.request("/api/status"))

    def finished(self, count, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.status()
            jobs = status["jobs"]
            if (
                not status["running"]
                and len(jobs) == count
                and all(job["state"] in ("done", "failed") for job in jobs)
            ):
                return jobs
            time.sleep(0.25)
        self.fail(f"Batch did not finish: {status}")

    def test_upload_preserves_duplicates(self):
        self.assertEqual(self.status()["jobs"], [])
        self.request("/api/start", b"", 400)
        self.request("/api/upload?name=unsupported.txt", b"x", 400)
        original = self.upload("同名.png", b"original")
        duplicate = self.upload("同名.png", b"duplicate")
        self.assertNotEqual(original, duplicate)
        self.assertEqual((self.server.inbox / original).read_bytes(), b"original")
        self.assertEqual((self.server.inbox / duplicate).read_bytes(), b"duplicate")
        self.assertEqual([j["state"] for j in self.status()["jobs"]], ["pending"] * 2)

    def test_watch_detects_changed_input(self):
        name = self.upload("坏图.png", b"first")
        self.request("/api/start", b"", 202)
        (first,) = self.finished(1)
        self.assertEqual(first["state"], "failed")
        self.assertFalse(first["player"])
        self.request("/api/watch?enabled=1", b"")
        (self.server.inbox / name).write_bytes(b"second")
        self.assertEqual(self.status()["jobs"][0]["state"], "pending")
        (updated,) = self.finished(1)
        self.assertEqual(updated["state"], "failed")
        self.assertEqual(
            self.server.report()[name]["signature"],
            hashlib.sha256(b"second").hexdigest(),
        )

    @unittest.skipUnless(os.getenv("PORTRAIT_SLOW") == "1", "requires PORTRAIT_SLOW=1")
    def test_mixed_batch_reuse_and_player(self):
        cache = os.getenv("PORTRAIT_MASK_CACHE")
        if cache:
            from segment import load_cache

            rgb = batch.base_image(PORTRAIT)[1]
            self.assertIsNotNone(
                load_cache(rgb, Path(cache)), "Cache does not match Portrait.png"
            )
            key = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
            masks = self.server.output / ".masks"
            masks.mkdir()
            shutil.copyfile(cache, masks / (key + ".npz"))

        bad = self.upload("01 坏图.png", b"invalid image")
        good = self.upload("02 立绘.png", PORTRAIT.read_bytes())
        self.request("/api/watch?enabled=1", b"")
        failed, done = self.finished(2, timeout=900)
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(done["state"], "done", done["message"])
        self.assertFalse(failed["player"])
        record = self.server.report()[good]
        self.assertFalse(record["reused"])
        self.assertEqual(record["maskCache"], bool(cache))
        self.assertEqual(record["neutralDiff"], 0)
        folder = self.server.output / record["folder"]
        self.assertTrue(
            batch.cached_output(folder, record["signature"], batch.build_version())
        )
        checks = json.loads((folder / "browser-check.json").read_text(encoding="utf-8"))
        self.assertTrue(checks["ok"], checks["errors"])
        self.assertEqual(len(checks["poses"]), 9)
        self.assertEqual(len(list((folder / "layers").glob("*.png"))), done["layers"])
        self.assertGreater(done["layers"], 1)
        self.assertFalse(any(self.server.output.glob(".build-*")))

        # Change only the failed input. The watcher must reuse the good result.
        completed = (folder / "complete.json").stat().st_mtime_ns
        (self.server.inbox / bad).write_bytes(b"changed but still invalid")
        failed, reused = self.finished(2)
        self.assertEqual((failed["state"], reused["state"]), ("failed", "done"))
        self.assertTrue(self.server.report()[good]["reused"])
        self.assertEqual((folder / "complete.json").stat().st_mtime_ns, completed)
        self.assertEqual(reused["player"], done["player"])
        for key, filename in {
            "player": "index.html",
            "preview": "preview.png",
            "qa": "QA.jpg",
            "sheet": "layers.html",
            "psd": "artwork.psd",
        }.items():
            with self.subTest(artifact=key):
                self.assertTrue(reused[key].startswith("/results/"))
                digest = hashlib.sha256(self.request(reused[key])).hexdigest()
                self.assertEqual(digest, batch.file_hash(folder / filename))
        sheet = reused["sheet"].rsplit("/", 1)[0]
        sample = next((folder / "layers").glob("*.png"))
        self.assertEqual(
            self.request(sheet + "/layers/" + sample.name), sample.read_bytes()
        )
        for invalid in (
            "layers/layout.json",
            "layers/%2e%2e%2frig.json",
            "layers/9999_fake.png",
            "rig.json",
        ):
            self.request(sheet + "/" + invalid, expected=404)
        self.check_player(reused)

    def test_web_tab_import_cannot_read_paths_or_submit(self):
        for job in (
            {"name": "X", "actor": "/tmp"},
            {"name": "X", "actor": True},
            {"name": "X", "actor": 1, "image": "photo.png"},
            {"name": "X", "actor": 2, "eyes": "1"},
        ):
            self.request("/api/flow/import", json.dumps([job]).encode(), expected=400)
        self.assertFalse(self.status()["jobs"])

    def check_player(self, job):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            errors = []
            page.context.on("weberror", lambda event: errors.append(str(event.error)))
            base = f"http://127.0.0.1:{self.server.server_port}"
            page.goto(base + "/")
            page.locator("#tasks .failed").wait_for()
            with page.context.expect_page() as popup:
                page.locator("#results a.preview").click()
            player = popup.value
            player.wait_for_url(base + job["player"])
            player.wait_for_function("() => window.Rig && Rig.ready.then(() => true)")
            self.assertTrue(player.locator("canvas").is_visible())
            self.assertEqual(player.locator("h1").inner_text(), job["name"])
            player.locator("#views button").filter(has_text="向右").click()
            self.assertGreater(int(player.locator("#yaw").input_value()), 0)
            player.locator("#reset").click()
            self.assertEqual(player.locator("#yaw").input_value(), "0")
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
