import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from studio import updates
from studio.media import Runner


class UpdatesTest(unittest.TestCase):
    def test_release_selection(self):
        name = f"{updates.APP}-0.32.0-update-abc.zip"
        asset = {"name": name, "size": 500, "state": "uploaded", "digest": "sha256:" + "a" * 64,
                 "browser_download_url": f"https://github.com/{updates.REPO}/releases/download/v0.32.0/{name}"}
        release = {"tag_name": "v0.32.0", "assets": [asset]}
        self.assertIsNone(updates.select_update(release, "0.32.0", "abc"))
        self.assertIsNone(updates.select_update({**release, "prerelease": True}, "0.31.0", "abc"))
        self.assertEqual(updates.select_update(release, "0.9.0", "abc").version, "0.32.0")
        with self.assertRaises(ValueError):
            updates.select_update(release, "0.31.0", "wrong")
        asset["browser_download_url"] = "https://example.com/other.zip"
        with self.assertRaises(ValueError):
            updates.select_update(release, "0.31.0", "abc")

    def test_corrupt_download_is_discarded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            update = updates.Update("0.32.0", "https://github.com/example.zip", 3, "a" * 64)
            with patch.object(updates, "install_dir", return_value=root), patch.object(
                    updates, "urlopen", return_value=io.BytesIO(b"bad")):
                with self.assertRaises(ValueError):
                    updates.stage(update, Runner(), lambda *_: None)
            self.assertFalse(list(root.iterdir()))

    def test_rollback_and_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            exe = root / updates.EXE
            manifest = root / updates.MANIFEST
            exe.write_bytes(b"old")
            manifest.write_text(json.dumps({"runtime": "abc", "version": "0.31.0"}))
            package = root / ".update.zip"
            with ZipFile(package, "w") as archive:
                archive.writestr(updates.EXE, b"new")
                archive.writestr(updates.MANIFEST, json.dumps({"runtime": "abc", "version": "0.32.0"}))
            digest = hashlib.sha256(package.read_bytes()).hexdigest()
            with patch.object(updates, "VERSION", "0.31.0"), patch.object(subprocess, "run") as verify:
                verify.side_effect = subprocess.CalledProcessError(1, "check")
                with self.assertRaises(subprocess.CalledProcessError):
                    updates.replace_files(root, "0.32.0", digest)
                self.assertEqual(exe.read_bytes(), b"old")
                self.assertEqual(json.loads(manifest.read_text())["version"], "0.31.0")
                verify.side_effect = None
                updates.replace_files(root, "0.32.0", digest)
                self.assertEqual(exe.read_bytes(), b"new")
                self.assertEqual(json.loads(manifest.read_text())["version"], "0.32.0")
