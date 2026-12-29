from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from .media import AnalysisError, Progress, Runner, Video, ffmpeg_tools, local_path, probe, LOCAL_INPUT
from .runtime import runtime_dir


@dataclass(frozen=True)
class VideoLink:
    platform: str
    url: str


def video_link(value: str) -> VideoLink:
    error = "Introduce el enlace HTTPS de un vídeo de TikTok, YouTube, Instagram o Facebook."
    try:
        url = urlsplit(value.strip())
        host = url.hostname
        valid = url.scheme == "https" and url.port in (None, 443) and not url.username and not url.password
    except ValueError:
        raise AnalysisError(error)
    if not valid:
        raise AnalysisError(error)

    short = host in {"vm.tiktok.com", "vt.tiktok.com"} and re.fullmatch(r"/[A-Za-z0-9_-]+/?", url.path)
    full = host in {"tiktok.com", "www.tiktok.com", "m.tiktok.com"} and re.fullmatch(
        r"/(?:@[^/]+/video/[0-9]+|t/[A-Za-z0-9_-]+)/?", url.path
    )
    if short or full:
        return VideoLink("TikTok", url._replace(fragment="").geturl())

    identifier = ""
    if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if url.path == "/watch":
            identifier = parse_qs(url.query).get("v", [""])[0]
        else:
            match = re.fullmatch(r"/(?:shorts|embed|live)/([\w-]{11})/?", url.path, re.ASCII)
            if match:
                identifier = match[1]
    elif host == "youtu.be":
        identifier = url.path.strip("/")
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier):
        return VideoLink("YouTube", f"https://www.youtube.com/watch?v={identifier}")

    if host in {"instagram.com", "www.instagram.com", "m.instagram.com"} and re.fullmatch(
        r"/(?:(?:reel|reels|p|tv)/[A-Za-z0-9_-]+|share/(?:reel/|p/)?[A-Za-z0-9_-]+)/?", url.path,
    ):
        return VideoLink("Instagram", url._replace(query="", fragment="").geturl())
    if host in {"facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com"}:
        if re.fullmatch(r"/(?:reels?/[0-9]+|share/[rv]/[A-Za-z0-9_-]+|(?:[A-Za-z0-9.]+/)?videos/[0-9]+)/?", url.path):
            return VideoLink("Facebook", url._replace(query="", fragment="").geturl())
        if url.path in {"/watch", "/watch/", "/video.php"}:
            video_id = parse_qs(url.query).get("v", [""])[0]
            if re.fullmatch(r"[0-9]+", video_id):
                return VideoLink("Facebook", f"https://www.facebook.com/watch/?v={video_id}")
    if host == "fb.watch" and re.fullmatch(r"/[A-Za-z0-9_-]+/?", url.path):
        return VideoLink("Facebook", url._replace(query="", fragment="").geturl())
    raise AnalysisError(error)


def download_video(link: VideoLink, destination: Path, runner: Runner, progress: Progress) -> Video:
    root = local_path(destination) / link.platform
    root.mkdir(exist_ok=True)
    root = local_path(root)
    executable = runtime_dir() / "yt-dlp" / "yt-dlp.exe"
    if not executable.is_file():
        raise AnalysisError("Falta el motor de descarga. Reinstala la aplicación.")
    ffmpeg, ffprobe = ffmpeg_tools()
    format_choice = "b[ext=mp4]/b/bv*+ba"
    extra = ["--ffmpeg-location", str(Path(ffmpeg).parent), "--merge-output-format", "mp4/mkv"]
    if link.platform == "YouTube":
        deno = runtime_dir() / "deno" / "deno.exe"
        if not deno.is_file():
            raise AnalysisError("Falta el motor de JavaScript necesario para YouTube. Reinstala la aplicación.")
        extra += ["--js-runtimes", f"deno:{deno}"]
        format_choice = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
    progress(2, f"Conectando con {link.platform}…")
    with tempfile.TemporaryDirectory(dir=root, prefix=".valls-descarga-") as directory:
        staging = Path(directory).resolve()
        downloaded = []

        def line(message: str):
            if message.startswith("VALLS_PROGRESS:"):
                match = re.search(r"([0-9.]+)%", message)
                if match:
                    percent = min(90, 5 + round(float(match[1]) * 0.85))
                    progress(percent, f"Descargando vídeo de {link.platform}…")
            elif message.startswith("VALLS_FILE:"):
                downloaded.append(json.loads(message.removeprefix("VALLS_FILE:")))

        runner.run([
            str(executable), "--ignore-config", "--no-cache-dir", "--no-playlist",
            "--no-plugin-dirs", "--no-cookies", "--socket-timeout", "20",
            "--playlist-items", "1", "--match-filter", "!is_live",
            "--retries", "2", "--extractor-retries", "1", "--no-mtime",
            *extra, "--restrict-filenames", "-f", format_choice,
            "--newline", "--progress", "--progress-template", "download:VALLS_PROGRESS:%(progress._percent_str)s",
            "--print", "after_move:VALLS_FILE:%(filepath)j",
            "--output", f"{link.platform}_%(id)s.%(ext)s", "--", link.url,
        ], cwd=staging, line=line, tree=True)
        if len(downloaded) != 1:
            raise AnalysisError(f"{link.platform} no devolvió un vídeo descargado.")
        file = (staging / downloaded[0]).resolve()
        if file.parent != staging or not file.is_file():
            raise AnalysisError("No se encontró el vídeo descargado.")
        progress(92, "Comprobando el archivo descargado…")
        info = probe(file, ffprobe, runner)
        if file.suffix.lower() != ".mp4":
            progress(94, "Preparando el archivo MP4…")
            file = convert_to_mp4(info, ffmpeg, runner)
            info = probe(file, ffprobe, runner)
        runner.check()
        final = root / file.name
        if final.exists():
            final = root / f"{file.stem}_{uuid4().hex[:8]}{file.suffix}"
        file.rename(final)
        progress(100, "MP4 descargado y listo.")
        return replace(info, path=final)


def convert_to_mp4(video: Video, ffmpeg: str, runner: Runner) -> Path:
    destination = video.path.with_suffix(".mp4")
    args = [
        ffmpeg, "-nostdin", "-v", "error", "-y", *LOCAL_INPUT, "-i", str(video.path),
        "-map", f"0:{video.stream_index}", "-map", "0:a:0?", "-sn", "-dn",
    ]
    try:
        runner.run([*args, "-c", "copy", str(destination)])
    except AnalysisError:
        runner.run([
            *args, "-c:v", "libopenh264", "-b:v", "6M", "-pix_fmt", "yuv420p",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-fps_mode", "passthrough",
            "-c:a", "aac", "-b:a", "192k", str(destination),
        ])
    return destination
