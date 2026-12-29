from __future__ import annotations

import os
import sys
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]


def install_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else PROJECT


def runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return install_dir() / "runtime"
    return PROJECT / ".vendor" / "runtime"


def tessdata() -> Path:
    return runtime_dir() / "ocr" / "tessdata"


def whisper_files() -> tuple[Path, Path]:
    folder = runtime_dir() / "whisper"
    return folder / "bin" / "whisper-cli.exe", folder / "ggml-base.bin"


def app_icon() -> Path:
    return install_dir() / "assets" / "valls.ico"


def visual_data_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VallsSimplifyVideoAI" / "visual"
