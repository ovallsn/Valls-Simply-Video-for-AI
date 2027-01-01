from __future__ import annotations

import math
import json
import sys
import re
import shutil
import tempfile
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field, replace
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat

try:
    import tesserocr
except (ImportError, OSError):
    tesserocr = None

from .media import (
    AnalysisError, Progress, Runner, Video, clock, extract, ffmpeg_input, local_path, scan,
)
from .runtime import tessdata, whisper_files, install_dir
from .ocr_detect import choose_language


@dataclass(frozen=True)
class Options:
    mode: str = "quick"
    interval: float = 1.0
    long_interval: float = 15.0
    ending: bool = False
    full: bool = False
    ocr: bool = True
    transcript: bool = True
    ocr_language: str = "auto"
    audio_language: str = "auto"
    web_crop: int = 0
    skip_blank: bool = True
    visual: bool = False
    max_edge: int = 0
    sample_count: int = 0
    zip_limit: int = 20
    visual_count: int = 4
    visual_area: str = "auto"
    visual_prompt: str = ""
    automatic_summary: bool = False
    summary_language: str = "es"

    @property
    def edge_limit(self) -> int:
        return self.max_edge or (1920 if self.mode == "web" else 1280)


MODES = {"quick": "Rápido", "web": "Diseño web", "fixed": "Intervalo fijo", "all": "Todos los fotogramas"}
ROLES = {"start": "Inicio", "mid": "Centro", "end": "Final", "interval": "Intervalo",
         "frame": "Fotograma", "extra": "Añadido"}
ROLES["screen"] = "Pantalla"


@dataclass(frozen=True)
class Scene:
    number: int
    start: float
    end: float
    first: int
    stop: int


@dataclass(frozen=True)
class TextLine:
    text: str
    box: tuple[float, float, float, float]
    confidence: float
    uncertain: bool = False


@dataclass
class Frame:
    index: int
    scene: int
    time: float
    role: str
    ocr: str = ""
    text_lines: list[TextLine] = field(default_factory=list)
    visual_note: str = ""
    ocr_checked: bool = False
    visual_suggestion: str = ""
    reviewed_text: bool = False
    model_conflict: str = ""

    @property
    def needs_review(self) -> bool:
        return bool(self.model_conflict or any(line.uncertain for line in self.text_lines))

    def correct_text(self, text: str):
        self.ocr = text.strip()
        self.reviewed_text = True
        self.text_lines = [replace(line, uncertain=False) for line in self.text_lines
                           if line.text in self.ocr.splitlines()]

    @property
    def filename(self) -> str:
        stamp = clock(self.time).replace(":", "-")
        return f"scene_{self.scene:04}_{self.role}_{stamp}_f{self.index + 1:07}.jpg"


@dataclass(frozen=True)
class SceneSummary:
    scene: int
    indices: tuple[int, ...]
    text: str


@dataclass
class Draft:
    folder: Path
    video: Video
    options: Options
    times: list[float]
    scenes: list[Scene]
    frames: list[Frame] = field(default_factory=list)
    ocr_status: str = "Desactivado"
    detected_language: str | None = None
    ocr_model: str | None = None
    transcript_status: str = "Desactivada"
    removed_similar: int = 0
    removed_blank: int = 0
    excluded_frames: set[int] = field(default_factory=set)
    storyboard_extra: set[int] = field(default_factory=set)
    pinned_frames: set[int] = field(default_factory=set)
    zip_selection: set[int] | None = None
    visual_attempts: int = 0
    visual_backend: str = ""
    ocr_backend: str = "CPU"
    audio_backend: str = "CPU"
    summaries: list[SceneSummary] = field(default_factory=list)
    overview: str = ""
    overview_uses_audio: bool = False
    summary_error: str = ""
    changes: list[tuple[int, int]] = field(default_factory=list)
    saved_indices: frozenset[int] | None = None

    def image(self, frame: Frame, full=False) -> Path:
        return self.folder / ("frames_full" if full else "frames") / frame.filename


def estimate_bytes(video: Video, count: int, full: bool, edge: int = 1280) -> int:
    width, height = video.display_size
    optimized_pixels = width * height * min(1, edge / max(width, height)) ** 2
    return int(count * (18_000 + optimized_pixels * 0.28 + (width * height * 0.5 if full else 0)))


def require_space(folder: Path, size: int):
    if shutil.disk_usage(folder).free < size:
        raise AnalysisError("Espacio insuficiente en la carpeta de salida. Libera espacio o elige otra unidad.")


def nearest(times: list[float], time: float, start: int, stop: int) -> int:
    index = bisect_left(times, time, start, stop)
    if index == stop or (index > start and time - times[index - 1] <= times[index] - time):
        return index - 1
    return index


def candidates(draft: Draft) -> list[Frame]:
    times, options = draft.times, draft.options
    selected: dict[int, Frame] = {}

    def add(index: int, scene: Scene, role: str):
        selected.setdefault(index, Frame(index, scene.number, times[index], role))

    if options.mode == "quick":
        for scene in draft.scenes:
            add(scene.first, scene, "start")
            add(nearest(times, (scene.start + scene.end) / 2, scene.first, scene.stop), scene, "mid")
            if options.ending:
                add(scene.stop - 1, scene, "end")
            step = options.long_interval
            for k in range(1, math.ceil((scene.end - scene.start) / step)):
                add(nearest(times, scene.start + k * step, scene.first, scene.stop), scene, "interval")
    else:
        if options.mode == "all":
            indices = range(len(times))
        elif options.mode == "fixed" and options.sample_count:
            count = min(options.sample_count, len(times))
            indices = []
            for i in range(count):
                # Sample the original timestamps and reserve one distinct frame per remaining slot.
                start = indices[-1] + 1 if indices else 0
                stop = len(times) - count + i + 1
                target = times[0] + (times[-1] - times[0]) * i / max(1, count - 1)
                indices.append(nearest(times, target, start, stop))
        else:
            first = max(0, math.ceil(times[0] / options.interval))
            last = math.ceil(draft.video.duration / options.interval)
            # Take the first real frame on or after each grid time. Jump over gaps.
            sampled = [0]
            tick = first
            while tick < last:
                index = bisect_left(times, tick * options.interval, sampled[-1])
                if index == len(times):
                    break
                if index > sampled[-1]:
                    sampled.append(index)
                tick = max(tick + 1, math.floor(times[index] / options.interval) + 1)
            indices = sampled
        scenes = iter(draft.scenes)
        scene = next(scenes)
        for index in indices:
            while index >= scene.stop:
                scene = next(scenes)
            add(index, scene, "frame" if options.mode == "all" else "interval")
        if options.mode == "web":
            # Include one settled image just after each detected cut as well as the regular grid.
            for scene in draft.scenes:
                time = min(scene.start + 0.4, (scene.start + scene.end) / 2)
                index = nearest(times, time, scene.first, scene.stop)
                add(index, scene, "screen")
    if options.automatic_summary and options.mode == "fixed" and not options.sample_count:
        # A regular time grid can miss an entire short shot between two ticks.
        covered = {frame.scene for frame in selected.values()}
        for scene in draft.scenes:
            if scene.number not in covered:
                index = nearest(times, (scene.start + scene.end) / 2, scene.first, scene.stop)
                add(index, scene, "screen")
    for before, after in draft.changes:
        scene = draft.scenes[bisect_right(draft.scenes, before, key=lambda item: item.first) - 1]
        add(before, scene, "screen")
        add(after, scene, "screen")
    return sorted(selected.values(), key=lambda item: item.index)


def storyboard_frames(draft: Draft) -> list[Frame]:
    included = [frame for frame in draft.frames if frame.index not in draft.excluded_frames]
    if draft.options.mode != "all":
        return included
    chosen = {scene.first for scene in draft.scenes}
    chosen.update(nearest(draft.times, (scene.start + scene.end) / 2, scene.first, scene.stop)
                  for scene in draft.scenes)
    for step in range(1, math.ceil(draft.video.duration / draft.options.long_interval)):
        chosen.add(nearest(draft.times, step * draft.options.long_interval, 0, len(draft.times)))
    chosen.update(draft.storyboard_extra)
    chosen.update(draft.pinned_frames)
    return [frame for frame in included if frame.index in chosen or frame.role == "extra"] or included[:1]


def blank_screen(image: Image.Image, header_already_removed: bool) -> bool:
    # Ignore browser chrome and the outer edges. A cursor alone is not a page.
    width, height = image.size
    start = 0.03 if header_already_removed else 0.14
    area = image.crop((round(width * .025), round(height * start),
                       max(1, round(width * .975)), max(1, round(height * .97))))
    sample = area.convert("RGB").resize((240, 135), Image.Resampling.BOX)
    color = tuple(ImageStat.Stat(sample).median)
    if max(color) - min(color) > 45:
        return False
    difference = ImageChops.difference(sample, Image.new("RGB", sample.size, color))
    red, green, blue = difference.split()
    mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda value: 255 if value > 17 else 0)
    bounds = mask.getbbox()
    if not bounds:
        return True
    left, top, right, bottom = bounds
    return mask.histogram()[255] < 165 and right - left <= 24 and bottom - top <= 18


def save_frames(
    draft: Draft, frames: list[Frame], ffmpeg: str, runner: Runner, progress: Progress, *, adding=False,
) -> list[Frame]:
    target = draft.folder / "frames"
    target.mkdir(exist_ok=True)
    if draft.options.full:
        (draft.folder / "frames_full").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=draft.folder, prefix="decode-") as working:
        queue = Path(working) / "images"
        native_ocr = (draft.options.ocr and not draft.options.full and draft.options.mode != "all"
                      and max(draft.video.display_size) > draft.options.edge_limit)
        extract(queue, draft.video, ffmpeg, runner, progress, [frame.index for frame in frames],
                draft.options.full or native_ocr, all_frames=draft.options.mode == "all" and not adding,
                edge_limit=draft.options.edge_limit,
                crop_top=draft.options.web_crop if draft.options.mode == "web" else 0)
        if sum(1 for _ in queue.glob("img_*.jpg")) != len(frames):
            raise AnalysisError("El número de imágenes extraídas no coincide con el índice del vídeo.")
        accepted = []
        fingerprints = []
        current_scene = 0
        previous_screen = None
        changes = {index for pair in draft.changes for index in pair}
        blanks = set()
        if draft.options.skip_blank and draft.options.mode in {"quick", "web"} and not adding:
            for position in range(1, len(frames) + 1):
                runner.check()
                with Image.open(queue / f"img_{position:09}.jpg") as image:
                    if blank_screen(image, draft.options.mode == "web" and draft.options.web_crop >= 8):
                        blanks.add(position)
            if len(blanks) == len(frames):
                # Very sparse or intentionally flat sources still get one representative capture.
                blanks.discard(1)
        for position, frame in enumerate(frames, 1):
            runner.check()
            if position in blanks:
                draft.removed_blank += 1
                continue
            source = queue / f"img_{position:09}.jpg"
            if frame.scene != current_scene:
                current_scene, fingerprints = frame.scene, []
            if draft.options.mode == "web" and not adding:
                with Image.open(source) as image:
                    screen = image.convert("RGB").resize((160, 90), Image.Resampling.BOX)
                if previous_screen is not None:
                    changed = ImageChops.difference(screen, previous_screen).convert("L").histogram()
                    if frame.index not in changes and sum(changed[9:]) <= 28:
                        draft.removed_similar += 1
                        continue
                previous_screen = screen
            elif draft.options.mode == "quick" and frame.role == "interval" and not adding:
                with Image.open(source) as image:
                    fingerprint = image.convert("RGB").resize((32, 32), Image.Resampling.BOX).tobytes()
                if any(sum(abs(a - b) for a, b in zip(fingerprint, previous)) <= 3 * len(fingerprint)
                       for previous in fingerprints[-3:]):
                    draft.removed_similar += 1
                    continue
                fingerprints.append(fingerprint)
            elif draft.options.mode == "quick" and not adding:
                with Image.open(source) as image:
                    fingerprints.append(image.convert("RGB").resize((32, 32), Image.Resampling.BOX).tobytes())
            if draft.options.full or native_ocr:
                with Image.open(source) as image:
                    image.thumbnail((draft.options.edge_limit,) * 2, Image.Resampling.LANCZOS)
                    image.convert("RGB").save(draft.image(frame), "JPEG", quality=85, optimize=True)
                if native_ocr:
                    (draft.folder / "ocr_source").mkdir(exist_ok=True)
                    source.replace(draft.folder / "ocr_source" / frame.filename)
                else:
                    source.replace(draft.image(frame, full=True))
            else:
                source.replace(draft.image(frame))
            accepted.append(frame)
            if position % 64 == 0:
                progress(79, f"Preparando imágenes para la revisión · {position:,} de {len(frames):,}")
                require_space(draft.folder, 8 * 1024**2)
        return accepted


def read_text(engine, sample: Image.Image, page_mode) -> tuple[str, list[TextLine]]:
    engine.SetPageSegMode(page_mode)
    engine.SetImage(sample)
    raw = engine.GetUTF8Text().strip()
    result = engine.GetIterator()
    lines = []
    if raw and result:
        level = tesserocr.RIL.TEXTLINE
        for line in tesserocr.iterate_level(result, level):
            value = (line.GetUTF8Text(level) or "").strip()
            bounds = line.BoundingBox(level)
            if value and bounds:
                x1, y1, x2, y2 = bounds
                box = (x1 / sample.width, y1 / sample.height,
                       (x2 - x1) / sample.width, (y2 - y1) / sample.height)
                lines.append(TextLine(value, box, line.Confidence(level)))
    return raw, lines


def overlaps(one: TextLine, other: TextLine) -> bool:
    x, y, w, h = one.box
    a, b, c, d = other.box
    intersection = max(0, min(x + w, a + c) - max(x, a)) * max(0, min(y + h, b + d) - max(y, b))
    return intersection > 0.65 * min(w * h, c * d)


def filtered_text(engine, image: Image.Image) -> list[TextLine]:
    # The native image tends to retain cursive shapes. Contrast at a higher scale helps UI labels.
    _, sparse = read_text(engine, image, tesserocr.PSM.SPARSE_TEXT)
    contrast = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=0.5)
    if max(image.size) < 1800:
        factor = min(2, 2160 / max(image.size))
        contrast = contrast.resize((round(image.width * factor), round(image.height * factor)),
                                   Image.Resampling.LANCZOS)
    _, structured = read_text(engine, contrast, tesserocr.PSM.AUTO)
    if contrast.size != image.size:
        _, enlarged = read_text(engine, contrast, tesserocr.PSM.SPARSE_TEXT)
        sparse.extend(enlarged)
    selected: list[TextLine] = []
    for line in sorted([*structured, *sparse], key=lambda value: -value.confidence):
        count = sum(char.isalnum() for char in line.text)
        if line.confidence < 68 or not count:
            continue
        if count < 3 and (line.confidence < 88 or (count == 1 and line.text.isascii())):
            continue
        if len(re.findall(r"[^\w\s]", line.text)) > count:
            continue
        if count == 2 and line.text.isascii() and line.text.isalpha() and line.text.islower():
            continue
        if not any(overlaps(line, previous) for previous in selected):
            selected.append(line)
    return sorted(selected, key=lambda value: (value.box[1], value.box[0]))


def refine_numbers(engine, image: Image.Image, lines: list[TextLine]) -> list[TextLine]:
    """Re-read dense numeric regions instead of magnifying the entire frame."""
    if not any(any(c.isdigit() for c in line.text) and line.box[3] < .035 for line in lines):
        return lines
    width, height = image.size
    tiles = set()
    for line in lines:
        if not any(c.isdigit() for c in line.text) or line.box[3] >= .035:
            continue
        x, y, w, h = line.box
        tiles.add((min(1, int(2 * (x + w / 2))), min(1, int(2 * (y + h / 2)))))
    for column, row in sorted(tiles):
        left, top = column * width // 2, row * height // 2
        crop = image.crop((left, top, (column + 1) * width // 2, (row + 1) * height // 2))
        gray = ImageOps.autocontrast(ImageOps.grayscale(crop))
        scale = min(2, 1920 / max(gray.size))
        gray = gray.resize(tuple(round(d * scale) for d in gray.size), Image.Resampling.LANCZOS)
        _, readings = read_text(engine, gray, tesserocr.PSM.SPARSE_TEXT)
        for reading in readings:
            if reading.confidence < 82 or not re.search(r"\d{2,}", reading.text):
                continue
            x, y, w, h = reading.box
            candidate = TextLine(reading.text, ((left + x * crop.width) / width, (top + y * crop.height) / height,
                                                w * crop.width / width, h * crop.height / height), reading.confidence)
            matching = [line for line in lines if overlaps(candidate, line)]
            if matching and max(line.confidence for line in matching) > candidate.confidence:
                continue
            lines = [line for line in lines if line not in matching]
            lines.append(candidate)
    return sorted(lines, key=lambda line: (line.box[1], line.box[0]))


def flag_disagreements(frames: list[Frame]):
    """Flag conflicting readings only in the same position on nearby, matching screens."""
    for left, right in zip(frames, frames[1:]):
        if left.scene != right.scene or right.time - left.time > 2:
            continue
        for i, first in enumerate(left.text_lines):
            number = re.search(r"\d+[,.]\d+", first.text)
            if not number:
                continue
            for j, second in enumerate(right.text_lines):
                other = re.search(r"\d+[,.]\d+", second.text)
                if other and overlaps(first, second) and number.group() != other.group():
                    left.text_lines[i] = replace(first, uncertain=True)
                    right.text_lines[j] = replace(second, uncertain=True)


def verify_readings(draft: Draft, frames: list[Frame], engine, runner: Runner):
    """Compare enlarged crops only while the same content stays in the same position."""
    flag_disagreements(frames)
    for position, frame in enumerate(frames):
        runner.check()
        if frame.reviewed_text:
            continue
        candidates = [i for i, line in enumerate(frame.text_lines)
                      if line.uncertain or line.confidence < 78 or any(c.isdigit() for c in line.text)]
        if not candidates:
            continue
        neighbors = [other for other in frames[max(0, position - 1):position + 2]
                     if other.scene == frame.scene and abs(frame.time - other.time) <= 2]
        for i in candidates:
            runner.check()
            line = frame.text_lines[i]
            x, y, w, h = line.box
            if min(w, h) <= 0:
                continue
            votes = []
            reference = None
            for other in [frame, *[f for f in neighbors if f is not frame]]:
                with Image.open(draft.image(other, full=draft.options.full)) as image:
                    width, height = image.size
                    box = (max(0, round((x - .1 * h) * width)), max(0, round((y - .18 * h) * height)),
                           min(width, round((x + w + .1 * h) * width)), min(height, round((y + 1.18 * h) * height)))
                    crop = image.crop(box).convert("L")
                if not min(crop.size):
                    continue
                sample = crop.resize((96, 32), Image.Resampling.BOX)
                if reference is None:
                    reference = sample
                elif ImageStat.Stat(ImageChops.difference(reference, sample)).mean[0] > 6:
                    continue
                factor = min(4, 1400 / crop.width, 72 / crop.height)
                crop = ImageOps.autocontrast(crop.resize(tuple(max(1, round(d * factor)) for d in crop.size),
                                                         Image.Resampling.LANCZOS))
                crop = ImageOps.expand(crop, 10, fill=ImageStat.Stat(crop).median[0])
                _, readings = read_text(engine, crop, tesserocr.PSM.SINGLE_LINE)
                if readings and readings[0].confidence >= 75:
                    votes.append(readings[0])
            confirmed = [v for v in votes if v.text.casefold() == line.text.casefold()]
            if confirmed and len(confirmed) == len(votes):
                frame.text_lines[i] = replace(line, uncertain=False)
            elif len(votes) > 1 and len({v.text.casefold() for v in votes}) == 1 and line.confidence < 88:
                frame.text_lines[i] = replace(line, text=votes[0].text, confidence=min(v.confidence for v in votes),
                                              uncertain=False)
            elif votes or line.confidence < 78 or line.uncertain:
                frame.text_lines[i] = replace(line, uncertain=True)
        frame.ocr = "\n".join(line.text for line in frame.text_lines)


def model_disagreements(draft: Draft):
    """Compare literal claims only, never infer a conflict from a paraphrase."""
    by_index = {frame.index: frame for frame in draft.frames}
    for section in draft.summaries:
        frames = [by_index[i] for i in section.indices if i in by_index]
        text = " ".join(f.ocr for f in frames).casefold()
        for frame in frames:
            if frame.reviewed_text:
                continue
            for line in frame.text_lines:
                numbers = re.findall(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)", line.text)
                claims = re.findall(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)", section.text)
                if len(numbers) == len(claims) == 1 and claims[0] not in text and numbers != claims:
                    frame.model_conflict = section.text
                    break
                labels = re.findall(r'["“«]([^"”»]+)["”»]', section.text)
                if (len(labels) == 1 and labels[0].casefold() not in text and
                        len(frame.text_lines) == 1 and line.text.isalpha() and labels[0].isalpha()):
                    frame.model_conflict = section.text
                    break


def accelerated_text(draft: Draft, frames: list[Frame], runner: Runner) -> bool:
    models = tessdata().parent / "gpu"
    if not models.is_dir() or len(frames) < 8:
        return False
    images = []
    for frame in frames:
        native = draft.folder / "ocr_source" / frame.filename
        images.append(native if native.is_file() else draft.image(frame, full=draft.options.full))
    command = [sys.executable]
    if not getattr(sys, "frozen", False):
        command.append(str(install_dir() / "run.py"))
    with tempfile.TemporaryDirectory(dir=draft.folder, prefix="ocr-") as tmp:
        request = Path(tmp) / "batch.json"
        request.write_text(json.dumps({"models": str(models), "images": list(map(str, images))}), "utf8")
        try:
            runner.run([*command, "--ocr-worker", str(request)], timeout=25 + len(frames) * 1.5)
            response = json.loads(request.with_suffix(".out").read_text("utf8"))
            if len(response) != len(frames):
                return False
            batches = [[TextLine(line["text"], tuple(line["box"]), line["confidence"]) for line in batch]
                       for batch in response]
        except (OSError, AnalysisError, ValueError, TypeError, KeyError):
            return False
    for frame, lines in zip(frames, batches):
        frame.text_lines = lines
        frame.ocr = "\n".join(line.text for line in lines)
        frame.ocr_checked = True
        (draft.folder / "ocr_source" / frame.filename).unlink(missing_ok=True)
    draft.ocr_backend = "GPU · DirectML"
    return True


def recognize(draft: Draft, frames: list[Frame], runner: Runner, progress: Progress):
    if not draft.options.ocr:
        return
    try:
        data = tessdata()
        if tesserocr is None:
            draft.ocr_status = "No se pudo iniciar el motor de OCR de la aplicación"
            return
        model = draft.ocr_model or draft.options.ocr_language
        if model == "auto":
            progress(79, "Detectando idioma del texto…")
            paths = [draft.image(frame, full=draft.options.full) for frame in frames]
            model, draft.detected_language = choose_language(paths, runner, tesserocr)
        if not all((data / (language + ".traineddata")).is_file()
                   for language in model.split("+")):
            draft.ocr_status = "Faltan los datos de OCR incluidos en la aplicación"
            return
        draft.ocr_model = model
        accelerated = model == "eng" and accelerated_text(draft, frames, runner)
        with tesserocr.PyTessBaseAPI(
            path=str(data), lang=model, psm=tesserocr.PSM.SPARSE_TEXT,
        ) as engine:
            pending = [] if accelerated else frames
            for i, frame in enumerate(pending, 1):
                runner.check()
                progress(80 + int(10 * i / len(frames)), f"Leyendo texto visible · {i:,} de {len(frames):,}")
                source = draft.folder / "ocr_source" / frame.filename
                with Image.open(source if source.is_file() else draft.image(frame, full=draft.options.full)) as image:
                    lines = filtered_text(engine, image)
                    frame.text_lines = refine_numbers(engine, image, lines)
                    frame.ocr = "\n".join(line.text for line in frame.text_lines)
                    frame.ocr_checked = True
                source.unlink(missing_ok=True)
            verify_readings(draft, frames, engine, runner)
        draft.ocr_status = "Completado"
    except (ImportError, OSError, RuntimeError) as error:
        draft.ocr_status = f"OCR incompleto. {str(error)[:450]}"


SRT_TIME = re.compile(r"(\d+:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d+:\d{2}:\d{2}[,.]\d{3})")


def parse_srt(text: str) -> list[dict]:
    segments = []
    for block in re.split(r"\n\s*\n", text.strip()):
        match = SRT_TIME.search(block)
        if match:
            words = block[match.end():].strip()
            segments.append({"start": match[1].replace(",", "."), "end": match[2].replace(",", "."), "text": words})
    return segments


def transcribe(draft: Draft, ffmpeg: str, runner: Runner, progress: Progress):
    if not draft.video.audio:
        draft.transcript_status = "El vídeo no tiene audio"
        return
    if not draft.options.transcript:
        return
    try:
        executable, model = whisper_files()
        if not executable.is_file() or not model.is_file():
            draft.transcript_status = "Faltan archivos de transcripción incluidos en la aplicación"
            return
        progress(91, "Preparando la pista de audio local…")
        require_space(draft.folder, int(draft.video.duration * 32000) + 1024**2)
        with tempfile.TemporaryDirectory(dir=draft.folder, prefix="audio-") as working:
            cwd = Path(working)
            runner.run([
                *ffmpeg_input(ffmpeg, draft.video), "-map", "0:a:0", "-vn",
                "-af", "aresample=16000:async=1:first_pts=0", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le", "-rf64", "auto", "audio.wav",
            ], cwd=cwd)
            progress(94, "Transcribiendo audio en el equipo…")
            args = ["-m", str(model), "-f", "audio.wav", "-l", draft.options.audio_language,
                    "-osrt", "-of", "transcript", "-np"]
            cuda = executable.parent.parent / "cuda" / executable.name
            if not cuda.is_file() and install_dir().parent.parent.name == "dist":
                cuda = install_dir().parent.parent.parent / ".vendor" / "runtime" / "whisper" / "cuda" / executable.name
            if cuda.is_file():
                try:
                    runner.run([str(cuda), *args], cwd=cwd, timeout=60 + draft.video.duration * 2)
                    if (cwd / "transcript.srt").is_file():
                        draft.audio_backend = "GPU · CUDA"
                except (AnalysisError, OSError):
                    runner.check()
            if draft.audio_backend == "CPU":
                runner.run([str(executable), *args, "-ng"], cwd=cwd, line=lambda _: runner.check())
            captions = (cwd / "transcript.srt").read_text(encoding="utf-8-sig", errors="replace")
        segments = parse_srt(captions)
        path = draft.folder / "transcript"
        path.mkdir()
        (path / "transcript.srt").write_text(captions, encoding="utf-8")
        readable = "\n".join(f"[{s['start']} – {s['end']}] {s['text']}" for s in segments)
        (path / "transcript.txt").write_text(readable + "\n", encoding="utf-8")
        draft.transcript_status = "Completada" if segments else "Completada sin segmentos de voz"
    except (AnalysisError, OSError) as error:
        draft.transcript_status = f"Transcripción incompleta. {str(error)[:450]}"


def analyze(
    video: Video, options: Options, output: Path, ffmpeg: str, runner: Runner, progress: Progress,
) -> Draft:
    output = local_path(output)
    folder = Path(tempfile.mkdtemp(prefix=".valls-borrador-", dir=output))
    try:
        progress(3, "Detectando cortes y leyendo tiempos…")
        changes = []
        detect = options.mode != "all" and not options.sample_count
        times, cuts = scan(video, ffmpeg, runner, progress, changes=changes if detect else None)
        ends = [*cuts[1:], len(times)]
        scenes = [
            Scene(i, times[first], times[stop] if stop < len(times) else max(video.duration, times[-1]),
                  first, stop)
            for i, (first, stop) in enumerate(zip(cuts, ends), 1)
        ]
        draft = Draft(folder, video, options, times, scenes, changes=changes)
        if len(changes) > max(4, options.zip_limit // 2):
            # Bound expensive OCR and full-size extraction on long animated screens.
            count = max(4, options.zip_limit // 2)
            draft.changes = [changes[round(i * (len(changes) - 1) / (count - 1))] for i in range(count)]
        frames = candidates(draft)
        native = options.ocr and options.mode != "all" and max(video.display_size) > options.edge_limit
        require_space(output, estimate_bytes(video, len(frames), options.full or native, options.edge_limit))
        draft.frames = save_frames(draft, frames, ffmpeg, runner, progress)
        samples = storyboard_frames(draft)
        if options.mode == "all" and options.ocr:
            # Keep every image, but bound expensive OCR to the storyboard and a time grid.
            indices = {frame.index for frame in samples}
            for tick in range(math.ceil(video.duration / options.interval)):
                runner.check()
                indices.add(nearest(times, tick * options.interval, 0, len(times)))
            samples = [frame for frame in draft.frames if frame.index in indices]
        recognize(draft, samples, runner, progress)
        if options.visual and not options.automatic_summary:
            from .vision import describe
            describe(draft, runner, progress)
        transcribe(draft, ffmpeg, runner, progress)
        if options.automatic_summary:
            from .vision_summary import summarize
            summarize(draft, runner, progress)
            model_disagreements(draft)
        runner.check()
        return draft
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def add_frame(draft: Draft, seconds: float, ffmpeg: str, runner: Runner, progress: Progress) -> Frame:
    index = nearest(draft.times, seconds, 0, len(draft.times))
    position = bisect_left(draft.frames, index, key=lambda frame: frame.index)
    if position < len(draft.frames) and draft.frames[position].index == index:
        existing = draft.frames[position]
        if draft.options.mode == "all" and index not in draft.storyboard_extra:
            if not existing.ocr_checked:
                recognize(draft, [existing], runner, progress)
            runner.check()
            draft.storyboard_extra.add(index)
        return existing
    scene_index = bisect_right(draft.scenes, index, key=lambda scene: scene.first) - 1
    frame = Frame(index, scene_index + 1, draft.times[index], "extra")
    try:
        save_frames(draft, [frame], ffmpeg, runner, progress, adding=True)
        recognize(draft, [frame], runner, progress)
        runner.check()
    except BaseException:
        draft.image(frame).unlink(missing_ok=True)
        if draft.options.full:
            draft.image(frame, full=True).unlink(missing_ok=True)
        raise
    draft.frames.insert(position, frame)
    return frame
