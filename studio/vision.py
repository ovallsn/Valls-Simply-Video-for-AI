"""Optional offline scene suggestions."""
from __future__ import annotations

import re
import tempfile
from PIL import Image, ImageStat
from pathlib import Path

from .analysis import Draft, Options, storyboard_frames
from .media import AnalysisError, Runner, Progress
from .runtime import install_dir, visual_data_dir

MODEL = "SmolVLM2-500M-Video-Instruct-Q8_0.gguf"
ENGINE = "llama-mtmd-cli.exe"


def model_folder(*required: str) -> Path | None:
    root = install_dir()
    candidates = [root / "visual", root / ".vendor" / "visual", visual_data_dir()]
    if root.parent.parent.name == "dist":
        candidates.append(root.parent.parent.parent / ".vendor" / "visual")
    files = required or (MODEL, "mmproj-" + MODEL)
    return next((path for path in candidates if all(
        (path / name).is_file() for name in (ENGINE, *files)
    )), None)


def run_model(root: Path, args: list[str], runner: Runner, *, input_text: str | None = None) -> str:
    """Prefer a dedicated GPU, retaining the original CPU binaries for recovery."""
    gpu = root / "vulkan"
    executable = gpu / Path(args[0]).name
    if runner.visual_device is None:
        runner.visual_device = ""
        if executable.is_file():
            try:
                listing = runner.run([str(executable), "--list-devices"], cwd=gpu)
                for line in listing.splitlines():
                    match = re.match(r"\s*(Vulkan\d+): (NVIDIA|AMD|Radeon).*?\((\d+) MiB, (\d+) MiB free\)", line)
                    if match and int(match[4]) >= 4400:
                        runner.visual_device = match[1]
                        break
            except (OSError, AnalysisError):
                pass
    if runner.visual_device and executable.is_file():
        device = runner.visual_device
        flags = ["--device", device, "--gpu-layers", "99"]
        if "--mmproj" in args:
            flags.extend(["--mmproj-device", device])
        try:
            result = runner.run([str(executable), *args[1:], *flags], cwd=gpu, input_text=input_text)
            runner.visual_backend = f"GPU · {device}"
            return result
        except (OSError, AnalysisError):
            runner.check()
            runner.visual_device = ""
    runner.visual_backend = "CPU"
    return runner.run(args, cwd=root, input_text=input_text)


def suggest(path: Path, runner: Runner, options: Options) -> str:
    root = model_folder()
    if not root:
        raise AnalysisError("SmolVLM2")
    # Keep the image on the local filesystem. No server or network endpoint is used.
    args = [str(root / ENGINE), "-m", str(root / MODEL), "--mmproj", str(root / ("mmproj-" + MODEL)),
            "--image", str(path.resolve()), "-p",
            options.visual_prompt or "In one short sentence, describe the visible objects and layout. Do not guess or translate text.",
            "-n", "42", "--temp", "0", "--no-warmup", "-t", "6", "-c", "4096"]
    with Image.open(path) as image:
        if options.visual_area == "top" or (options.visual_area == "auto" and image.height > image.width):
            upper = image.crop((0, 0, image.width, round(image.height * .55)))
            lower = image.crop((0, upper.height, image.width, image.height))
            if options.visual_area == "top" or ImageStat.Stat(upper.convert("L")).mean[0] - ImageStat.Stat(lower.convert("L")).mean[0] > 45:
                with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                    slide = Path(temp) / "panel.png"
                    upper.thumbnail((640, 640))
                    upper.save(slide)
                    args[args.index("--image") + 1] = str(slide.resolve())
                    if not options.visual_prompt:
                        args[args.index("-p") + 1] = "What is shown on the slide? In one short sentence, describe the layout and the visible objects."
                    text = " ".join(run_model(root, args, runner).split())
                    return clean(text)
    return clean(" ".join(run_model(root, args, runner).split()))


def clean(text: str) -> str:
    if not text or re.search(r"(.{5,}?)\1\1", text):
        return ""
    return text if text.endswith((".", "!", "?")) else ""


def describe(draft: Draft, runner: Runner, progress: Progress):
    samples = storyboard_frames(draft)
    if not samples or not model_folder():
        return
    # Limit CPU time and prioritize images that will actually be shared.
    if draft.options.mode != "all":
        from .handoff import select_captures
        samples = select_captures(draft, runner)
    count = min(draft.options.visual_count, len(samples))
    draft.visual_attempts = count
    for i in range(count):
        runner.check()
        frame = samples[len(samples) // 2 if count == 1 else round(i * (len(samples) - 1) / (count - 1))]
        progress(90, f"SmolVLM2 · {i + 1} / {count}")
        try:
            frame.visual_suggestion = suggest(draft.image(frame), runner, draft.options)
        except (OSError, AnalysisError):
            return
