"""Opt-in Windows updates. Only release metadata is fetched on startup."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .runtime import install_dir

REPO = "ovallsn/Valls-Simply-Video-for-AI"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
APP = "VallsSimplifyVideoAI"
EXE = APP + ".exe"
MANIFEST = ".build-files.json"
VERSION = "0.31.10"


@dataclass(frozen=True)
class Update:
    version: str
    url: str
    size: int
    digest: str
    full: bool = False


def version_key(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", version):
        raise ValueError("Invalid version")
    return tuple(map(int, version.split(".")))


def select_update(release: dict, current: str, runtime: str) -> Update | None:
    if release.get("draft") or release.get("prerelease"):
        return None
    tag = release["tag_name"]
    version = tag.removeprefix("v")
    if tag != "v" + version or version_key(version) <= version_key(current):
        return None
    assets = {asset["name"]: asset for asset in release["assets"] if asset.get("state") == "uploaded"}
    for full in (False, True):
        name = f"{APP}-{version}-Setup-x64.exe" if full else f"{APP}-{version}-update-{runtime}.zip"
        if name not in assets:
            continue
        asset = assets[name]
        url = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
        checksum = asset.get("digest") or ""
        if (asset["browser_download_url"] != url or not re.fullmatch("sha256:[a-f0-9]{64}", checksum)
                or not 0 < asset["size"] < (2**31 if full else 100_000_000)):
            raise ValueError("Invalid update metadata")
        return Update(version, url, asset["size"], checksum[7:], full)
    raise ValueError("No compatible update package")


def check() -> Update | None:
    manifest = json.loads((install_dir() / MANIFEST).read_text("utf8"))
    request = Request(LATEST, headers={"Accept": "application/vnd.github+json", "User-Agent": APP})
    with urlopen(request, timeout=8) as response:
        return select_update(json.loads(response.read(2_000_000)), VERSION, manifest["runtime"])


def download(update: Update, path: Path, runner, progress):
    received = 0
    checksum = hashlib.sha256()
    with urlopen(update.url, timeout=20) as response, path.open("xb") as file:
        started = time.monotonic()
        while chunk := response.read(256 * 1024):
            runner.check()
            received += len(chunk)
            if received > update.size:
                raise ValueError("Unexpected update size")
            checksum.update(chunk)
            file.write(chunk)
            elapsed = time.monotonic() - started
            remaining = -1
            if received == update.size:
                remaining = 0
            elif elapsed >= 0.25:
                remaining = math.ceil((update.size - received) * elapsed / received)
            progress(received, remaining)
    if received != update.size or checksum.hexdigest() != update.digest:
        raise ValueError("Update verification failed")


def stage(update: Update, runner, progress) -> Path:
    root = install_dir()
    if update.full and not (root / "Desinstalar.exe").is_file():
        raise ValueError("This update requires the full installer from GitHub Releases.")
    with tempfile.TemporaryDirectory(dir=root, prefix=".download-") as temp:
        path = Path(temp) / "update.zip"
        download(update, path, runner, progress)
        runner.check()
        destination = root / (".update-setup.exe" if update.full else ".update.zip")
        path.rename(destination)
        return destination


def launch(update: Update):
    root = install_dir()
    if update.full:
        subprocess.Popen([str(root / ".update-setup.exe"), "/S", "/UPDATE", f"/D={root}"],
                         cwd=root, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        return
    worker = root / ".updater.exe"
    if worker.exists():
        worker.unlink()
    shutil.copyfile(root / EXE, worker)
    try:
        subprocess.Popen([str(worker), "--apply-update", update.version, update.digest, str(os.getpid())],
                         cwd=root, creationflags=subprocess.CREATE_NO_WINDOW,
                         env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    except OSError:
        worker.unlink(missing_ok=True)
        raise


def wait_for_exit(pid: int):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(handle, 30000) != 0:
            raise TimeoutError("The application did not close in time.")
    finally:
        kernel.CloseHandle(handle)


def replace_when_unlocked(source: Path, destination: Path):
    # Windows can keep the executable mapped briefly after the process exits.
    deadline = time.monotonic() + 30
    while True:
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(.25)


def install_executable(source: Path, destination: Path):
    """A mapped Windows image can be readable even when its name cannot be moved."""
    try:
        os.replace(source, destination)
    except PermissionError:
        if destination.exists():
            replace_when_unlocked(source, destination)
            return
        # Exclusive creation keeps a concurrently restored executable intact.
        with source.open("rb") as original:
            copy = destination.open("xb")
            try:
                with copy:
                    shutil.copyfileobj(original, copy)
            except OSError:
                destination.unlink(missing_ok=True)
                raise


def replace_files(root: Path, version: str, checksum: str):
    package = root / ".update.zip"
    with package.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != checksum:
            raise ValueError("Update verification failed")
    current = json.loads((root / MANIFEST).read_text("utf8"))
    with tempfile.TemporaryDirectory(dir=root, prefix=".apply-") as temp, ZipFile(package) as archive:
        stage = Path(temp)
        if sorted(archive.namelist()) != sorted([EXE, MANIFEST]):
            raise ValueError("Unexpected update contents")
        for name in (EXE, MANIFEST):
            if archive.getinfo(name).file_size > 100_000_000:
                raise ValueError("Update too large")
            with archive.open(name) as src, (stage / name).open("xb") as dest:
                shutil.copyfileobj(src, dest)
        manifest = json.loads((stage / MANIFEST).read_text("utf8"))
        if (manifest["version"] != version or version_key(version) <= version_key(VERSION)
                or manifest["runtime"] != current["runtime"]):
            raise ValueError("Incompatible update")
        executable = root / EXE
        backup = root / ".previous.exe"
        if backup.exists():
            with backup.open("rb") as saved, executable.open("rb") as current_file:
                duplicate = hashlib.file_digest(saved, "sha256").digest() == hashlib.file_digest(current_file, "sha256").digest()
            if duplicate:
                backup.unlink()
            else:
                # A previous failed update can leave a different recovery copy.
                backup = root / ".rollback.exe"
                if backup.exists():
                    raise FileExistsError("A previous update needs recovery.")
        candidate = root / ".candidate.exe"
        (stage / EXE).rename(candidate)
        try:
            subprocess.run([str(candidate), "--check-install", version], cwd=root, check=True, timeout=45,
                           env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
            # Windows may allow renaming a mapped executable but deny overwriting it.
            replace_when_unlocked(executable, backup)
            try:
                install_executable(candidate, executable)
                os.replace(stage / MANIFEST, root / MANIFEST)
            except Exception:
                install_executable(backup, executable)
                raise
            try:
                backup.unlink(missing_ok=True)
            except PermissionError:
                # Cleanup must not turn a committed update into a failed installation.
                try:
                    backup.rename(root / ".retired.exe")
                except OSError:
                    pass
        finally:
            try:
                candidate.unlink(missing_ok=True)
            except PermissionError:
                pass


def apply(version: str, checksum: str, parent: str):
    root = install_dir()
    executable = root / EXE
    try:
        wait_for_exit(int(parent))
        replace_files(root, version, checksum)
    except Exception as error:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, f"Update failed. {error}", APP, 0x10)
    finally:
        try:
            (root / ".update.zip").unlink(missing_ok=True)
        except OSError:
            pass
        try:
            if not executable.exists():
                for name in (".rollback.exe", ".previous.exe"):
                    backup = root / name
                    if backup.is_file():
                        install_executable(backup, executable)
                        break
            if executable.is_file():
                subprocess.Popen([str(executable)], cwd=root,
                                 env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        except OSError as error:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, f"Could not restart the app. {error}", APP, 0x10)
