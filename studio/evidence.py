"""Time-aligned evidence shared by the detailed report and the AI handoff."""
from __future__ import annotations

import html
import re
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
    conflicts = {frame.index for frame, _ in entries if frame.model_conflict}
    sections = [
        {"scene": item.scene, "start": clock(draft.times[item.indices[0]]),
         "end": clock(draft.times[item.indices[-1]]), "images": [names[i] for i in item.indices],
         "text": item.text, "uncertain": bool(conflicts.intersection(item.indices))}
        for item in draft.summaries if all(i in names for i in item.indices)
    ]
    complete = len(sections) == len(draft.summaries)
    overview = draft.overview if not conflicts and complete and (include_audio or not draft.overview_uses_audio) else ""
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
        warning = " [?]" if section.get("uncertain") else ""
        parts.append(f"**{report(language, 'Escena')} {section['scene']:04} · {span}**\n\n"
                     f"{cell(section['text'])}{warning}\n\n{images}")
    return "\n\n".join(parts)


def visible_text(frame: Frame, *, web: bool) -> str:
    """Discard recognizable browser chrome in the web brief only."""
    uncertain = {line.text for line in frame.text_lines if line.uncertain or frame.model_conflict}
    toolbar = set()
    if web:
        top = [line.text for line in frame.text_lines if line.box[1] + line.box[3] <= .10]
        # A site header alone is not evidence that the browser toolbar is visible.
        if any(re.fullmatch(r"(?:https?://)?[a-z0-9.-]+[.][a-z]{2,}/[^ ]*", line, re.I) for line in top):
            toolbar.update(top)
    lines = {}
    for raw in frame.ocr.splitlines():
        line = raw.strip()
        if not line or raw in toolbar:
            continue
        lines[line] = line + " [?]" if raw in uncertain else line
    return " · ".join(lines.values())


def timeline(entries: list[tuple[Frame, str]], segments: list[dict], language: str, *,
             sections: list[dict] | None = None, web: bool = False) -> str:
    """Link speech only to a frame inside its interval. Keep gaps on their own rows."""
    def t(key):
        return report(language, key)

    times = [frame.time for frame, _ in entries]
    spoken = defaultdict(list)
    gaps = defaultdict(list)
    for segment in segments:
        start = seconds(segment["start"])
        end = seconds(segment["end"])
        position = bisect_left(times, start)
        span = f"{segment['start']}–{segment['end']}"
        words = cell(segment["text"])
        if position < len(times) and times[position] < end:
            spoken[position].append(f"{span} · {words}")
        else:
            gaps[position].append(f"| — | {span} | — | **{t('Audio del vídeo')}** · {words} |")

    descriptions = defaultdict(list)
    for section in sections or []:
        names = section["images"]
        span = section["start"]
        if section["end"] != span:
            span += " – " + section["end"]
        warning = " [?]" if section.get("uncertain") else ""
        descriptions[(names[0], section["start"])].append(f"**Qwen3-VL-4B · {span}** · {cell(section['text'])}{warning}")

    columns = ["Escena", "Tiempo", "Capturas", "Evidencia"]
    rows = ["| " + " | ".join(t(key) for key in columns) + " |", "| --- | --- | --- | --- |"]
    previous = ""
    for i, (frame, name) in enumerate(entries):
        rows.extend(gaps[i])
        evidence = []
        if frame.visual_note:
            evidence.append(f"**{t('Nota del usuario')}** · {cell(frame.visual_note)}")
        evidence.extend(descriptions.get((name, clock(frame.time)), []))
        text = visible_text(frame, web=web)
        if text and (text != previous or frame.reviewed_text or frame.needs_review):
            source = "Texto revisado" if frame.reviewed_text else "OCR orientativo"
            evidence.append(f"**{t(source)}** · {cell(text)}")
        previous = text
        if i in spoken:
            evidence.append(f"**{t('Audio del vídeo')}** · " + "<br>".join(spoken[i]))
        content = "<br>".join(evidence) or "—"
        rows.append(f"| {frame.scene:04} | {clock(frame.time)} | {cell(name)} | {content} |")
    rows.extend(gaps[len(entries)])
    return "\n".join(rows)


def anchors(entries: list[tuple[Frame, str]], limit: int = 120, *, sections=()) -> list[tuple[Frame, str]]:
    """Keep the text guide readable for long videos while retaining every image in the ZIP."""
    if len(entries) <= limit:
        return entries
    indices = {round(i * (len(entries) - 1) / (limit - 1)) for i in range(limit)}
    starts = {section["start"] for section in sections}
    previous_scene = None
    for i, (frame, _) in enumerate(entries):
        if frame.ocr or frame.visual_note or frame.scene != previous_scene or clock(frame.time) in starts:
            indices.add(i)
        previous_scene = frame.scene
    return [entries[i] for i in sorted(indices)]
