"""Time-aligned evidence shared by the detailed report and the AI handoff."""
from __future__ import annotations

import html
from bisect import bisect_left
from collections import defaultdict

from .analysis import Draft, Frame
from .cards import seconds
from .media import clock
from .report_strings import report


def cell(value: str) -> str:
    return html.escape(" ".join(value.split()), quote=False).replace("|", "&#124;").replace(chr(96), "&#96;")


def summary_for(draft: Draft, entries: list[tuple[Frame, str]], include_audio: bool) -> dict:
    """Do not leak excluded images or audio through a generated description."""
    names = {frame.index: name for frame, name in entries}
    sections = [
        {"scene": item.scene, "start": clock(draft.times[item.indices[0]]),
         "end": clock(draft.times[item.indices[-1]]), "images": [names[i] for i in item.indices],
         "text": item.text}
        for item in draft.summaries if all(i in names for i in item.indices)
    ]
    complete = len(sections) == len(draft.summaries)
    overview = draft.overview if complete and (include_audio or not draft.overview_uses_audio) else ""
    return {"overview": overview, "sections": sections}


def summary_markdown(summary: dict, language: str) -> str:
    if not summary["sections"]:
        return ""
    parts = [f"## {report(language, 'Resumen automático')} · Qwen3-VL-4B",
             report(language, "Interpretación automática. Comprueba los detalles en las imágenes.")]
    if summary["overview"]:
        parts.append(cell(summary["overview"]))
    for section in summary["sections"]:
        span = section["start"]
        if section["end"] != span:
            span += " – " + section["end"]
        images = " · ".join(section["images"])
        parts.append(f"**{report(language, 'Escena')} {section['scene']:04} · {span}**\n\n"
                     f"{cell(section['text'])}\n\n{images}")
    return "\n\n".join(parts)


def timeline(entries: list[tuple[Frame, str]], segments: list[dict], language: str) -> str:
    """Attach each utterance once to the nearest image, keeping its own timestamps."""
    def t(key):
        return report(language, key)

    times = [frame.time for frame, _ in entries]
    spoken = defaultdict(list)
    for segment in segments:
        if not times:
            break
        start = seconds(segment["start"])
        end = seconds(segment["end"])
        position = min(bisect_left(times, start), len(times) - 1)
        if position and abs(times[position - 1] - start) < abs(times[position] - start):
            position -= 1
        if times[position] < start and position + 1 < len(times) and times[position + 1] < end:
            position += 1
        spoken[position].append(f"{segment['start']}–{segment['end']} · {cell(segment['text'])}")

    columns = ["Escena", "Tiempo", "Capturas", "Evidencia"]
    rows = ["| " + " | ".join(t(key) for key in columns) + " |", "| --- | --- | --- | --- |"]
    previous = None
    for i, (frame, name) in enumerate(entries):
        evidence = []
        if frame.visual_note:
            evidence.append(f"**{t('Nota del usuario')}** · {cell(frame.visual_note)}")
        if frame.ocr and frame.ocr != previous:
            uncertain = {line.text for line in frame.text_lines if line.uncertain}
            lines = dict.fromkeys(line + " [?]" if line in uncertain else line for line in frame.ocr.splitlines())
            evidence.append(f"**{t('OCR orientativo')}** · {cell(' · '.join(lines))}")
            previous = frame.ocr
        if i in spoken:
            evidence.append(f"**{t('Audio del vídeo')}** · " + "<br>".join(spoken[i]))
        content = "<br>".join(evidence) or "—"
        rows.append(f"| {frame.scene:04} | {clock(frame.time)} | {cell(name)} | {content} |")
    return "\n".join(rows)


def anchors(entries: list[tuple[Frame, str]], limit: int = 120) -> list[tuple[Frame, str]]:
    """Keep the text guide readable for long videos while retaining every image in the ZIP."""
    if len(entries) <= limit:
        return entries
    indices = {round(i * (len(entries) - 1) / (limit - 1)) for i in range(limit)}
    previous_scene = None
    for i, (frame, _) in enumerate(entries):
        if frame.ocr or frame.visual_note or frame.scene != previous_scene:
            indices.add(i)
        previous_scene = frame.scene
    return [entries[i] for i in sorted(indices)]
