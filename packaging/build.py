"""Prepare pinned offline engines and build the Windows application."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PACKAGING = ROOT / "packaging"
VENDOR = ROOT / ".vendor"
CACHE = VENDOR / "cache"
RUNTIME = VENDOR / "runtime"
NOTICE = VENDOR / "third-party"
RELEASE = ROOT / ".release"
APP = "VallsSimplifyVideoAI"
VERSION = "0.31.10"
WHEEL = "tesserocr-2.11.0-cp314-cp314-win_amd64.whl"
FFMPEG_REV = "0cad0744d7b8346c4100412f72cf338f814862d9"
FFMPEG_BUILD_REV = "572b5a81cf03f3b5cee8763e21d8bac1201edf0b"
WHISPER_REV = "5eaee0cc9024eb9e9a99469199920c8b7f5cb9ec"
TESSDATA_REV = "65727574dfcd264acbb0c3e07860e4e9e9b22185"


def run(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download(name, url, expected=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    result = CACHE / name
    if result.is_file() and (expected is None or digest(result) == expected):
        return result
    print(f"Preparando {name}…", flush=True)
    partial = result.with_suffix(result.suffix + ".part")
    run("curl.exe", "--fail", "--location", "--silent", "--show-error", "--retry", "2",
        "--output", str(partial), url)
    if expected and digest(partial) != expected:
        raise ValueError(f"SHA-256 incorrecto para {name}")
    partial.replace(result)
    return result


def select_zip(archive, destination, include):
    destination.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as package:
        for item in package.infolist():
            path = PurePosixPath(item.filename)
            if not item.is_dir() and include(path):
                final = destination / path.name
                if final.is_file() and final.stat().st_size == item.file_size:
                    with final.open("rb") as file:
                        checksum = 0
                        for block in iter(lambda: file.read(1024**2), b""):
                            checksum = zlib.crc32(block, checksum)
                    if checksum == item.CRC:
                        continue
                stage = final.with_suffix(final.suffix + ".part")
                with package.open(item) as source, stage.open("wb") as output:
                    shutil.copyfileobj(source, output)
                stage.replace(final)


def copy_verified(source, destination):
    if destination.is_file() and source.stat().st_size == destination.stat().st_size:
        if digest(source) == digest(destination):
            return
    stage = destination.with_suffix(destination.suffix + ".part")
    shutil.copyfile(source, stage)
    stage.replace(destination)


def prepare():
    lock = json.loads((PACKAGING / "runtime-lock.json").read_text(encoding="utf-8"))
    payload = {name: download(name, entry["url"], entry["sha256"]) for name, entry in lock.items()
               if not name.endswith(".onnx")}
    for variant in ("cpu", "vulkan"):
        engine = VENDOR / "visual-engine"
        if variant == "vulkan":
            engine = engine / variant
        select_zip(payload[f"llama-b13793-bin-win-{variant}-x64.zip"], engine,
                   lambda path: path.suffix == ".dll" or path.name in ("llama-mtmd-cli.exe", "llama-completion.exe"))
    if GPU:
        gpu_dir = RUNTIME / "ocr" / "gpu"
        gpu_dir.mkdir(parents=True, exist_ok=True)
        models = Path(importlib.util.find_spec("rapidocr").origin).parent / "models"
        for name in ("ch_PP-OCRv4_det_infer.onnx", "ch_ppocr_mobile_v2.0_cls_infer.onnx"):
            copy_verified(models / name, gpu_dir / name)
        name = "en_PP-OCRv4_rec_infer.onnx"
        if not (gpu_dir / name).is_file() or digest(gpu_dir / name) != lock[name]["sha256"]:
            copy_verified(download(name, **lock[name]), gpu_dir / name)
    downloader = RUNTIME / "yt-dlp"
    downloader.mkdir(parents=True, exist_ok=True)
    copy_verified(payload["yt-dlp.exe"], downloader / "yt-dlp.exe")
    select_zip(payload["deno-windows.zip"], RUNTIME / "deno", lambda path: path.name == "deno.exe")
    yt_notice = NOTICE / "yt-dlp"
    yt_notice.mkdir(parents=True, exist_ok=True)
    copy_verified(payload["yt-dlp.tar.gz"], yt_notice / "yt-dlp.tar.gz")
    select_zip(payload["ffmpeg.zip"], RUNTIME / "ffmpeg" / "bin",
               lambda path: path.parent.name == "bin"
               and (path.name in {"ffmpeg.exe", "ffprobe.exe"} or path.suffix == ".dll"))
    select_zip(payload["ffmpeg.zip"], NOTICE / "FFmpeg", lambda path: path.name == "LICENSE.txt")
    select_zip(payload["whisper.zip"], RUNTIME / "whisper" / "bin",
               lambda path: path.name in {"whisper-cli.exe", "whisper.dll"}
               or (path.name.startswith("ggml") and path.suffix == ".dll"))
    copy_verified(payload["ggml-base.bin"], RUNTIME / "whisper" / "ggml-base.bin")
    data = RUNTIME / "ocr" / "tessdata"
    data.mkdir(parents=True, exist_ok=True)
    for name in payload:
        if not name.endswith(".traineddata"):
            continue
        copy_verified(payload[name], data / name)
    run("uv", "pip", "install", "--python", sys.executable, "--no-deps", str(payload[WHEEL]))


GPU = all(importlib.util.find_spec(name) for name in ("rapidocr", "onnxruntime"))


def notices():
    for package in ("langdetect", "six"):
        distribution = importlib.metadata.distribution(package)
        for file in distribution.files:
            if file.name in ("LICENSE", "NOTICE"):
                target = NOTICE / package / file.name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file.locate(), target)
    shutil.copyfile(PACKAGING / "THIRD-PARTY.md", NOTICE / "THIRD-PARTY.md")
    shutil.copyfile(PACKAGING / "runtime-lock.json", NOTICE / "runtime-lock.json")
    g = "https://raw.githubusercontent.com"
    licenses = {
        "llama.cpp/LICENSE.txt": f"{g}/ggml-org/llama.cpp/b13793/LICENSE",
        "Qwen/LICENSE.txt": f"{g}/QwenLM/Qwen3-VL/main/LICENSE",
        "RapidOCR/LICENSE.txt": f"{g}/RapidAI/RapidOCR/v3.4.2/LICENSE",
        "Deno/LICENSE.md": f"{g}/denoland/deno/v2.9.10/LICENSE.md",
        "yt-dlp/LICENSE.txt": f"{g}/yt-dlp/yt-dlp/2026.12.12/LICENSE",
        "yt-dlp/THIRD_PARTY_LICENSES.txt": f"{g}/yt-dlp/yt-dlp/2026.12.12/THIRD_PARTY_LICENSES.txt",
        "yt-dlp/GPL-3.0.txt": f"{g}/FFmpeg/FFmpeg/{FFMPEG_REV}/COPYING.GPLv3",
        "FFmpeg/GPL-3.0.txt": f"{g}/FFmpeg/FFmpeg/{FFMPEG_REV}/COPYING.GPLv3",
        "Whisper/whisper.cpp.txt": f"{g}/ggml-org/whisper.cpp/{WHISPER_REV}/LICENSE",
        "Whisper/whisper-model.txt": f"{g}/openai/whisper/v20250625/LICENSE",
        "OCR/Tesseract.txt": f"{g}/tesseract-ocr/tesseract/5.5.3/LICENSE",
        "OCR/Leptonica.txt": f"{g}/DanBloomberg/leptonica/1.87.0/leptonica-license.txt",
        "OCR/tessdata_fast.txt": f"{g}/tesseract-ocr/tessdata_fast/{TESSDATA_REV}/LICENSE",
        "OCR/cysignals.txt": f"{g}/sagemath/cysignals/1.12.6/LICENSE",
        "Qt/LGPL-3.0.txt": f"{g}/qt/qtbase/v6.12.1/LICENSES/LGPL-3.0-only.txt",
        "Qt/GPL-3.0.txt": f"{g}/FFmpeg/FFmpeg/{FFMPEG_REV}/COPYING.GPLv3",
        "Python/LICENSE.txt": f"{g}/python/cpython/v3.14.7/LICENSE",
    }
    for target, url in licenses.items():
        path = NOTICE / target
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(download(target.replace("/", "-"), url), path)
    packages = ["tesserocr", "pillow", "PySide6-Essentials", "shiboken6", "PyInstaller"]
    if GPU:
        packages.extend(["rapidocr", "onnxruntime-directml", "opencv-python", "numpy", "pyclipper", "shapely"])
    for name in packages:
        distribution = importlib.metadata.distribution(name)
        for file in distribution.files or []:
            if "licenses" not in file.parts:
                continue
            source = Path(distribution.locate_file(file))
            if source.is_file():
                destination = NOTICE / name / Path(*file.parts[file.parts.index("licenses") + 1:])
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
    if GPU:
        packages_dir = Path(importlib.util.find_spec("onnxruntime").origin).parent.parent
        for file in ("onnxruntime/LICENSE", "onnxruntime/ThirdPartyNotices.txt", "cv2/LICENSE.txt", "cv2/LICENSE-3RD-PARTY.txt"):
            target = NOTICE / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(packages_dir / file, target)
    third_party = NOTICE / "FFmpeg"
    with (third_party / "build-config.txt").open("w", encoding="utf-8") as config:
        ffmpeg = str(RUNTIME / "ffmpeg" / "bin" / "ffmpeg.exe")
        run(ffmpeg, "-version", stdout=config)
        run(ffmpeg, "-L", stdout=config)


def ffmpeg_source():
    sources = {
        "FFmpeg.tar.gz": f"https://codeload.github.com/FFmpeg/FFmpeg/tar.gz/{FFMPEG_REV}",
        "FFmpeg-Builds.tar.gz": f"https://codeload.github.com/FFmpeg-Builds/FFmpeg-Builds/tar.gz/{FFMPEG_BUILD_REV}",
    }
    RELEASE.mkdir(exist_ok=True)
    with ZipFile(RELEASE / "FFmpeg-fuentes.zip", "w", compression=ZIP_DEFLATED) as output:
        for name, url in sources.items():
            output.write(download(name, url), name)
        output.write(NOTICE / "FFmpeg" / "build-config.txt", "build-config.txt")
        output.write(NOTICE / "FFmpeg" / "LICENSE.txt", "LICENSE.txt")
        output.write(NOTICE / "FFmpeg" / "GPL-3.0.txt", "GPL-3.0.txt")


MANIFEST = ".build-files.json"


def inventory(folder: Path) -> dict[str, int]:
    files = {}
    for path in folder.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Enlace inesperado en la distribución: {path}")
        if path.is_file() and path != folder / MANIFEST:
            files[path.relative_to(folder).as_posix()] = path.stat().st_size
    return files


def reuse_python_library(folder: Path):
    # PyInstaller can reorder identical entries, changing the update fingerprint.
    name = "_internal/base_library.zip"
    previous = ROOT / "dist" / "current" / APP / name
    candidate = folder / name
    if not previous.is_file() or not candidate.is_file():
        return
    with ZipFile(previous) as old, ZipFile(candidate) as new:
        names = new.namelist()
        if len(set(names)) != len(names) or sorted(names) != sorted(old.namelist()):
            return
        if any(old.read(entry) != new.read(entry) for entry in names):
            return
    shutil.copyfile(previous, candidate)


def write_manifest(folder: Path):
    reuse_python_library(folder)
    files = inventory(folder)
    runtime = hashlib.sha256()
    for name in sorted(files):
        if name != APP + ".exe":
            runtime.update(name.encode("utf8") + digest(folder / name).encode("ascii"))
    key = runtime.hexdigest()[:20]
    (folder / MANIFEST).write_text(json.dumps({"version": VERSION, "runtime": key, "files": files}), "utf8")
    return key


def publish(staged: Path, active: Path):
    """Replace only the managed portable build and restore it if promotion fails."""
    previous = active.with_name(".previous")
    if previous.exists() or previous.is_symlink():
        raise FileExistsError(f"Hay una actualización pendiente en {previous}")
    if active.is_symlink() or active.is_junction():
        raise ValueError(f"Ruta de distribución inesperada: {active}")
    if active.exists():
        manifest = json.loads((active / MANIFEST).read_text("utf8"))
        if inventory(active) != manifest["files"]:
            raise ValueError("La carpeta activa contiene cambios ajenos a la compilación.")
        active.rename(previous)
    try:
        staged.rename(active)
    except OSError:
        if previous.exists():
            previous.rename(active)
        raise
    if previous.exists():
        shutil.rmtree(previous)


def build():
    notices()
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    if dist.resolve() != dist or (dist / "current").is_junction() or (dist / "current").is_symlink():
        raise ValueError("La distribución debe estar dentro del proyecto.")
    active = dist / "current" / APP
    active.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist, prefix=".build-") as temp:
        bundled = compile_bundle(Path(temp))
        run(str(bundled / (APP + ".exe")), "--check-install", VERSION, timeout=45)
        write_manifest(bundled)
        publish(bundled, active)
    return active


def compile_bundle(destination: Path):
    bundled = destination / APP
    gpu_args = ["--collect-all", "rapidocr", "--collect-all", "onnxruntime",
                "--collect-all", "shapely", "--hidden-import", "pyclipper"] if GPU else []
    run(sys.executable, "-m", "PyInstaller", *gpu_args, "--clean", "--noconfirm", "--windowed", "--onedir",
        "--name", APP, "--icon", str(ROOT / "assets" / "valls.ico"), "--collect-binaries", "tesserocr",
        "--hidden-import", "tesserocr.cysignals.signals", "--collect-data", "langdetect",
        "--distpath", str(destination), str(ROOT / "run.py"))
    excluded = ["cuda"] if GPU else ["cuda", "gpu"]
    shutil.copytree(RUNTIME, bundled / "runtime", ignore=shutil.ignore_patterns(*excluded))
    shutil.copytree(VENDOR / "visual-engine", bundled / "visual-engine")
    shutil.copytree(NOTICE, bundled / "third-party")
    shutil.copytree(ROOT / "assets", bundled / "assets")
    shutil.copytree(ROOT / "studio" / "locales", bundled / "studio" / "locales")
    ffmpeg_source()
    return bundled


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true", help="Prepara los motores y modelos locales.")
    parser.add_argument("--nsis", type=Path, help="Ruta a makensis.exe para crear el instalador.")
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 14):
        parser.error("La compilación fijada usa Windows x64 con Python 3.14.")
    prepare()
    if not args.prepare_only:
        if args.nsis:
            shutil.copyfile(args.nsis.resolve().parent / "COPYING", NOTICE / "NSIS.txt")
            notices()
            RELEASE.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=RELEASE, prefix="setup-") as temp:
                bundled = compile_bundle(Path(temp))
                run(str(bundled / (APP + ".exe")), "--check-install", VERSION, timeout=45)
                write_manifest(bundled)
                installer(bundled, args.nsis.resolve())
            print(f"Instalador listo en {RELEASE}")
        else:
            print(f"Aplicación lista en {build()}")


def installer(bundled: Path, compiler: Path):
    owned = sorted(bundled.rglob("*"))
    lines = []
    for file in owned:
        if file.is_file():
            lines.append(f'Delete "$INSTDIR\\{file.relative_to(bundled)}"')
    for directory in sorted((item for item in owned if item.is_dir()), key=lambda item: -len(item.parts)):
        lines.append(f'RMDir "$INSTDIR\\{directory.relative_to(bundled)}"')
    manifest = VENDOR / "uninstall.nsh"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    run(str(compiler), "/INPUTCHARSET", "UTF8", f"/DVALLS_APP_DIR={bundled}", f"/DVALLS_INSTALL_DIR={RELEASE}",
        f"/DVALLS_UNINSTALL={manifest}", f"/DVALLS_VERSION={VERSION}", str(PACKAGING / "installer.nsi"))
    setup = RELEASE / f"{APP}-{VERSION}-Setup-x64.exe"
    if setup.stat().st_size >= 2**31:
        raise ValueError("El instalador supera el límite de GitHub Releases.")
    runtime = json.loads((bundled / MANIFEST).read_text("utf8"))["runtime"]
    update = RELEASE / f"{APP}-{VERSION}-update-{runtime}.zip"
    with ZipFile(update, "w", compression=ZIP_DEFLATED) as output:
        for name in (APP + ".exe", MANIFEST):
            output.write(bundled / name, name)
    files = [setup, update, RELEASE / "FFmpeg-fuentes.zip"]
    (RELEASE / "SHA256SUMS.txt").write_text("".join(f"{digest(path)}  {path.name}\n" for path in files), "utf8")


if __name__ == "__main__":
    main()
