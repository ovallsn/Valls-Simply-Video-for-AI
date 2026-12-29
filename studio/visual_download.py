"""User-initiated download of the two pinned Qwen weights, without video data."""
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

from .media import AnalysisError, Progress, Runner
from .runtime import install_dir, visual_data_dir
from .vision import ENGINE
from .vision_summary import MODEL, PROJECTOR, TEXT_ENGINE

URL = "https://huggingface.co/unsloth/Qwen3-VL-4B-Instruct-GGUF/resolve/00c00da0690c4b14b5539b02c4ea5d7c9102b35e/"
FILES = {
    MODEL: (2497282336, "d4dcd426bfba75752a312b266b80fec8136fbaca13c62d93b7ac41fa67f0492b"),
    PROJECTOR: (836180640, "1b9f4e92f0fbda14d7d7b58baed86039b8a980fe503d9d6a9393f25c0028f1fc"),
}


def download_weights(folder: Path, runner: Runner, progress: Progress):
    total = sum(size for size, _ in FILES.values())
    if shutil.disk_usage(folder).free < total + 150_000_000:
        raise AnalysisError("Espacio insuficiente para el modelo visual.")
    received = 0
    for name, (size, checksum) in FILES.items():
        runner.check()
        digest = hashlib.sha256()
        with urlopen(URL + name, timeout=20) as response, (folder / name).open("xb") as file:
            while chunk := response.read(1024 * 1024):
                runner.check()
                received += len(chunk)
                if received > total:
                    raise AnalysisError("Tamaño inesperado del modelo visual.")
                file.write(chunk)
                digest.update(chunk)
                progress(int(100 * received / total), "Descargando modelo visual…")
        if (folder / name).stat().st_size != size or digest.hexdigest() != checksum:
            raise AnalysisError("No se pudo verificar el modelo visual.")


def install(runner: Runner, progress: Progress):
    engine = install_dir() / "visual-engine"
    target = visual_data_dir()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise AnalysisError("Ya existe una carpeta de modelo visual. Comprueba su contenido.")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="qwen-") as temp:
        stage = Path(temp) / "visual"
        shutil.copytree(engine, stage)
        if not all((stage / name).is_file() for name in (ENGINE, TEXT_ENGINE)):
            raise AnalysisError("Falta el motor visual.")
        weights = stage / "qwen"
        weights.mkdir()
        download_weights(weights, runner, progress)
        runner.check()
        stage.rename(target)
