import hashlib
import io
import json
import subprocess
import sys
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

    def test_download_progress_and_estimate(self):
        data = b"x" * (3 * 256 * 1024)
        update = updates.Update("0.32.0", "https://github.com/example.zip", len(data),
                                hashlib.sha256(data).hexdigest())
        samples = []
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "update.zip"
            with patch.object(updates, "urlopen", return_value=io.BytesIO(data)), \
                    patch.object(updates.time, "monotonic", side_effect=[10, 10.1, 12, 13]):
                updates.download(update, path, Runner(), lambda *sample: samples.append(sample))
            self.assertEqual(path.read_bytes(), data)
        self.assertEqual(samples, [(262144, -1), (524288, 1), (786432, 0)])

    def test_corrupt_download_is_discarded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            update = updates.Update("0.32.0", "https://github.com/example.zip", 3, "a" * 64)
            with patch.object(updates, "install_dir", return_value=root), patch.object(
                    updates, "urlopen", return_value=io.BytesIO(b"bad")):
                with self.assertRaises(ValueError):
                    updates.stage(update, Runner(), lambda *_: None)
            self.assertFalse(list(root.iterdir()))

    def test_wait_for_real_parent_process(self):
        if sys.platform != "win32":
            self.skipTest("Windows process handles")
        with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(.2)"]) as parent:
            updates.wait_for_exit(parent.pid)
            self.assertEqual(parent.poll(), 0)

    def test_retry_on_windows_file_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            source, target = path / "new.exe", path / "old.exe"
            source.write_bytes(b"new")
            target.write_bytes(b"old")
            original = updates.os.replace
            with patch.object(updates.os, "replace", side_effect=[PermissionError(), None]) as replace:
                with patch.object(updates.time, "sleep"):
                    updates.replace_when_unlocked(source, target)
                self.assertEqual(replace.call_count, 2)
            original(source, target)
            self.assertEqual(target.read_bytes(), b"new")

    def test_recover_when_windows_denies_rename(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup = root / ".previous.exe"
            backup.write_bytes(b"verified old executable")
            with patch.object(updates.os, "replace", side_effect=PermissionError):
                updates.install_executable(backup, root / updates.EXE)
            self.assertEqual((root / updates.EXE).read_bytes(), backup.read_bytes())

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
                with patch.object(updates, "replace_when_unlocked", side_effect=PermissionError()) as fail:
                    with self.assertRaises(PermissionError):
                        updates.replace_files(root, "0.32.0", digest)
                    self.assertEqual(fail.call_count, 1)
                self.assertEqual(exe.read_bytes(), b"old")
                self.assertFalse((root / ".previous.exe").exists())
                move = updates.replace_when_unlocked

                def fail_candidate(src, dest):
                    if src.name == ".candidate.exe":
                        raise PermissionError("locked candidate")
                    move(src, dest)

                with patch.object(updates, "install_executable", side_effect=fail_candidate):
                    with self.assertRaises(PermissionError):
                        updates.replace_files(root, "0.32.0", digest)
                self.assertEqual(exe.read_bytes(), b"old")
                self.assertFalse((root / ".previous.exe").exists())
                (root / ".previous.exe").write_bytes(b"old")
                original_replace = updates.os.replace

                def fail_manifest(src, dest):
                    if dest == manifest:
                        raise PermissionError("locked manifest")
                    original_replace(src, dest)

                with patch.object(updates.os, "replace", side_effect=fail_manifest):
                    with self.assertRaises(PermissionError):
                        updates.replace_files(root, "0.32.0", digest)
                self.assertEqual(exe.read_bytes(), b"old")
                self.assertFalse((root / ".previous.exe").exists())
                (root / ".previous.exe").write_bytes(b"older")
                updates.replace_files(root, "0.32.0", digest)
                self.assertEqual((root / ".previous.exe").read_bytes(), b"older")
                self.assertFalse((root / ".rollback.exe").exists())
                self.assertEqual(exe.read_bytes(), b"new")
                self.assertEqual(json.loads(manifest.read_text())["version"], "0.32.0")
