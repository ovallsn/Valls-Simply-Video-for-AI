"""Native media surfaces for the import and review pages."""
from bisect import bisect_left
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from .media import Runner, Video, clock, ffmpeg_input, ffmpeg_tools


def poster(video: Video, runner: Runner) -> bytes:
    """Preview a real frame after the opening titles, without scanning the video."""
    ffmpeg, _ = ffmpeg_tools()
    args = ffmpeg_input(ffmpeg, video)
    args[-2:-2] = ["-ss", str(min(5, video.duration * .2))]
    with TemporaryDirectory(prefix="valls-poster-") as tmp:
        path = Path(tmp) / "preview.jpg"
        runner.run([*args, "-map", f"0:{video.stream_index}", "-frames:v", "1",
                    "-vf", "scale=960:720:force_original_aspect_ratio=decrease",
                    "-q:v", "3", str(path)], timeout=15)
        return path.read_bytes()


class SourcePanel(QFrame):
    def __init__(self):
        super().__init__(objectName="drop")
        self.source = None
        self.image = QPixmap()
        self.preview = QLabel(self)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.preview.hide()
        self.preview.installEventFilter(self)

    def set_source(self, path: Path):
        if path != self.source:
            self.source = path
            self.preview.clear()
            self.preview.hide()
            self.update()

    def set_preview(self, source: Path | bytes):
        self.image = QPixmap()
        if isinstance(source, bytes):
            self.image.loadFromData(source)
        else:
            self.image.load(str(source))
        self.preview.show()
        self.scale_preview()

    def scale_preview(self):
        if not self.preview.isHidden() and not self.image.isNull():
            size = self.preview.size()
            self.preview.setPixmap(self.image.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                                     Qt.TransformationMode.SmoothTransformation))

    def eventFilter(self, obj, event):
        if obj is self.preview and event.type() == QEvent.Type.Resize:
            self.scale_preview()
        return super().eventFilter(obj, event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = self.rect().adjusted(1, 1, -2, -2)
        painter.setBrush(QColor("#101214"))
        painter.setPen(QPen(QColor("#9bd7ff" if self.property("dragging") else "#424449"), 1))
        painter.drawRoundedRect(bounds, 8, 8)
        if self.source:
            return
        painter.setPen(QPen(QColor("#9bd7ff" if self.property("dragging") else "#898b91"), 2))
        for x, dx in ((16, 1), (self.width() - 17, -1)):
            for y, dy in ((16, 1), (self.height() - 17, -1)):
                painter.drawLine(x, y, x + dx * 22, y)
                painter.drawLine(x, y, x, y + dy * 22)


class SamplingScale(QWidget):
    """Illustrate the configured interval over the first ten seconds."""
    def __init__(self):
        super().__init__()
        self.interval = 1.5
        self.duration = 10.0
        self.setFixedHeight(64)

    def configure(self, interval: float, duration: float):
        self.interval = interval
        self.duration = min(10.0, duration) if duration > 0 else 10.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#55565c"))
        width = self.width() - 42
        painter.drawLine(18, 19, 18 + width, 19)
        painter.setPen(QColor("#b0b1b8"))
        for i in range(int(self.duration) + 1):
            x = 18 + round(width * i / self.duration)
            painter.drawLine(x, 20, x, 26)
            painter.drawText(x - 9, 47, f"{i} s")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#9bd7ff"))
        index = 0
        while index * self.interval < self.duration:
            x = 18 + round(width * index * self.interval / self.duration)
            painter.drawRoundedRect(x - 3, 6, 6, 22, 3, 3)
            index += 1


class TimeRuler(QWidget):
    seek = Signal(float)
    hover = Signal(float)
    leave = Signal()
    step = Signal(int)

    def __init__(self, window):
        super().__init__()
        self.window_ref = window
        self.setFixedHeight(82)
        self.track = QPixmap()
        self.track_key = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Línea de tiempo")

    def position(self, event):
        fraction = (event.position().x() - 16) / max(1, self.width() - 32)
        return max(0, min(1, fraction)) * self.window_ref.video.duration

    def mouseMoveEvent(self, event):
        if self.window_ref.draft:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self.seek.emit(self.position(event))
            else:
                self.hover.emit(self.position(event))

    def mousePressEvent(self, event):
        if self.window_ref.draft and event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self.seek.emit(self.position(event))

    def leaveEvent(self, event):
        self.leave.emit()
        super().leaveEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.step.emit(-1 if event.key() == Qt.Key.Key_Left else 1)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        if not self.window_ref.video:
            return
        painter = QPainter(self)
        width = self.width() - 32
        duration = self.window_ref.video.duration
        if duration <= 0:
            return
        count = max(2, width // 135)
        draft = self.window_ref.draft
        if not draft:
            return
        key = (id(draft), len(draft.frames), self.size(), self.devicePixelRatioF())
        if self.track_key != key:
            self.track = QPixmap(self.size() * self.devicePixelRatioF())
            self.track.setDevicePixelRatio(self.devicePixelRatioF())
            self.track.fill(QColor("#17181b"))
            self.draw_track(draft, width, duration, count)
            self.track_key = key
        painter.drawPixmap(0, 0, self.track)
        for index in draft.pinned_frames:
            x = 16 + round(width * draft.times[index] / duration)
            painter.setPen(QPen(QColor("#9bd7ff"), 3))
            painter.drawLine(x, 29, x, self.height() - 5)
        index = self.window_ref.current_index()
        if index is not None:
            x = 16 + round(width * min(1, draft.times[index] / duration))
            painter.setPen(QPen(QColor("#9bd7ff"), 2))
            painter.drawLine(x, 2, x, self.height() - 3)
            painter.setBrush(QColor("#9bd7ff"))
            painter.drawEllipse(x - 4, 1, 8, 8)


    def draw_track(self, draft, width, duration, count):
        painter = QPainter(self.track)
        painter.fillRect(self.rect(), QColor("#17181b"))
        painter.setPen(QColor("#b9b9be"))
        painter.drawLine(16, 29, width + 16, 29)
        model = self.window_ref.model
        for scene in draft.scenes:
            left = 16 + round(width * scene.start / duration)
            right = 16 + round(width * scene.end / duration)
            area = QRectF(left, 32, max(1, right - left - 2), self.height() - 40)
            painter.fillRect(area, QColor("#41576b" if scene.number % 2 else "#263849"))
            if area.height() < 22 or area.width() < 24:
                continue
            first = bisect_left(draft.frames, scene.first, key=lambda frame: frame.index)
            stop = bisect_left(draft.frames, scene.stop, lo=first, key=lambda frame: frame.index)
            if first == stop:
                continue
            count_tiles = min(stop - first, max(1, int(area.width() / 96)))
            painter.save()
            for tile in range(count_tiles):
                frame = draft.frames[first + tile * (stop - first) // count_tiles]
                image = model.thumbnail(frame)
                if image.isNull():
                    continue
                slot = QRectF(area.x() + tile * area.width() / count_tiles, area.y(),
                              area.width() / count_tiles, area.height())
                painter.setClipRect(slot)
                size = image.size().scaled(slot.size().toSize(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
                target = QRectF(slot.center().x() - size.width() / 2, slot.center().y() - size.height() / 2,
                                size.width(), size.height())
                painter.drawPixmap(target, image, QRectF(image.rect()))
            painter.setClipRect(area)
            painter.fillRect(area, QColor(7, 15, 16, 75))
            painter.fillRect(QRectF(left, area.y(), 29, area.height()), QColor(7, 15, 16, 145))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(area.adjusted(6, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, f"{scene.number:02}")
            painter.restore()
        for i in range(count + 1):
            x = 16 + round(i * width / count)
            painter.drawLine(x, 20, x, 27)
            if i < count:
                painter.drawText(x + 5, 15, clock(duration * i / count)[:8])
                for j in range(1, 5):
                    tick = x + round(width * j / (count * 5))
                    painter.drawLine(tick, 24, tick, 27)
