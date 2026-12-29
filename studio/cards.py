from __future__ import annotations

import os
from bisect import bisect_right
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

from .analysis import Draft, Frame
from .report_strings import report
from .media import Progress, Runner, clock


def font(size: int, bold=False, language="es"):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    name = {
        "zh": "msyh.ttc", "ja": "meiryo.ttc", "ko": "malgun.ttf", "hi": "Nirmala.ttf",
    }.get(language, name)
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
    if not path.is_file() and language == "ja":
        path = path.with_name("msyh.ttc")
    return ImageFont.truetype(path, size) if path.is_file() else ImageFont.load_default(size)


def seconds(time: str) -> float:
    hours, minutes, value = time.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(value)


def write_cards(
    destination: Path, draft: Draft, frames: list[Frame], segments: list[dict],
    runner: Runner, progress: Progress, language="es",
) -> dict[int, str]:
    folder = destination / "fichas"
    folder.mkdir()
    audio = sorted(((seconds(item["start"]), seconds(item["end"]), item) for item in segments),
                   key=lambda entry: entry[0])
    starts = [start for start, _, _ in audio]
    body, heading, header = font(28, language=language), font(22, True, language), font(36, True, language)
    width, gutter, line_step = 1464, 34, 36
    line_length = int((width - 2 * gutter) / body.getlength("M"))
    references = {}
    for position, frame in enumerate(frames, 1):
        runner.check()
        sections = [
            ("Descripción revisada", frame.visual_note),
            ("Texto visible · OCR automático", frame.ocr or report(language, "Sin texto legible detectado.")),
        ]
        idx = bisect_right(starts, frame.time) - 1
        if idx >= 0 and frame.time < audio[idx][1]:
            item = audio[idx][2]
            sections.append((f"{report(language, 'Audio transcrito')} · {item['start']} – {item['end']}", item["text"]))
        formatted = []
        for label, value in sections:
            if value:
                lines = [part for row in value.splitlines() for part in wrap(row, width=line_length)]
                if len(lines) > 14:
                    lines = lines[:14] + [report(language, "Fragmento abreviado. Consulta analysis.json para ver el texto completo.")]
                formatted.append((report(language, label), lines))
        with Image.open(draft.image(frame, full=draft.options.full)) as source:
            source.thumbnail((width - 2 * gutter, 1700), Image.Resampling.LANCZOS)
            # Keep the pixels separable from the captions so the screenshot remains readable.
            picture = source.convert("RGB")
        top = 91
        text_height = sum(41 + line_step * len(lines) + 20 for _, lines in formatted)
        image = Image.new("RGB", (width, top + picture.height + 44 + text_height), "#172222")
        draw = ImageDraw.Draw(image)
        draw.text((gutter, 22), f"{report(language, 'Escena')} {frame.scene:04}    {clock(frame.time)}",
                  font=header, fill="#e9f8f0")
        draw.text((width - gutter, 33), f"{position:03} / {len(frames):03}", font=heading,
                  anchor="ra", fill="#9fe4c8")
        image.paste(picture, ((width - picture.width) // 2, top))
        y = top + picture.height + 26
        for label, lines in formatted:
            draw.text((gutter, y), label, font=heading, fill="#9fe4c8")
            y += 38
            for line in lines:
                draw.text((gutter, y), line, font=body, fill="#f0f6f3")
                y += line_step
            y += 23
        name = f"{position:03}_{frame.filename}"
        image.save(folder / name, quality=91, optimize=True)
        references[frame.index] = f"fichas/{name}"
        progress(48 + round(12 * position / len(frames)), f"Generando fichas · {position} de {len(frames)}")
    return references
