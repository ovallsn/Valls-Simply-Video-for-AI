"""Native media surfaces for the import and review pages."""
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from .media import clock


class SourcePanel(QFrame):
    def __init__(self):
        super().__init__(objectName="drop")
        self.source = None
        self.image = QPixmap()
        self.preview = QLabel(self)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.preview.hide()

    def set_source(self, path: Path):
        if path != self.source:
            self.source = path
            self.preview.clear()
            self.preview.hide()
            self.update()

    def set_preview(self, path: Path):
        self.image = QPixmap(str(path))
        self.preview.show()
        self.scale_preview()

    def scale_preview(self):
        if not self.preview.isHidden() and not self.image.isNull():
            size = QSize(self.width() - 50, max(80, self.height() - 180))
            self.preview.setPixmap(self.image.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                                     Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.scale_preview()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = self.rect().adjusted(1, 1, -2, -2)
        painter.setBrush(QColor("#111215"))
        painter.setPen(QPen(QColor("#f5c46b" if self.property("dragging") else "#424449"), 1))
        painter.drawRect(bounds)
        painter.setPen(QPen(QColor("#f5c46b" if self.property("dragging") else "#898b91"), 2))
        for x, dx in ((12, 1), (self.width() - 13, -1)):
            for y, dy in ((12, 1), (self.height() - 13, -1)):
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
        painter.setBrush(QColor("#f5c46b"))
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
            painter.setPen(QPen(QColor("#f5c46b"), 3))
            painter.drawLine(x, 29, x, self.height() - 5)
        index = self.window_ref.current_index()
        if index is not None:
            x = 16 + round(width * min(1, draft.times[index] / duration))
            painter.setPen(QPen(QColor("#f5c46b"), 2))
            painter.drawLine(x, 2, x, self.height() - 3)
            painter.setBrush(QColor("#f5c46b"))
            painter.drawEllipse(x - 4, 1, 8, 8)


    def draw_track(self, draft, width, duration, count):
        painter = QPainter(self.track)
        painter.fillRect(self.rect(), QColor("#17181b"))
        painter.setPen(QColor("#b9b9be"))
        painter.drawLine(16, 29, width + 16, 29)
        model = self.window_ref.scene_model
        representatives = {frame.scene: frame for frame in model.frames}
        for scene in draft.scenes:
            left = 16 + round(width * scene.start / duration)
            right = 16 + round(width * scene.end / duration)
            area = QRectF(left, 32, max(1, right - left - 2), self.height() - 40)
            painter.fillRect(area, QColor("#625444" if scene.number % 2 else "#423b32"))
            if area.height() < 22 or area.width() < 24 or scene.number not in representatives:
                continue
            image = model.thumbnail(representatives[scene.number])
            if image.isNull():
                continue
            painter.save()
            painter.setClipRect(area)
            tile = image.size().scaled(area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatioByExpanding)
            target = QRectF(left, area.center().y() - tile.height() / 2, tile.width(), tile.height())
            painter.drawPixmap(target, image, QRectF(image.rect()))
            painter.fillRect(area, QColor(7, 15, 16, 105))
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
