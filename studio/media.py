from __future__ import annotations

import ctypes
import json
import math
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from threading import Event, Lock
from typing import Callable

from PIL import Image, ImageChops

from .runtime import runtime_dir


class Cancelled(Exception):
    pass


class AnalysisError(Exception):
    pass


Progress = Callable[[int, str], None]

# Playlists and network-capable demuxers are outside the supported input set.
LOCAL_INPUT = [
    "-protocol_whitelist", "file,pipe", "-format_whitelist",
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpegts,mpeg,mpegvideo,asf,flv,ogg,mxf",
]


def local_path(path: Path) -> Path:
    path = path.resolve()
    if os.name == "nt":
        drive_type = ctypes.windll.kernel32.GetDriveTypeW(path.anchor)
        if drive_type == 4 or path.drive.startswith("\\\\"):
            raise AnalysisError("Elige un archivo o una carpeta en una unidad local.")
    return path


class Runner:
    def __init__(self):
        self.cancelled = Event()
        self.lock = Lock()
        self.process: subprocess.Popen | None = None
        self.process_tree = False
        self.visual_device: str | None = None
        self.visual_backend = "CPU"

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.process is not None:
                if self.process_tree and os.name == "nt" and self.process.poll() is None:
                    taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
                    subprocess.run(
                        [str(taskkill), "/PID", str(self.process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
                    )
                self.process.kill()

    def check(self):
        if self.cancelled.is_set():
            raise Cancelled

    def run(
        self, args: list[str], *, cwd: Path | None = None,
        line: Callable[[str], None] | None = None, tree: bool = False,
        timeout: float | None = None, input_text: str | None = None,
        block_size: int = 0, block: Callable[[bytes], None] | None = None,
    ) -> str:
        with tempfile.TemporaryFile() as errors:
            with self.lock:
                self.check()
                self.process_tree = tree
                self.process = process = subprocess.Popen(
                    args, cwd=cwd, stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=errors, text=not block, encoding=None if block else "utf-8", errors=None if block else "replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            try:
                if block:
                    output = ""
                    assert process.stdout is not None
                    with process.stdout:
                        while data := process.stdout.read(block_size):
                            self.check()
                            if len(data) != block_size:
                                raise AnalysisError("Fotograma incompleto durante el análisis.")
                            block(data)
                    process.wait()
                elif line is None:
                    try:
                        output, _ = process.communicate(input=input_text, timeout=timeout)
                    except subprocess.TimeoutExpired as error:
                        raise AnalysisError("Tiempo de espera agotado.") from error
                else:
                    output = ""
                    assert process.stdout is not None
                    with process.stdout:
                        for value in process.stdout:
                            self.check()
                            line(value.rstrip())
                    process.wait()
                self.check()
                if process.returncode:
                    errors.seek(max(0, errors.seek(0, 2) - 2300))
                    detail = errors.read().decode("utf-8", "replace").strip()
                    raise AnalysisError(detail or f"{Path(args[0]).name} terminó con código {process.returncode}.")
                return output
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                with self.lock:
                    self.process = None
                    self.process_tree = False


def ffmpeg_tools() -> tuple[str, str]:
    folder = local_path(runtime_dir() / "ffmpeg" / "bin")
    ffmpeg, ffprobe = folder / "ffmpeg.exe", folder / "ffprobe.exe"
    if not ffmpeg.is_file() or not ffprobe.is_file():
        raise AnalysisError("Faltan archivos de vídeo de la aplicación. Reinstala el paquete completo.")
    return str(ffmpeg), str(ffprobe)


def number(value, default=0.0) -> float:
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else default
    except (ValueError, TypeError):
        return default


def ratio(value: str) -> float:
    try:
        return float(Fraction(value.replace(":", "/")))
    except (ValueError, ZeroDivisionError):
        return 0.0


@dataclass(frozen=True)
class Video:
    path: Path
    format: str
    codec: str
    duration: float
    width: int
    height: int
    rotation: float
    sample_aspect: float
    fps: float
    audio: bool
    stream_index: int
    count_hint: int

    @property
    def estimated_count(self) -> int:
        return self.count_hint or round(self.duration * self.fps)

    @property
    def display_size(self) -> tuple[int, int]:
        width = round(self.width * self.sample_aspect)
        angle = math.radians(self.rotation)
        sin, cos = abs(math.sin(angle)), abs(math.cos(angle))
        return (max(1, round(width * cos + self.height * sin)),
                max(1, round(self.height * cos + width * sin)))


def probe(path: Path, ffprobe: str, runner: Runner) -> Video:
    path = local_path(path)
    if not path.is_file():
        raise AnalysisError("Selecciona un archivo de vídeo válido.")
    result = runner.run([
        ffprobe, "-v", "error", *LOCAL_INPUT, "-show_streams", "-show_format", "-of", "json", str(path),
    ])
    data = json.loads(result)
    streams = data.get("streams", [])
    stream = next((item for item in streams if item["codec_type"] == "video"
                   and not item.get("disposition", {}).get("attached_pic")), None)
    if stream is None:
        raise AnalysisError("Este archivo no contiene una pista de vídeo compatible.")
    container = data.get("format", {})
    duration = number(container.get("duration")) or number(stream.get("duration"))
    if duration <= 0:
        raise AnalysisError("FFprobe no pudo determinar la duración del vídeo.")
    display_matrix = next((item for item in stream.get("side_data_list", []) if "rotation" in item), {})
    return Video(
        path, container.get("format_long_name", path.suffix.upper()),
        stream.get("codec_name", "desconocido"), duration, stream["width"], stream["height"],
        number(display_matrix.get("rotation", stream.get("tags", {}).get("rotate"))),
        ratio(stream.get("sample_aspect_ratio", "1:1")) or 1.0,
        ratio(stream.get("avg_frame_rate", "0/0")) or ratio(stream.get("r_frame_rate", "0/0")),
        any(item["codec_type"] == "audio" for item in streams), stream["index"],
        int(number(stream.get("nb_frames"))),
    )


def clock(seconds: float, separator: str = ".") -> str:
    milliseconds = round(seconds * 1000)
    sign = "-" if milliseconds < 0 else ""
    minutes, millis = divmod(abs(milliseconds), 60000)
    hours, minutes = divmod(minutes, 60)
    sec, millis = divmod(millis, 1000)
    return f"{sign}{hours:02}:{minutes:02}:{sec:02}{separator}{millis:03}"


def ffmpeg_input(ffmpeg: str, video: Video) -> list[str]:
    return [
        ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-xerror", "-filter_threads", "2",
        "-copyts", "-start_at_zero", *LOCAL_INPUT, "-i", str(video.path),
    ]


TIMING = re.compile(r"^frame:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:")
CUT = "lavfi.scd.score="


class ScreenChanges:
    """Find a localized jump between stable frames, independently of the sampling grid."""

    def __init__(self, size: tuple[int, int]):
        self.size = size
        self.previous = None
        self.index = 0
        self.pending = None
        self.changes: list[tuple[int, int, int]] = []
        self.stable = True

    def read(self, data: bytes):
        image = Image.frombytes("L", self.size, data)
        index = self.index
        self.index += 1
        if self.previous is None:
            self.previous = image
            return
        diff = ImageChops.difference(image, self.previous)
        self.previous = image
        mask = diff.point([0] * 26 + [255] * 230)
        count = mask.histogram()[255]
        peak = mask.resize((12, 12), Image.Resampling.BOX).getextrema()[1]
        stable = count < 10 or peak < 18
        if self.pending and stable:
            self.changes.append(self.pending)
        self.pending = None
        if self.stable and 12 <= count <= len(data) * .18 and peak >= 30:
            self.pending = (index - 1, index, peak * count)
        self.stable = stable


def scan(
    video: Video, ffmpeg: str, runner: Runner, progress: Progress,
    *, changes: list[tuple[int, int]] | None = None,
) -> tuple[list[float], list[int]]:
    times: list[float] = []
    cuts = [0]

    def read(line: str):
        match = TIMING.match(line)
        if match:
            if int(match[1]) != len(times):
                raise AnalysisError("El índice de fotogramas de FFmpeg es incoherente.")
            times.append(int(match[2]) / 1_000_000)
            if len(times) % 120 == 0:
                progress(min(34, 3 + int(31 * times[-1] / video.duration)), "Detectando cortes y leyendo tiempos…")
        elif line.startswith(CUT) and len(times) > 1 and number(line[len(CUT):]) >= 10:
            index = len(times) - 1
            if times[index] - times[cuts[-1]] >= 0.25:
                cuts.append(index)

    # Normalize the filter timebase before reading integer PTS. No FPS filter is used.
    filters = "scale=320:320:force_original_aspect_ratio=decrease,setsar=1,settb=AVTB,scdet,metadata=mode=print:key=lavfi.scd.score:file=-:direct=1"
    args = [*ffmpeg_input(ffmpeg, video), "-map", f"0:{video.stream_index}", "-an", "-sn", "-dn"]
    if changes is None:
        runner.run([*args, "-vf", filters, "-fps_mode", "passthrough", "-f", "null", "-"], line=read)
    else:
        width, height = video.display_size
        size = (72, 128) if height > width else (128, 72)
        detector = ScreenChanges(size)
        with tempfile.TemporaryDirectory() as working:
            filters = filters.replace("file=-", "file=timing.txt")
            filters += f",scale={size[0]}:{size[1]}:flags=area,format=gray"
            runner.run([*args, "-vf", filters, "-fps_mode", "passthrough", "-c:v", "rawvideo",
                        "-threads", "1", "-f", "rawvideo", "-"], cwd=Path(working),
                       block_size=math.prod(size), block=detector.read)
            with (Path(working) / "timing.txt").open(encoding="utf-8") as timing:
                for line in timing:
                    runner.check()
                    read(line.rstrip())
        if detector.pending:
            detector.changes.append(detector.pending)
        if len(times) != detector.index:
            raise AnalysisError("El índice de fotogramas de FFmpeg es incoherente.")
        boundaries = set(cuts)
        # Keep the strongest change in each short burst, e.g. a button animation.
        last = -1.0
        best = 0
        for before, after, strength in detector.changes:
            if after in boundaries:
                continue
            if times[after] - last >= .3:
                changes.append((before, after))
                last, best = times[after], strength
            elif strength > best:
                changes[-1] = (before, after)
                best = strength
    if not times:
        raise AnalysisError("No se pudieron leer fotogramas del vídeo.")
    if any(first > second for first, second in zip(times, times[1:])):
        raise AnalysisError("El vídeo contiene marcas de tiempo fuera de orden.")
    return times, cuts


def selection(indices: list[int], start: int, end: int) -> str:
    """A balanced FFmpeg expression avoids a linear chain of eq() calls."""
    if end - start == 1:
        return f"eq(n,{indices[start]})"
    if indices[end - 1] - indices[start] == end - start - 1:
        return f"between(n,{indices[start]},{indices[end - 1]})"
    mid = (start + end) // 2
    return f"if(lt(n,{indices[mid]}),{selection(indices, start, mid)},{selection(indices, mid, end)})"


def extract(
    folder: Path, video: Video, ffmpeg: str, runner: Runner, progress: Progress,
    indices: list[int], full: bool, *, all_frames: bool = False, edge_limit: int = 1280,
    crop_top: int = 0,
):
    folder.mkdir()
    if not indices:
        return
    # FFmpeg applies container rotation before these filters. Normalize anamorphic inputs.
    scale = "scale=w='max(1,round(iw*sar))':h=ih,setsar=1"
    if not full:
        factor = f"min(1,min({edge_limit}/(iw*sar),{edge_limit}/ih))"
        scale = f"scale=w='max(1,round(iw*sar*{factor}))':h='max(1,round(ih*{factor}))',setsar=1"
    if crop_top:
        top = f"floor(ih*{crop_top}/100)"
        scale += f",crop=w=iw:h=ih-{top}:x=0:y={top}:exact=1"
    filters = scale if all_frames else f"select='{selection(indices, 0, len(indices))}',{scale}"
    script = folder / "filters.txt"
    script.write_text(filters, encoding="ascii")

    def read(line: str):
        if line.startswith("frame="):
            done = int(number(line[6:]))
            progress(min(78, 35 + round(43 * done / len(indices))), f"Extrayendo fotogramas · {done:,} de {len(indices):,}")

    runner.run([
        *ffmpeg_input(ffmpeg, video), "-map", f"0:{video.stream_index}", "-an", "-sn", "-dn",
        "-/filter:v", script.name, "-fps_mode", "passthrough", "-q:v", "2" if full else "4",
        "-frames:v", str(len(indices)), "-threads", "2", "-progress", "pipe:1",
        "-f", "image2", "img_%09d.jpg",
    ], cwd=folder, line=read)
    script.unlink()
