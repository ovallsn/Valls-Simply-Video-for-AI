"""Verify a release in one disposable installation, including the upgrade path."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio import updates


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install(setup, folder, version):
    if shutil.disk_usage(folder.parent).free < 2 * 1024**3:
        raise OSError("Release verification requires at least 2 GiB free on the temporary drive.")
    subprocess.run([str(setup), "/S", "/TEST", f"/D={folder}"], check=True, timeout=180)
    subprocess.run([str(folder / updates.EXE), "--check-install", version], check=True, timeout=45)
    return json.loads((folder / updates.MANIFEST).read_text("utf8"))


def verify(previous):
    release = ROOT / ".release"
    version = updates.VERSION
    setup = release / f"{updates.APP}-{version}-Setup-x64.exe"
    checksums = {}
    for line in (release / "SHA256SUMS.txt").read_text("utf8").splitlines():
        checksum, name = line.split("  ")
        if digest(release / name) != checksum:
            raise ValueError(f"Checksum mismatch: {name}")
        checksums[name] = checksum
    with tempfile.TemporaryDirectory(prefix="valls-check-") as temp:
        folder = Path(temp) / "app"
        old = install(previous, folder, previous.name.removeprefix(updates.APP + "-").removesuffix("-Setup-x64.exe"))
        package = release / f"{updates.APP}-{version}-update-{old['runtime']}.zip"
        with ZipFile(package) as archive:
            if archive.testzip() is not None:
                raise ValueError("Invalid update archive")
        shutil.copyfile(package, folder / ".update.zip")
        with patch.object(updates, "VERSION", old["version"]):
            updates.replace_files(folder, version, checksums[package.name])
        subprocess.run([str(folder / updates.EXE), "--check-install", version], check=True, timeout=45)
        upgraded = digest(folder / updates.EXE)
    with tempfile.TemporaryDirectory(prefix="valls-check-") as temp:
        fresh = Path(temp) / "fresh"
        if setup.name not in checksums:
            raise ValueError("Missing installer checksum")
        install(setup, fresh, version)
        if upgraded != digest(fresh / updates.EXE):
            raise ValueError("The installer and update differ")
    print("Installer and update verified. Temporary files removed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("previous", type=Path, help="Previous compatible Windows installer")
    verify(parser.parse_args().previous.resolve(strict=True))
