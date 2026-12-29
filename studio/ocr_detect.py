"""Identify the dominant language of readable text with local, bounded probes."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from langdetect import DetectorFactory, LangDetectException, detect_langs
from PIL import Image, ImageStat

from .language_options import DEFAULT_OCR
from .media import Runner
from .runtime import tessdata

DetectorFactory.seed = 0

LANGUAGE_CODES = {
    "es": "spa", "fr": "fra", "en": "eng", "pt": "por", "it": "ita",
    "de": "deu", "ca": "cat", "nl": "nld", "pl": "pol", "tr": "tur",
    "ru": "rus", "uk": "ukr", "ar": "ara", "hi": "hin", "bn": "ben",
    "ja": "jpn", "ko": "kor", "zh-cn": "chi_sim", "zh-tw": "chi_tra",
    "id": "ind", "vi": "vie", "th": "tha",
}
SCRIPTS = {
    "rus": r"[А-Яа-яЁёІіЇїЄєҐґ]", "ara": r"[\u0600-\u06ff]",
    "hin": r"[\u0900-\u097f]", "ben": r"[\u0980-\u09ff]",
    "tha": r"[\u0e00-\u0e7f]", "kor": r"[\uac00-\ud7a3]",
    "jpn": r"[\u3040-\u30ff]", "chi_sim": r"[\u4e00-\u9fff]",
}


def identify(text: str) -> str | None:
    clean = re.sub(r"https?://\S+|www\.\S+|\S+@\S+", " ", text)
    if sum(c.isalpha() for c in clean) < 10 or len(re.findall(r"[^\W\d_]+", clean)) < 3:
        return None
    try:
        best = detect_langs(clean[:2000])[0]
    except LangDetectException:
        return None
    return LANGUAGE_CODES.get(best.lang) if best.prob >= 0.8 else None


def choose_language(paths: list[Path], runner: Runner, engine) -> tuple[str, str | None]:
    """The returned pair is the OCR configuration and the inferred language, if any."""
    if not paths:
        return DEFAULT_OCR, None
    samples = []
    for index in sorted({round((len(paths) - 1) * fraction) for fraction in (0, .05, .18, .4, .52, .75, .9, 1)}):
        runner.check()
        with Image.open(paths[index]) as image:
            sample = image.convert("L")
            factor = min(2, 1920 / max(sample.size))
            sample = sample.resize(tuple(round(d * factor) for d in sample.size), Image.Resampling.LANCZOS)
            if ImageStat.Stat(sample).stddev[0] > 4:
                samples.append(sample)
    if not samples:
        return DEFAULT_OCR, None

    def probe(code):
        readings = []
        with engine.PyTessBaseAPI(path=str(tessdata()), lang=code, psm=engine.PSM.SPARSE_TEXT) as api:
            for sample in samples:
                runner.check()
                api.SetImage(sample)
                api.GetUTF8Text()
                iterator = api.GetIterator()
                words = []
                if iterator:
                    for word in engine.iterate_level(iterator, engine.RIL.WORD):
                        value = (word.GetUTF8Text(engine.RIL.WORD) or "").strip()
                        if word.Confidence(engine.RIL.WORD) >= 70 and any(c.isalpha() for c in value):
                            words.append(value)
                readings.append((" ".join(words), api.MeanTextConf()))
        return readings

    latin = probe(DEFAULT_OCR)
    text = "\n".join(raw for raw, _ in latin)
    # Confidence varies between OCR models. Require readable words across the video.
    words = re.findall(r"[A-Za-zÀ-öø-ÿ]{3,}", text)
    votes = Counter(code for raw, _ in latin if (code := identify(raw)) and code not in SCRIPTS)
    guess = identify(text)
    best = max(confidence for _, confidence in latin)
    if votes:
        code, count = votes.most_common(1)[0]
        if count >= 2:
            return code, code
    if guess and guess not in SCRIPTS and (len(words) >= 5 or best >= 75):
        return guess, guess
    if len(set(words)) >= 8 or (best >= 80 and sum(c.isalpha() for c in text) >= 5):
        return DEFAULT_OCR, None

    # A Latin recognizer cannot reliably read other alphabets. Compare a bounded
    # set of script probes on the same samples, excluding isolated glyphs.
    votes = Counter()
    for code, pattern in SCRIPTS.items():
        runner.check()
        if not (tessdata() / f"{code}.traineddata").is_file():
            continue
        for reading, confidence in probe(code):
            count = len(re.findall(pattern, reading))
            # A stream of isolated glyphs is a common false positive on Latin screens.
            if code == "tha" and not re.search(r"[ก-ฮ][ก-ฮะ-ูเ-์]{3,}", reading):
                continue
            if count >= 4 and confidence >= 62:
                candidate = identify(reading)
                selected = code
                if code == "rus" and candidate == "ukr":
                    selected = "ukr"
                if code == "chi_sim" and candidate == "chi_tra":
                    selected = "chi_tra"
                votes[selected] += confidence * min(1, count / 10)
    if votes and votes.most_common(1)[0][1] >= 60:
        code = votes.most_common(1)[0][0]
        return code, code
    if guess and best >= 60 and guess not in SCRIPTS:
        return guess, guess
    return DEFAULT_OCR, None

