#!/usr/bin/env python3
"""Offline regression checks: no VPS access and no production modifications."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("velar_deploy", Path(__file__).with_name("velar_site_deploy.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

RELEASE = "123456789-1"
BASE_FILES = {
    "index.html": b"<html>old-production</html>",
    "style.css": b"body{color:#fff}",
    "responsive.css": b"@media(max-width:700px){}",
    "centered.css": b".frame{margin:auto}",
    "app.js": b"console.log('site')",
    "v7-form.js": b"console.log('form')",
}
NEW_FILES = dict(BASE_FILES, **{
    "index.html": b"<html>new-design</html>",
    "design-v8.css": b"body{background:#0a101b}",
})


class StaticReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patchers = [
            patch.object(app, "SITE", self.root / "site"),
            patch.object(app, "INCOMING", self.root / "incoming"),
            patch.object(app, "STATE", self.root / "active.json"),
            patch.object(app, "INITIAL_HASH", self.root / "initial.sha256"),
            patch.object(app, "BACKUPS", self.root / "backups"),
            patch.object(app, "fetch_local", side_effect=self.local_response),
        ]
        for p in self.patchers:
            p.start()
        app.SITE.mkdir()
        for name, content in BASE_FILES.items():
            (app.SITE / name).write_bytes(content)
        app.INITIAL_HASH.write_text(app.digest(BASE_FILES["index.html"]))

    def tearDown(self):
        for p in reversed(self.patchers):
            p.stop()
        self.temp.cleanup()

    def local_response(self, path):
        name = "index.html" if path == "/" else path.split("?", 1)[0].lstrip("/")
        return (app.SITE / name).read_bytes()

    def upload(self, files=NEW_FILES, injected=None):
        incoming = app.INCOMING / RELEASE
        incoming.mkdir(parents=True)
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            for filename, content in files.items():
                info = tarfile.TarInfo("./" + filename)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
            if injected:
                archive.addfile(injected)
        blob = stream.getvalue()
        (incoming / "site.tar.gz").write_bytes(blob)
        (incoming / "sha256.txt").write_text(app.digest(blob))

    def test_publish_and_rollback_static_files_only(self):
        self.upload()
        app.publish(RELEASE)
        self.assertEqual((app.SITE / "index.html").read_bytes(), NEW_FILES["index.html"])
        self.assertEqual((app.SITE / "design-v8.css").read_bytes(), NEW_FILES["design-v8.css"])
        self.assertEqual(json.loads(app.STATE.read_text())["release"], RELEASE)
        app.rollback(RELEASE)
        self.assertEqual((app.SITE / "index.html").read_bytes(), BASE_FILES["index.html"])
        self.assertFalse((app.SITE / "design-v8.css").exists())
        self.assertIsNone(json.loads(app.STATE.read_text())["release"])

    def test_fails_on_unapproved_live_drift(self):
        self.upload()
        (app.SITE / "index.html").write_text("drift")
        with self.assertRaisesRegex(RuntimeError, "drifted"):
            app.publish(RELEASE)

    def test_rejects_symlinked_payload(self):
        link = tarfile.TarInfo("./evil.js")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        self.upload(injected=link)
        with self.assertRaisesRegex(RuntimeError, "links or special files"):
            app.publish(RELEASE)

    def test_rejects_traversal_payload(self):
        info = tarfile.TarInfo("./../unsafe.js")
        info.size = 1
        incoming = app.INCOMING / RELEASE
        incoming.mkdir(parents=True)
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            archive.addfile(info, io.BytesIO(b"x"))
        blob = data.getvalue()
        (incoming / "site.tar.gz").write_bytes(blob)
        (incoming / "sha256.txt").write_text(app.digest(blob))
        with self.assertRaisesRegex(RuntimeError, "Invalid archive path"):
            app.archive_files(RELEASE)


if __name__ == "__main__":
    unittest.main()
