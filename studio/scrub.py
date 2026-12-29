"""On-demand, frame-accurate previews. Only the latest pointer position is pending."""
from collections import OrderedDict
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QObject, QThread, Signal

from .analysis import Draft
from .media import AnalysisError, Cancelled, Runner, TIMING, extract, ffmpeg_input, ffmpeg_tools

BLOCK = 36
WARM_LIMIT = 1800


def decode_block(draft: Draft, first: int, runner: Runner, count: int = BLOCK) -> list[bytes]:
    """Seek to a block and validate the decoded PTS against the analysis index."""
    ffmpeg, _ = ffmpeg_tools()
    times = draft.times[first:first + count]
    crop = draft.options.web_crop if draft.options.mode == "web" else 0
    with TemporaryDirectory(prefix="valls-preview-") as tmp:
        folder = Path(tmp)
        args = ffmpeg_input(ffmpeg, draft.video)
        args[-2:-2] = ["-ss", f"{max(0, times[0] - 0.000001):.6f}"]
        edge = 480 if count > BLOCK else 640
        filters = f"scale={edge}:{edge}:force_original_aspect_ratio=decrease:reset_sar=1"
        if crop:
            filters += f",crop=iw:ih-floor(ih*{crop}/100):0:floor(ih*{crop}/100):exact=1"
        filters += ",settb=AVTB,scdet,metadata=mode=print:key=lavfi.scd.score:file=-:direct=1"
        output = runner.run([
            *args, "-map", f"0:{draft.video.stream_index}", "-an", "-sn", "-dn",
            "-vf", filters, "-fps_mode", "passthrough", "-frames:v", str(len(times)),
            "-threads", "2", "-q:v", "5", "-f", "image2", "img_%09d.jpg",
        ], cwd=folder)
        actual = [int(match[2]) for line in output.splitlines() if (match := TIMING.match(line))]
        if actual[:len(times)] != [round(t * 1_000_000) for t in times]:
            # Some containers cannot seek accurately. Fall back to the exact frame indices.
            folder = folder / "exact"
            extract(folder, draft.video, ffmpeg, runner, lambda *_: None,
                    list(range(first, first + len(times))), False, edge_limit=edge, crop_top=crop)
        return [(folder / f"img_{i:09}.jpg").read_bytes() for i in range(1, len(times) + 1)]


class PreviewJob(QThread):
    def __init__(self, draft, first, parent, count=BLOCK):
        super().__init__(parent)
        self.draft = draft
        self.first = first
        self.count = count
        self.runner = Runner()
        self.images = []
        self.error = ""

    def run(self):
        try:
            self.images = decode_block(self.draft, self.first, self.runner, self.count)
        except Cancelled:
            pass
        except (OSError, AnalysisError) as error:
            self.error = str(error)


class PreviewCache(QObject):
    ready = Signal(int, bytes)
    failed = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.draft = None
        self.job = None
        self.warming = None
        self.wanted = None
        self.blocks = OrderedDict()

    def reset(self, draft=None):
        self.wanted = None
        self.draft = draft
        self.blocks.clear()
        for job in (self.job, self.warming):
            if job:
                job.runner.cancel()
        if draft and len(draft.times) <= WARM_LIMIT and not self.warming:
            self.warming = PreviewJob(draft, 0, self, len(draft.times))
            self.warming.finished.connect(self.warmed)
            self.warming.start()

    def warmed(self):
        job = self.warming
        self.warming = None
        job.deleteLater()
        if job.draft is self.draft and job.images:
            for offset in range(0, len(job.images), BLOCK):
                self.blocks.setdefault(offset, job.images[offset:offset + BLOCK])
            self.request(self.wanted)

    def request(self, index):
        self.wanted = index
        if self.draft is None or index is None:
            return
        first = index // BLOCK * BLOCK
        if first in self.blocks:
            self.blocks.move_to_end(first)
            self.ready.emit(index, self.blocks[first][index - first])
        elif not self.job:
            self.job = PreviewJob(self.draft, first, self)
            self.job.finished.connect(self.finished)
            self.job.start()

    def finished(self):
        job = self.job
        self.job = None
        job.deleteLater()
        if job.draft is self.draft and job.images:
            self.blocks[job.first] = job.images
            if len(self.draft.times) > WARM_LIMIT and len(self.blocks) > 5:
                self.blocks.popitem(last=False)
        elif job.error and self.wanted is not None and self.wanted // BLOCK * BLOCK == job.first:
            self.wanted = None
            self.failed.emit(job.error)
        self.request(self.wanted)

    def shutdown(self):
        self.reset()
        for job in (self.job, self.warming):
            if job:
                job.wait()

