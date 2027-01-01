from __future__ import annotations

import ctypes
import errno
import math
import os
import shutil
import sys
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from dataclasses import replace
from pathlib import Path
from typing import Callable

from PySide6.QtCore import (
    QAbstractTableModel, QEvent, QModelIndex, QRectF, QSettings, QSize, Qt, QThread, QTimer, QUrl, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImageReader, QKeySequence, QPainter, QPalette, QPen, QPixmap, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListView, QListWidget, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter, QStackedWidget,
    QStyledItemDelegate, QStyle, QTableView, QTabWidget, QVBoxLayout, QWidget,
)

from .analysis import Draft, Frame, MODES, ROLES, Options, TextLine, add_frame, analyze, estimate_bytes, nearest, recognize
from .export import ExportOptions, export
from .download import download_video, video_link
from .handoff import DEFAULT_GOALS, MAX_CAPTURES, PURPOSES, BriefRequest, SavedPackage, prepare_handoff, select_captures, copy_message, reopen_package
from .help_text import settings_help
from . import updates
from .vision import model_folder, suggest
from .vision_summary import available as summary_available
from .evidence import summary_for, summary_markdown
from .media import AnalysisError, Cancelled, Runner, Video, clock, ffmpeg_tools, local_path, probe
from .runtime import app_icon, install_dir, tessdata, whisper_files
from .style import STYLE
from .workspace import SourcePanel, TimeRuler, SamplingScale, poster
from .scrub import PreviewCache
from .languages import LANGUAGES, translate, progress_text
from .language_options import AUDIO_LANGUAGES, DEFAULT_OCR, OCR_LANGUAGES
from .report_strings import report


APP_TITLE = "Valls Simplify Video AI"


def label(text: str, style: str = "", wrap=False) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    widget.setWordWrap(wrap)
    return widget


def action_icon(glyph: str, primary=False, size=16) -> QIcon:
    paths = {
        "forward": (((2, 8), (14, 8)), ((9, 3), (14, 8), (9, 13))),
        "download": (((2, 10), (2, 14), (14, 14), (14, 10)), ((8, 2), (8, 10)),
                     ((4, 6), (8, 10), (12, 6))),
        "info": (((8, 7), (8, 11)), ((8, 4.5), (8, 4.6))),
        "prepare": (((2, 4), (14, 4), (14, 13), (2, 13), (2, 4)), ((5, 2), (11, 2)),
                    ((7, 6), (11, 8.5), (7, 11), (7, 6))),
        "settings": (((2, 4), (5, 4)), ((7, 4), (14, 4)), ((6, 2), (6, 6)),
                     ((2, 11), (9, 11)), ((11, 11), (14, 11)), ((10, 9), (10, 13))),
        "review": (((2, 3), (14, 3), (14, 13), (2, 13), (2, 3)), ((2, 9), (14, 9)),
                   ((5, 9), (5, 13)), ((10, 9), (10, 13))),
        "upload": (((2, 10), (2, 14), (14, 14), (14, 10)), ((8, 2), (8, 10)),
                   ((4, 6), (8, 2), (12, 6))),
        "open": (((2, 13), (2, 4), (6, 4), (8, 6), (14, 6), (14, 13), (2, 13)),),
        "play": (((5, 3), (13, 8), (5, 13), (5, 3)),),
        "export": (((3, 9), (3, 13), (13, 13), (13, 9)), ((8, 2), (8, 10)), ((5, 5), (8, 2), (11, 5))),
        "expand": (((2, 6), (2, 2), (6, 2)), ((10, 2), (14, 2), (14, 6)),
                   ((14, 10), (14, 14), (10, 14)), ((6, 14), (2, 14), (2, 10))),
        "remove": (((3, 8), (13, 8)),),
        "add": (((3, 8), (13, 8)), ((8, 3), (8, 13))),
        "copy": (((6, 3), (13, 3), (13, 12), (6, 12), (6, 3)), ((3, 6), (3, 14), (10, 14))),
    }
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(2)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 16, size / 16)
    painter.setPen(QPen(QColor("#10202c" if primary else "#d5d5da"), 1.4,
                        Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if glyph == "info":
        painter.drawEllipse(QRectF(1, 1, 14, 14))
    for line in paths[glyph]:
        for (x1, y1), (x2, y2) in zip(line, line[1:]):
            painter.drawLine(x1, y1, x2, y2)
    painter.end()
    return QIcon(pixmap)


class SelectDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(super().sizeHint(option, index).width() + 28, 43)

    def paint(self, painter, option, index):
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = QRectF(option.rect).adjusted(3, 2, -3, -2)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected or hovered:
            painter.setBrush(QColor("#223a4c" if selected else "#333b42"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 5, 5)
        painter.setFont(option.font)
        painter.setPen(QColor("#f1f8fb" if selected else "#dde6ed"))
        text_rect = rect.adjusted(13, 0, -35, 0)
        text = option.fontMetrics.elidedText(str(index.data(Qt.ItemDataRole.DisplayRole)), Qt.TextElideMode.ElideRight, int(text_rect.width()))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        if selected:
            x, y = round(rect.right()) - 17, round(rect.center().y())
            painter.setPen(QPen(QColor("#9bd7ff"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawLine(x - 6, y, x - 2, y + 4)
            painter.drawLine(x - 2, y + 4, x + 5, y - 4)
        painter.restore()


class HelpButton(QPushButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.popup = QLabel(self, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.popup.setObjectName("instantHelp")
        self.popup.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.popup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.popup.setWordWrap(True)
        self.popup.setFixedWidth(340)

    def show_help(self):
        self.popup.setText(self.toolTip())
        self.popup.adjustSize()
        area = self.screen().availableGeometry()
        point = self.mapToGlobal(self.rect().bottomLeft())
        point.setX(max(area.left(), min(point.x(), area.right() - self.popup.width())))
        if point.y() + self.popup.height() > area.bottom():
            point.setY(self.mapToGlobal(self.rect().topLeft()).y() - self.popup.height())
        self.popup.move(point)
        self.popup.show()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.show_help()

    def leaveEvent(self, event):
        self.popup.hide()
        super().leaveEvent(event)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            return True
        if event.type() in (QEvent.Type.Hide, QEvent.Type.FocusOut) and hasattr(self, "popup"):
            self.popup.hide()
        return super().event(event)


class Select(QComboBox):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        view = QListView()
        view.setObjectName("selectMenu")
        view.setSpacing(2)
        view.setUniformItemSizes(True)
        view.setMouseTracking(True)
        view.setItemDelegate(SelectDelegate(view))
        self.setView(view)
        self.setMaxVisibleItems(10)

    def showPopup(self):
        # Fusion can ignore maxVisibleItems when it uses a menu-style popup.
        if self.count() > self.maxVisibleItems():
            self.view().window().setMaximumHeight(455)
            self.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        super().showPopup()


def button(text: str, callback: Callable, name: str = "", glyph: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if glyph:
        widget.setIcon(action_icon(glyph, name == "primary"))
        widget.setIconSize(QSize(16, 16))
    widget.clicked.connect(callback)
    return widget


def bytes_label(size: int) -> str:
    if size < 1024**2:
        return f"{max(1, round(size / 1024))} KiB"
    mb = size / 1024**2
    return f"{mb / 1024:.1f} GiB" if mb >= 1024 else f"{max(1, round(mb))} MiB"


class Job(QThread):
    progress = Signal(int, str)

    def __init__(self, fn: Callable, parent: QWidget):
        super().__init__(parent)
        self.fn = fn
        self.runner = Runner()
        self.result = None
        self.error: Exception | None = None

    def run(self):
        try:
            self.result = self.fn(self.runner, self.progress.emit)
        except Exception as error:
            self.error = error


class FrameModel(QAbstractTableModel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.frames: list[Frame] = []
        self.excluded: set[int] = set()
        self.first = self.stop = 0
        self.draft: Draft | None = None
        self.thumbnails: OrderedDict[Path, QPixmap] = OrderedDict()

    def show_scene(self, frames: list[Frame], scene: int = 0, excluded: set[int] | None = None, draft: Draft | None = None):
        self.beginResetModel()
        if draft is not self.draft:
            self.thumbnails.clear()
        self.draft = draft
        self.frames = frames
        self.excluded = excluded if excluded is not None else set()
        self.first = bisect_left(frames, scene, key=lambda frame: frame.scene) if scene else 0
        self.stop = bisect_right(frames, scene, key=lambda frame: frame.scene) if scene else len(frames)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.stop - self.first

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else 4

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        frame = self.frames[self.first + index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            status = "Excluida" if frame.index in self.excluded else ("Texto" if frame.ocr else "—")
            return (f"{frame.scene:04}", clock(frame.time), self.parent().t(ROLES[frame.role]), self.parent().t(status))[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole and frame.ocr:
            return frame.ocr[:800]
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{self.parent().t('Escena')} {frame.scene}, {clock(frame.time)}, {self.parent().t(ROLES[frame.role])}"
        return None

    def thumbnail(self, frame: Frame) -> QPixmap:
        if self.draft is None:
            return QPixmap()
        path = self.draft.image(frame)
        if path not in self.thumbnails:
            reader = QImageReader(str(path))
            size = reader.size()
            if size.isValid():
                size.scale(QSize(256, 150), Qt.AspectRatioMode.KeepAspectRatio)
                reader.setScaledSize(size)
            self.thumbnails[path] = QPixmap.fromImage(reader.read())
            if len(self.thumbnails) > 96:
                self.thumbnails.popitem(last=False)
        self.thumbnails.move_to_end(path)
        return self.thumbnails[path]

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.parent().t(("Escena", "Tiempo", "Muestra", "OCR")[section])
        return None


class FilmstripDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(146, 114)

    def paint(self, painter, option, index):
        model = index.model()
        frame = model.frames[model.first + index.row()]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        rect = QRectF(option.rect).adjusted(3, 3, -3, -3)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#9bd7ff" if selected else "#333b42"), 2 if selected else 1))
        painter.setBrush(QColor("#203347" if selected else "#181d22"))
        painter.drawRoundedRect(rect, 5, 5)
        area = rect.adjusted(6, 6, -6, -30)
        painter.fillRect(area, QColor("#101114"))
        pixmap = model.thumbnail(frame)
        if not pixmap.isNull():
            size = pixmap.size().scaled(area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF(area.center().x() - size.width() / 2, area.center().y() - size.height() / 2, size.width(), size.height())
            if frame.index in model.excluded:
                painter.setOpacity(0.35)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            painter.setOpacity(1)
        painter.setPen(QColor("#eaf9ff" if selected else "#c6d5de"))
        font = painter.font()
        font.setFamily("Consolas")
        font.setPixelSize(12)
        painter.setFont(font)
        painter.drawText(rect.adjusted(8, rect.height() - 24, -8, -4), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, clock(frame.time))
        if model.draft and frame.index in model.draft.pinned_frames:
            painter.setBrush(QColor("#9bd7ff"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(rect.right() - 19, rect.bottom() - 18, 9, 9))
        painter.restore()


class Monitor(QWidget):
    def __init__(self, choose=None, paste=None):
        super().__init__()
        self.setObjectName("viewport")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(315, 80)
        self.path: Path | None = None
        self.pixmap = QPixmap()
        self.boxes: list[TextLine] = []
        self.setAccessibleName("Visor de fotogramas")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(7)
        layout.addStretch(1)
        self.mark = QLabel()
        self.mark.setPixmap(action_icon("review", size=40).pixmap(40, 40))
        self.mark.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.title = label("De vídeo a contexto.", "emptyTitle", True)
        self.subtitle = label("Importa un vídeo para convertirlo en capturas, texto\ny una referencia lista para tu IA.", "muted", True)
        self.empty = [self.mark, self.title, self.subtitle]
        for widget in self.empty:
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(widget)
        if choose and paste:
            actions = QWidget()
            row = QHBoxLayout(actions)
            row.setContentsMargins(0, 9, 0, 0)
            row.setSpacing(10)
            row.addStretch()
            row.addWidget(button("Abrir archivo", choose, "primary", "open"))
            row.addWidget(button("Pegar enlace", paste, "secondary"))
            row.addStretch()
            self.empty.append(actions)
            layout.addWidget(actions)
        layout.addStretch(1)

    def show_image(self, path: Path | None, description: str = ""):
        if path != self.path or path is None:
            self.path = path
            self.read_image()
        self.setAccessibleDescription(description)
        for widget in self.empty:
            widget.setVisible(path is None)
        self.update()

    def read_image(self):
        if self.path is None:
            self.pixmap = QPixmap()
            return
        reader = QImageReader(str(self.path))
        size = reader.size()
        if size.isValid():
            size.scale(self.size() * self.devicePixelRatioF(), Qt.AspectRatioMode.KeepAspectRatio)
            reader.setScaledSize(size)
        self.pixmap = QPixmap.fromImage(reader.read())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.path is not None:
            self.read_image()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.path is None and self.pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.pixmap.isNull():
            painter.setPen(QColor("#ffb3b9"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No se pudo abrir el fotograma")
            return
        available = QSize(self.width() - 20, self.height() - 20)
        size = self.pixmap.size().scaled(available, Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2,
                        size.width(), size.height())
        painter.drawPixmap(target, self.pixmap, QRectF(self.pixmap.rect()))
        for line in self.boxes:
            x, y, width, height = line.box
            rect = QRectF(target.x() + x * target.width(), target.y() + y * target.height(),
                          width * target.width(), height * target.height())
            painter.setPen(QPen(QColor("#182521"), 3))
            painter.drawRoundedRect(rect, 5, 5)
            painter.setPen(QPen(QColor("#9bd7ff"), 1.3))
            painter.drawRoundedRect(rect, 5, 5)


class UpdateDialog(QDialog):
    transfer = Signal(int, int)

    def __init__(self, parent: Window, update: updates.Update):
        super().__init__(parent)
        self.setObjectName("updateDialog")
        self.setWindowTitle(parent.t("Actualización disponible"))
        self.setFixedWidth(640)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.update_info = update
        self.downloading = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(12)
        self.heading = label(parent.t("Actualización disponible"), "workTitle", True)
        header = QHBoxLayout()
        header.addWidget(self.heading, 1)
        self.details = label("", "fileName")
        self.details.hide()
        header.addWidget(self.details)
        layout.addLayout(header)
        self.release_row = QFrame(objectName="releaseRow")
        row = QHBoxLayout(self.release_row)
        row.setContentsMargins(16, 0, 16, 0)
        row.setSpacing(12)
        row.addWidget(label(f"v{updates.VERSION}", "currentVersion"))
        arrow = QLabel()
        arrow.setPixmap(action_icon("forward", size=20).pixmap(20, 20))
        row.addWidget(arrow)
        target = label(f"v{update.version}", "nextVersion")
        target.setAccessibleName(parent.t("Versión {} disponible").format(update.version))
        row.addWidget(target)
        row.addStretch()
        row.addWidget(label("GitHub", "muted"))
        download = QLabel()
        download.setPixmap(action_icon("download", size=18).pixmap(18, 18))
        row.addWidget(download)
        row.addWidget(label(f"{update.size / 1e6:.1f} MB", "fileName"))
        layout.addWidget(self.release_row)
        self.note = label(parent.t("La aplicación se reiniciará tras verificar la descarga."), "muted", True)
        layout.addWidget(self.note)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setValue(0)
        self.progress.setAccessibleName(parent.t("Descargando actualización…"))
        self.progress.hide()
        layout.addWidget(self.progress)
        self.metrics = QWidget()
        row = QHBoxLayout(self.metrics)
        row.setContentsMargins(0, 0, 0, 0)
        self.percent = label("0 %", "percent")
        self.eta_label = label(parent.t("Tiempo restante"), "muted", True)
        self.eta = label("", "readout")
        row.addWidget(self.percent)
        row.addStretch()
        row.addWidget(self.eta_label)
        row.addWidget(self.eta)
        layout.addWidget(self.metrics)
        self.metrics.hide()
        actions = QHBoxLayout()
        actions.addStretch()
        self.later = button(parent.t("Más tarde"), self.reject, "secondary")
        self.later.setDefault(True)
        self.confirm = button(parent.t("Actualizar ahora"), self.begin, "primary")
        actions.addWidget(self.later)
        actions.addWidget(self.confirm)
        layout.addSpacing(4)
        layout.addLayout(actions)
        self.transfer.connect(self.show_transfer)

    def begin(self):
        self.downloading = True
        self.confirm.hide()
        self.later.setText(self.parent().t("Cancelar"))
        self.later.setFocus()
        self.heading.setText(self.parent().t("Descargando actualización…"))
        self.note.hide()
        self.release_row.hide()
        self.details.show()
        self.metrics.show()
        self.progress.show()
        self.show_transfer(0, -1)
        self.adjustSize()
        self.parent().download_update(self)

    def show_transfer(self, received: int, remaining: int):
        if not self.later.isEnabled():
            return
        total = self.update_info.size
        value = received * 100 // total
        self.progress.setValue(value)
        self.percent.setText(f"{value} %")
        self.details.setText(f"{received / 1e6:.1f} / {total / 1e6:.1f} MB")
        if remaining == 0:
            self.heading.setText(self.parent().t("Verificando el paquete…"))
            self.eta_label.hide()
            self.eta.clear()
            self.note.show()
        else:
            estimate = "—" if remaining < 0 else f"≈ {remaining // 60:02d}:{remaining % 60:02d}"
            self.eta.setText(estimate)
            self.eta.setAccessibleName(f"{self.eta_label.text()} {estimate}")

    def reject(self):
        if self.downloading:
            self.later.setEnabled(False)
            self.heading.setText(self.parent().t("Cancelando y limpiando archivos temporales…"))
            self.parent().cancel()
        else:
            super().reject()


class ImageDialog(QDialog):
    def __init__(self, parent: QWidget, path: Path, frame: Frame):
        super().__init__(parent)
        self.setWindowTitle(f"{parent.t('Escena')} {frame.scene:04} · {clock(frame.time)}")
        self.resize(960, 660)
        panel = QVBoxLayout(self)
        pages = QStackedWidget()
        preview = Monitor()
        preview.show_image(path, self.windowTitle())
        pages.addWidget(preview)
        pixels = QScrollArea()
        pixels.setAlignment(Qt.AlignmentFlag.AlignCenter)
        original = QLabel()
        original.setAccessibleName(self.windowTitle())
        pixels.setWidget(original)
        pages.addWidget(pixels)
        panel.addWidget(pages, 1)
        actions = QHBoxLayout()
        toggle = QCheckBox(parent.t("Ver a tamaño real"))
        actions.addWidget(toggle)
        actions.addStretch()
        actions.addWidget(button(parent.t("Cerrar"), self.accept))
        panel.addLayout(actions)

        def change(checked):
            if checked and original.pixmap().isNull():
                original.setPixmap(QPixmap(str(path)))
                original.adjustSize()
            pages.setCurrentIndex(int(checked))

        toggle.toggled.connect(change)


class ExportDialog(QDialog):
    def __init__(self, parent: QWidget, draft: Draft):
        super().__init__(parent)
        self.setWindowTitle(parent.t("Exportar análisis"))
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(label(parent.t("Exportar análisis"), "brand"))
        layout.addWidget(label(parent.t("Las fichas reúnen la imagen y su contexto. Elige qué incluir en el paquete para compartir."), "muted", True))
        self.cards = QCheckBox(parent.t("Crear fichas JPG con captura, tiempo y texto"))
        self.cards.setChecked(True)
        layout.addWidget(self.cards)
        self.transcript = QCheckBox(parent.t("Incluir audio transcrito en las fichas y el ZIP"))
        has_transcript = (draft.folder / "transcript" / "transcript.srt").is_file()
        self.transcript.setEnabled(has_transcript)
        self.transcript.setChecked(has_transcript)
        layout.addWidget(self.transcript)
        self.make_zip = QCheckBox(parent.t("Crear package.zip con resumen, índices y storyboard"))
        self.make_zip.setChecked(True)
        layout.addWidget(self.make_zip)
        self.extras = QWidget()
        items = QVBoxLayout(self.extras)
        items.setContentsMargins(16, 0, 0, 0)
        self.frames = QCheckBox(parent.t("Fotogramas individuales optimizados"))
        self.frames.setChecked(True)
        self.full = QCheckBox(parent.t("Fotogramas individuales a resolución completa"))
        self.full.setEnabled(draft.options.full)
        for option in (self.frames, self.full):
            items.addWidget(option)
        layout.addWidget(self.extras)
        self.make_zip.toggled.connect(self.extras.setEnabled)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Save).setText(parent.t("Exportar"))
        actions.button(QDialogButtonBox.StandardButton.Cancel).setText(parent.t("Cancelar"))
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)

    def options(self) -> ExportOptions:
        return ExportOptions(self.make_zip.isChecked(), self.transcript.isChecked(),
                             self.frames.isChecked(), self.full.isChecked(), self.cards.isChecked())


class Window(QMainWindow):
    def __init__(self, source: Path | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_TITLE} · {updates.VERSION}")
        self.setMinimumSize(820, 600)
        self.resize(1410, 860)
        self.setAcceptDrops(True)
        self.settings = QSettings("Valls Solutions", "Valls Simplify Video AI")
        self.video: Video | None = None
        self.draft: Draft | None = None
        self.job: Job | None = None
        self.zip_job: Job | None = None
        self.zip_pending = False
        self.exported: Path | None = None
        self.saved_package: SavedPackage | None = None
        self.saved_request: BriefRequest | None = None
        self.stale: list[Path] = []
        self.scrub_index = None
        self.fixed_index = None
        self.last_export = None
        self.cache = PreviewCache(self)
        self.cache.ready.connect(self.show_scrub)
        self.cache.failed.connect(self.scrub_error)
        self.goal_purpose: str | None = None
        self.goal_edits: dict[str, str] = {}
        self.poster_job = None
        self.update_check = None
        self.pending_update = None
        self.update_dialog: UpdateDialog | None = None
        self.prompted_version = None
        self.closing = False
        self.allow_close = False
        self.output = Path(self.settings.value("output", str(Path.home() / "Videos"), str))
        if not self.output.is_dir():
            self.output = Path.home()
        self.build()
        self.bind_translations()
        self.language_menu.currentIndexChanged.connect(self.change_language)
        self.change_language()
        if source:
            QTimer.singleShot(0, lambda: self.load_video(source))
        if getattr(sys, "frozen", False):
            QTimer.singleShot(1000, self.check_updates)
            self.release_timer = QTimer(self)
            self.release_timer.timeout.connect(self.check_updates)
            self.release_timer.start(4 * 60 * 60 * 1000)

    def build(self):
        base = QWidget()
        self.setCentralWidget(base)
        layout = QVBoxLayout(base)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QFrame(objectName="header")
        bar = QHBoxLayout(header)
        bar.setContentsMargins(16, 8, 16, 8)
        bar.setSpacing(8)
        self.nav_group = QButtonGroup(self)
        self.nav_titles = ("Preparar", "Ajustes", "Revisión")
        for index, title, glyph in ((0, "Preparar", "prepare"), (2, "Revisión", "review"), (1, "Ajustes", "settings")):
            nav = button(title, lambda checked=False, i=index: self.set_page(i), "nav", glyph)
            nav.setIconSize(QSize(19, 19))
            nav.setCheckable(True)
            self.nav_group.addButton(nav, index)
            bar.addWidget(nav)
        self.nav_buttons = [self.nav_group.button(i) for i in range(3)]
        self.nav_buttons[0].setChecked(True)
        bar.addStretch()
        self.language = self.settings.value("interface_language", "en", str)
        if self.language not in LANGUAGES:
            self.language = "en"
        self.language_menu = Select()
        self.language_menu.setMinimumWidth(0)
        self.language_menu.setObjectName("languageMenu")
        for code, name in LANGUAGES.items():
            self.language_menu.addItem(name, code)
        self.language_menu.setCurrentIndex(self.language_menu.findData(self.language))
        self.update_notice = button("", self.offer_update, "secondary")
        self.update_notice.hide()
        bar.addWidget(self.update_notice)
        bar.addWidget(self.language_menu)
        layout.addWidget(header)
        self.pages = QStackedWidget()
        prepare, settings = self.setup_pages()
        self.pages.addWidget(prepare)
        self.pages.addWidget(settings)
        review = QWidget()
        review_layout = QVBoxLayout(review)
        review_layout.setContentsMargins(14, 10, 14, 10)
        review_layout.addWidget(self.workspace())
        self.pages.addWidget(review)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.footer(bar))
        self.open_shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        self.open_shortcut.activated.connect(self.pick_video)
        self.save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        self.save_shortcut.activated.connect(self.export_dialog)
        self.output_profile.currentIndexChanged.connect(self.profile_changed)
        self.brief_purpose.currentIndexChanged.connect(self.purpose_changed)
        self.brief_purpose.activated.connect(self.purpose_selected)

    def t(self, source: str) -> str:
        return report(self.language, source)

    def bind_translations(self):
        # Capture UI copy once, before any file names or user text are loaded.
        self.translation_bindings = []
        dynamic = (self.status_label, self.frame_detail, self.frame_summary, self.tool_detail,
                   self.settings_summary, self.interval_label, self.mode_detail,
                   self.monitor.title, self.monitor.subtitle, self.export_button, self.visual_note)
        for widget in self.centralWidget().findChildren(QWidget):
            if isinstance(widget, (QLabel, QPushButton, QCheckBox)) and widget not in dynamic and widget.text():
                self.translation_bindings.append((widget.setText, widget.text()))
            if widget.accessibleName():
                self.translation_bindings.append((widget.setAccessibleName, widget.accessibleName()))
            if widget.toolTip():
                self.translation_bindings.append((widget.setToolTip, widget.toolTip()))
            if isinstance(widget, (QLineEdit, QPlainTextEdit)) and widget.placeholderText():
                self.translation_bindings.append((widget.setPlaceholderText, widget.placeholderText()))
        self.translation_bindings.append((self.target_frames.setSpecialValueText, "Por intervalo"))
        self.translation_bindings.append((self.scenes.setSpecialValueText, self.scenes.specialValueText()))
        self.menu_sources = {
            menu: [menu.itemText(i) for i in range(menu.count())]
            for menu in (self.ocr_language, self.audio_language, self.output_profile, self.brief_purpose, self.max_edge, self.visual_area)
        }

    def change_language(self):
        previous = self.language
        self.language = self.language_menu.currentData()
        self.settings.setValue("interface_language", self.language)
        self.language_menu.setAccessibleName(self.t("Idioma"))
        self.language_menu.setToolTip(self.t("Idioma"))
        for setter, source in self.translation_bindings:
            setter(self.t(source))
        for menu, sources in self.menu_sources.items():
            for i, source in enumerate(sources):
                menu.setItemText(i, self.t(source) if menu not in (self.audio_language, self.ocr_language) or i == 0 or (menu is self.ocr_language and i == 1) else source)
        self.update_navigation()
        if self.pending_update:
            self.update_notice.setText(self.t("Actualizar a {}").format(self.pending_update.version))
        for control in self.mode_group.buttons():
            control.setToolTip(control.text())
        self.timeline.setTabText(0, self.t("Capturas"))
        self.timeline.setTabText(1, self.t("Lista de capturas"))
        self.timeline.setTabText(2, self.t("ZIP para IA"))
        self.refresh_zip()
        if self.compact_review.count():
            self.compact_review.setTabText(0, self.t("Imagen"))
            self.compact_review.setTabText(1, self.t("Texto visible"))
        if self.goal_purpose:
            preset = DEFAULT_GOALS[self.goal_purpose]
            if self.brief_goal.toPlainText() == translate(previous, preset):
                self.brief_goal.setPlainText(self.t(preset))
        self.purpose_changed()
        if self.video:
            self.show_video_details(self.video)
        if self.draft:
            self.show_analysis_status(self.draft)
            self.refresh_count()
            self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, 3)
            self.table.viewport().update()
            self.preview()
        else:
            self.frame_summary.setText(self.t("Sin fotogramas"))
        self.status(self.status_source, self.status_label.property("kind") or "")

    def update_navigation(self):
        compact = self.width() < 1000
        for nav, title in zip(self.nav_buttons, self.nav_titles):
            text = self.t(title)
            nav.setToolTip(text)
            nav.setAccessibleName(text)
            nav.setText("" if compact else text)
            nav.setProperty("compact", compact)
            nav.style().unpolish(nav)
            nav.style().polish(nav)
        self.language_menu.setFixedWidth(140 if compact else 160)

    def set_page(self, index: int):
        self.pages.setCurrentIndex(index)
        self.update_navigation()
        self.nav_buttons[index].setChecked(True)
        if hasattr(self, "analyze_button"):
            self.analyze_button.setVisible(self.draft is None or index != 2)
            self.export_button.setVisible(self.draft is not None and index == 2)
        if self.focusWidget() in self.nav_buttons:
            self.nav_buttons[index].setFocus(Qt.FocusReason.OtherFocusReason)

    def setting_row(self, panel, title, control):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        caption = label(title, "fieldLabel", True)
        caption.setBuddy(control)
        control.setAccessibleName(title)
        layout.addWidget(caption, 1)
        layout.addWidget(control)
        panel.addWidget(row)
        return row

    def setup_pages(self):
        def page():
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            content = QWidget(objectName="pageContent")
            layout = QVBoxLayout(content)
            layout.setContentsMargins(22, 16, 22, 16)
            layout.setSpacing(8)

            columns = QHBoxLayout()
            columns.setSpacing(12)
            layout.addLayout(columns, 1)
            scroll.setWidget(content)
            return scroll, columns

        def surface(columns, title, caption, stretch=1, compact=False):
            frame = QFrame(objectName="surface")
            frame.setMinimumWidth(270)
            if compact:
                frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
            panel = QVBoxLayout(frame)
            panel.setContentsMargins(22, 20, 22, 20)
            panel.setSpacing(11)
            panel.addWidget(label(title, "workTitle"))
            if caption:
                panel.addWidget(label(caption, "muted", True))
            columns.addWidget(frame, 0 if compact else stretch)
            return panel

        self.help_buttons = {}

        def help_row(layout, control, key):
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(control, 1)
            info = HelpButton(objectName="info")
            info.setIcon(action_icon("info", size=18))
            info.setIconSize(QSize(18, 18))
            info.setFixedSize(32, 32)
            info.setCursor(Qt.CursorShape.PointingHandCursor)
            info.setToolTipDuration(20000)
            info.clicked.connect(info.show_help)
            self.help_buttons[key] = info
            row.addWidget(info)
            layout.addLayout(row)

        self.controls, setup_columns = page()
        self.controls.widget().layout().setContentsMargins(24, 20, 24, 20)
        self.setup_columns = setup_columns
        panel = surface(setup_columns, "Importar vídeo", "", 6)
        output_column = QVBoxLayout()
        output_column.setSpacing(12)
        setup_columns.addLayout(output_column, 5)
        group = surface(output_column, "Objetivo de la IA", "")
        delivery = surface(output_column, "Preparar entrega", "")
        self.detail_panel = surface(output_column, "Ajustes de análisis", "")
        self.detail_panel.setSpacing(0)
        self.detail_panel.addSpacing(8)
        self.detail_rows = {}
        for title in ("Método de extracción", "Intervalo", "Capturas", "Tamaño estimado",
                      "Resolución de presentación", "Idioma del texto", "Idioma del audio"):
            row = QFrame(objectName="fileRow")
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 8, 0, 8)
            row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            line.addWidget(label(title, "muted", True), 1)
            value = label("", "fileName", True)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            line.addWidget(value, 1)
            self.detail_rows[title] = value
            self.detail_panel.addWidget(row, 1)
        self.detail_panel.addSpacing(16)
        self.detail_panel.addWidget(button("Editar ajustes", lambda: self.set_page(1), "secondary", "settings"))
        self.detail_panel.parentWidget().hide()
        self.settings_page, settings_columns = page()
        self.settings_columns = settings_columns
        options_panel = surface(settings_columns, "Capturas", "", 6)
        media_panel = surface(settings_columns, "Texto y audio", "", 5)
        for section in (options_panel, media_panel):
            section.setSpacing(16)
            section.setContentsMargins(24, 21, 24, 21)

        self.drop = SourcePanel()
        self.drop.setMinimumHeight(200)
        zone = QVBoxLayout(self.drop)
        zone.setContentsMargins(12, 12, 12, 12)
        zone.setSpacing(8)
        self.upload_mark = QLabel()
        self.upload_mark.setPixmap(action_icon("upload", size=36).pixmap(36, 36))
        zone.addStretch()
        zone.addWidget(self.drop.preview, 6)
        zone.addWidget(self.upload_mark, 0, Qt.AlignmentFlag.AlignHCenter)
        self.source_name = label("Arrastra tu vídeo", "sourceTitle", True)
        self.source_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.source_name.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        zone.addWidget(self.source_name)
        formats = label("MP4, MOV, MKV, WebM y otros formatos", "muted", True)
        formats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.formats = formats
        zone.addWidget(formats)
        self.select_button = button("Seleccionar archivo", self.pick_video, "primary", "open")
        zone.addWidget(self.select_button, 0, Qt.AlignmentFlag.AlignHCenter)
        zone.addStretch()
        panel.addWidget(self.drop, 1)
        panel.addSpacing(10)
        panel.addWidget(label("Importar desde una URL", "fieldLabel"))
        link_row = QHBoxLayout()
        link_row.setSpacing(9)
        self.video_url = QLineEdit()
        self.previous_url_text = ""
        self.video_url.setPlaceholderText("Pega el enlace de un vídeo…")
        self.video_url.setAccessibleName("Enlace de TikTok, YouTube, Instagram o Facebook")
        self.video_url.setToolTip("Pega un enlace de TikTok, YouTube, Instagram o Facebook para guardar el MP4 y preparar la referencia.")
        self.video_url.setClearButtonEnabled(True)
        self.video_url.textEdited.connect(self.url_edited)
        self.video_url.returnPressed.connect(self.load_url)
        link_row.addWidget(self.video_url, 1)
        self.download_button = button("Importar", self.load_url, "secondary")
        link_row.addWidget(self.download_button)
        panel.addLayout(link_row)
        self.video_detail = label("", "detail", True)
        panel.addWidget(self.video_detail)
        self.metadata = QFrame(objectName="metadata")
        metadata = QHBoxLayout(self.metadata)
        metadata.setContentsMargins(0, 0, 0, 0)
        self.readouts = []
        for title in ("Duración", "Resolución de presentación", "FPS"):
            group_layout = QVBoxLayout()
            group_layout.setSpacing(4)
            group_layout.addWidget(label(title, "muted", True))
            value = label("", "readout")
            self.readouts.append(value)
            group_layout.addWidget(value)
            metadata.addLayout(group_layout, 1)
        self.metadata.hide()
        panel.addWidget(self.metadata)
        panel.addSpacing(10)
        summary = QFrame(objectName="summaryStrip")
        summary_row = QHBoxLayout(summary)
        summary_row.setContentsMargins(12, 10, 12, 10)
        self.settings_summary = label("", "detail", True)
        summary_row.addWidget(self.settings_summary, 1)
        self.edit_settings = button("Editar ajustes", lambda: self.set_page(1), "subtle", "settings")
        summary_row.addWidget(self.edit_settings)

        panel = options_panel
        self.mode_group = QButtonGroup(self)
        modes = QVBoxLayout()
        modes.setSpacing(6)
        for i, key in enumerate(MODES):
            choice = button(MODES[key], self.mode_changed, "mode")
            choice.setProperty("mode", key)
            choice.setCheckable(True)
            choice.setToolTip(MODES[key])
            choice.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.mode_group.addButton(choice, i)
            help_row(modes, choice, key)
            choice.setIcon(action_icon(("review", "prepare", "settings", "expand")[i]))
            choice.setIconSize(QSize(18, 18))
        selected_mode = self.settings.value("extraction", "fixed", str)
        self.mode_group.button(list(MODES).index(selected_mode) if selected_mode in MODES else 2).setChecked(True)
        panel.addLayout(modes)
        panel.addSpacing(12)
        self.interval_row = QWidget()
        interval_layout = QHBoxLayout(self.interval_row)
        interval_layout.setContentsMargins(0, 0, 0, 0)
        self.interval_label = label("Intervalo", "fieldLabel")
        self.interval = QDoubleSpinBox()
        self.interval.setRange(0.5, 5)
        self.interval.setSingleStep(0.5)
        self.interval.setDecimals(1)
        self.interval.setValue(self.settings.value("interval", 1.5, float))
        self.interval.setSuffix(" s")
        self.interval.setAccessibleName("Intervalo fijo en segundos")
        self.interval_label.setBuddy(self.interval)
        self.interval.valueChanged.connect(self.mode_changed)
        self.long_interval = QSpinBox()
        self.long_interval.setRange(2, 300)
        self.long_interval.setValue(self.settings.value("long_interval", 15, int))
        self.long_interval.setSuffix(" s")
        self.long_interval.setAccessibleName("Intervalo en tomas largas")
        self.long_interval.valueChanged.connect(self.update_settings_summary)
        help_row(interval_layout, self.interval_label, "interval")
        self.sample_slider = QSlider(Qt.Orientation.Horizontal)
        self.sample_slider.setRange(5, 50)
        self.sample_slider.setValue(round(self.interval.value() * 10))
        self.sample_slider.setSingleStep(5)
        self.sample_slider.setAccessibleName("Intervalo fijo en segundos")
        self.sample_slider.valueChanged.connect(lambda value: self.interval.setValue(value / 10))
        self.interval.valueChanged.connect(self.sync_slider)
        interval_layout.addWidget(self.sample_slider, 2)
        interval_layout.addWidget(self.interval)
        interval_layout.addWidget(self.long_interval)
        panel.addWidget(self.interval_row)
        self.sampling = SamplingScale()
        panel.addWidget(self.sampling)
        self.crop_row = QWidget()
        crop_layout = QHBoxLayout(self.crop_row)
        crop_layout.setContentsMargins(0, 0, 0, 0)
        crop_label = label("Recorte superior")
        self.web_crop = QSpinBox()
        self.web_crop.setRange(0, 30)
        self.web_crop.setValue(self.settings.value("web_crop", 0, int))
        self.web_crop.setSuffix(" %")
        self.web_crop.setAccessibleName("Recorte superior para ocultar la barra del navegador")
        self.web_crop.setToolTip("Recorta la parte superior de la captura, por ejemplo para quitar las pestañas y la barra de direcciones.")
        crop_label.setBuddy(self.web_crop)
        help_row(crop_layout, crop_label, "crop")
        crop_layout.addWidget(self.web_crop)
        panel.addWidget(self.crop_row)
        self.ending = QCheckBox("Incluir el final de cada escena")
        help_row(panel, self.ending, "ending")
        self.skip_blank = QCheckBox("Omitir pantallas de carga vacías")
        self.skip_blank.setChecked(True)
        help_row(panel, self.skip_blank, "blank")
        self.mode_detail = label("", "muted", True)
        panel.addWidget(self.mode_detail)
        self.full = QCheckBox("Guardar también a resolución completa")
        self.full.setChecked(self.settings.value("full", False, bool))
        self.full.toggled.connect(self.mode_changed)
        help_row(panel, self.full, "full")
        self.target_frames = QSpinBox()
        self.target_frames.setRange(0, 10000)
        self.target_frames.setSpecialValueText("Por intervalo")
        self.target_frames.setValue(self.settings.value("target_frames", 0, int))
        self.target_row = self.setting_row(panel, "Número de capturas", self.target_frames)
        self.target_frames.valueChanged.connect(self.mode_changed)
        self.max_edge = Select()
        self.max_edge.addItem("Automático", 0)
        for size in (480, 720, 960, 1080, 1280, 1440, 1920, 2160, 2560, 3840, 4096, 7680):
            self.max_edge.addItem(f"{size} px", size)
        self.max_edge.setCurrentIndex(max(0, self.max_edge.findData(self.settings.value("max_edge", 0, int))))
        self.setting_row(panel, "Lado máximo", self.max_edge)
        self.max_edge.currentIndexChanged.connect(self.mode_changed)
        self.zip_limit = QSpinBox()
        self.zip_limit.setRange(1, 100)
        self.zip_limit.setValue(self.settings.value("zip_limit", MAX_CAPTURES, int))
        self.zip_row = self.setting_row(panel, "Máximo en el ZIP para IA", self.zip_limit)
        self.zip_limit.valueChanged.connect(self.mode_changed)
        for widget, key in ((self.interval, "interval"), (self.long_interval, "long_interval"),
                            (self.target_frames, "target_frames"), (self.zip_limit, "zip_limit"),
                            (self.web_crop, "web_crop")):
            widget.valueChanged.connect(lambda value, name=key: self.settings.setValue(name, value))
        self.full.toggled.connect(lambda value: self.settings.setValue("full", value))
        self.max_edge.currentIndexChanged.connect(lambda: self.settings.setValue("max_edge", self.max_edge.currentData()))
        panel.addStretch()
        panel = media_panel
        self.ocr = QCheckBox("Reconocer texto (OCR)")
        self.ocr.setChecked(self.settings.value("ocr_enabled", True, bool))
        self.ocr.toggled.connect(lambda value: self.settings.setValue("ocr_enabled", value))
        self.ocr.toggled.connect(self.update_settings_summary)
        self.transcript = QCheckBox("Transcribir el audio")
        self.transcript.setChecked(self.settings.value("transcript_enabled", True, bool))
        self.transcript.toggled.connect(lambda value: self.settings.setValue("transcript_enabled", value))

        self.ocr_language = Select()
        self.ocr_language.setAccessibleName("Idioma del texto")
        self.ocr_language.addItem("Detectar idioma del texto", "auto")
        self.ocr_language.addItem("Español, inglés y francés", DEFAULT_OCR)
        for code, name in OCR_LANGUAGES.items():
            self.ocr_language.addItem(name, code)
        index = self.ocr_language.findData(self.settings.value("ocr_language", "auto", str))
        self.ocr_language.setCurrentIndex(max(0, index))
        self.ocr_language.setEnabled(self.ocr.isChecked())
        self.ocr.toggled.connect(self.ocr_language.setEnabled)
        self.ocr_language.currentIndexChanged.connect(self.update_settings_summary)
        self.ocr_language.currentIndexChanged.connect(self.update_tools)
        self.ocr_language.currentIndexChanged.connect(
            lambda: self.settings.setValue("ocr_language", self.ocr_language.currentData())
        )
        help_row(panel, self.ocr, "ocr")
        panel.addWidget(self.ocr_language)
        panel.addSpacing(12)
        self.audio_language = Select()
        self.audio_language.setAccessibleName("Idioma de la transcripción")
        self.audio_language.addItem("Detectar idioma del audio", "auto")
        for code, name in AUDIO_LANGUAGES.items():
            self.audio_language.addItem(name, code)
        index = self.audio_language.findData(self.settings.value("transcript_language", "auto", str))
        self.audio_language.setCurrentIndex(max(0, index))
        self.audio_language.currentIndexChanged.connect(self.update_settings_summary)
        self.audio_language.currentIndexChanged.connect(
            lambda: self.settings.setValue("transcript_language", self.audio_language.currentData())
        )
        self.transcript.toggled.connect(self.update_audio_language)
        self.transcript.toggled.connect(self.update_settings_summary)
        help_row(panel, self.transcript, "audio")
        panel.addWidget(self.audio_language)
        panel.addSpacing(12)
        self.automatic_summary = QCheckBox("Resumen automático")
        self.automatic_summary.setVisible(summary_available())
        self.automatic_summary.setToolTip("Resume los cambios visibles y relaciona cada tramo con sus imágenes.")
        self.automatic_summary.setChecked(summary_available() and self.settings.value("automatic_summary", False, bool))
        self.automatic_summary.toggled.connect(lambda value: self.settings.setValue("automatic_summary", value))
        panel.addWidget(self.automatic_summary)
        self.model_download = QPushButton("Descargar modelo visual · 3,33 GB")
        self.model_download.setVisible(not summary_available() and (install_dir() / "visual-engine").is_dir())
        self.model_download.clicked.connect(self.download_visual_model)
        panel.addWidget(self.model_download)
        self.visual_model = QCheckBox("Descripciones de un modelo visual local")
        self.visual_model.setVisible(model_folder() is not None)
        self.visual_model.setToolTip("Sugiere una descripción para cada imagen. Puedes editarla antes de exportar.")
        panel.addWidget(self.visual_model)
        self.vision_controls = QWidget()
        vision = QVBoxLayout(self.vision_controls)
        vision.setContentsMargins(0, 0, 0, 0)
        vision.setSpacing(10)
        self.visual_count = QSpinBox()
        self.visual_count.setRange(1, 20)
        self.visual_count.setValue(self.settings.value("visual_count", 4, int))
        self.visual_count.valueChanged.connect(lambda value: self.settings.setValue("visual_count", value))
        self.setting_row(vision, "Número de capturas", self.visual_count)
        self.visual_area = Select()
        for title, area in (("Automático", "auto"), ("Imagen completa", "full"), ("Parte superior", "top")):
            self.visual_area.addItem(title, area)
        self.visual_area.setCurrentIndex(max(0, self.visual_area.findData(self.settings.value("visual_area", "auto", str))))
        self.visual_area.currentIndexChanged.connect(lambda: self.settings.setValue("visual_area", self.visual_area.currentData()))
        self.setting_row(vision, "Zona de la imagen", self.visual_area)
        self.visual_prompt = QLineEdit()
        self.visual_prompt.setMaxLength(240)
        self.visual_prompt.setPlaceholderText("Describe los objetos y su posición.")
        self.visual_prompt.setAccessibleName("Instrucción para el modelo")
        self.visual_prompt.setText(self.settings.value("visual_prompt", "", str))
        self.visual_prompt.textChanged.connect(lambda value: self.settings.setValue("visual_prompt", value))
        vision.addWidget(self.visual_prompt)
        vision.addWidget(label("Revisa las sugerencias antes de incluirlas en el ZIP.", "muted", True))
        panel.addWidget(self.vision_controls)
        self.vision_controls.hide()
        self.visual_model.toggled.connect(self.vision_controls.setVisible)
        self.automatic_summary.toggled.connect(self.visual_model.setDisabled)
        self.automatic_summary.toggled.connect(self.toggle_automatic_summary)
        self.visual_model.setDisabled(self.automatic_summary.isChecked())
        self.tool_detail = label("", "muted", True)
        panel.addWidget(self.tool_detail)
        self.update_button = button("Buscar actualizaciones", lambda: self.check_updates(True), "subtle")
        self.update_button.setVisible(getattr(sys, "frozen", False))
        self.update_button.setToolTip(f"Valls Simplify Video AI {updates.VERSION}")
        panel.addWidget(label("El texto visible y la voz se procesan en este equipo.", "muted", True))
        panel.addStretch()
        update_row = QHBoxLayout()
        version = label(f"v{updates.VERSION}", "detail")
        update_row.addWidget(version)
        update_row.addStretch()
        update_row.addWidget(self.update_button)
        panel.addLayout(update_row)
        self.goal_heading = group.itemAt(0).widget()
        self.goal_hint = label("", "muted", True)
        self.brief_purpose = Select()
        self.brief_purpose.setAccessibleName("Objetivo del brief")
        for purpose, title in PURPOSES.items():
            self.brief_purpose.addItem(title, purpose)
        selected = self.brief_purpose.findData(self.settings.value("brief_purpose", "explain", str))
        self.brief_purpose.setCurrentIndex(max(0, selected))
        group.addWidget(self.brief_purpose)
        self.brief_goal = QPlainTextEdit(objectName="briefGoal")
        self.brief_goal.setMinimumHeight(110)
        self.brief_goal.setAccessibleName("Qué quieres conseguir con este vídeo")
        self.brief_goal.setPlaceholderText("Edita el objetivo si lo necesitas")
        self.brief_goal.textChanged.connect(self.goal_text_changed)
        group.addWidget(self.brief_goal, 1)
        self.brief_goal.setMaximumHeight(180)
        self.goal_length = label("", "detail")
        self.goal_length.setAlignment(Qt.AlignmentFlag.AlignRight)
        hint_row = QHBoxLayout()
        hint_row.addWidget(self.goal_hint, 1)
        hint_row.addWidget(self.goal_length)
        group.addLayout(hint_row)

        self.output_profile = Select()
        self.output_profile.setAccessibleName("Formato de salida")
        self.output_profile.addItem("Carpeta para ChatGPT y Codex", "brief")
        self.output_profile.addItem("Exportación detallada", "detail")
        profile = self.output_profile.findData(self.settings.value("output_profile", "brief", str))
        self.output_profile.setCurrentIndex(max(0, profile))
        delivery.addWidget(self.output_profile)
        delivery.addSpacing(8)
        delivery.addWidget(label("Guardar en", "fieldLabel"))
        row = QHBoxLayout()
        self.output_label = QLineEdit()
        self.output_label.setReadOnly(True)
        self.output_label.setAccessibleName("Carpeta de salida seleccionada")
        self.output_button = button("Cambiar", self.pick_output, "secondary", "open")
        row.addWidget(self.output_label, 1)
        row.addWidget(self.output_button)
        delivery.addLayout(row)
        automation = QHBoxLayout()
        automation.setSpacing(18)
        self.auto_analyze = QCheckBox("Autoanalizar")
        self.auto_analyze.setToolTip("Con un enlace, analiza el MP4 en cuanto se descarga usando el objetivo actual. Con un archivo local, elige el objetivo para empezar. Desactívalo para hacerlo manualmente.")
        self.auto_analyze.setChecked(self.settings.value("auto_analyze_on_purpose", True, bool))
        self.auto_analyze.toggled.connect(lambda checked: self.settings.setValue("auto_analyze_on_purpose", checked))
        automation.addWidget(self.auto_analyze)
        self.auto_save = QCheckBox("Guardar al final")
        self.auto_save.setToolTip("Crea automáticamente la carpeta y el ZIP al terminar el análisis.")
        self.auto_save.setChecked(self.settings.value("auto_save_reference", True, bool))
        self.auto_save.toggled.connect(lambda value: self.settings.setValue("auto_save_reference", value))
        automation.addWidget(self.auto_save)
        automation.addStretch()
        delivery.addLayout(automation)
        self.delivery_hint = label("", "muted", True)
        delivery.addWidget(self.delivery_hint)
        delivery.addWidget(summary)
        self.auto_analyze.toggled.connect(self.update_guidance)
        self.auto_save.toggled.connect(self.update_guidance)
        self.show_output()
        delivery.parentWidget().setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        return self.controls, self.settings_page

    def workspace(self) -> QWidget:
        view = QWidget()
        column = QVBoxLayout(view)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(9)
        view_head = QHBoxLayout()
        title_group = QVBoxLayout()
        title_group.setSpacing(2)

        self.review_source = label("Vídeo de referencia", "filename")
        title_group.addWidget(self.review_source)
        view_head.addLayout(title_group, 1)
        view_head.addStretch()
        self.frame_summary = label("Sin fotogramas", "muted")
        view_head.addWidget(self.frame_summary)
        column.addLayout(view_head)
        split = QSplitter(Qt.Orientation.Vertical)
        self.review_split = split
        split.setChildrenCollapsible(False)
        self.review = QSplitter(Qt.Orientation.Horizontal)
        self.review.setChildrenCollapsible(False)
        self.review.setHandleWidth(10)
        self.monitor = Monitor()
        self.monitor.setMinimumWidth(315)
        self.review.addWidget(self.monitor)
        inspector = QFrame(objectName="inspector")
        inspector.setMinimumWidth(280)
        inspector.setMinimumHeight(110)
        details = QVBoxLayout(inspector)
        details.setContentsMargins(14, 12, 14, 12)
        details.setSpacing(8)
        topline = QHBoxLayout()
        topline.addWidget(label("Texto visible", "section"))
        topline.addStretch()
        self.copy_text = button("Copiar", self.copy_ocr, "subtle", "copy")
        self.read_capture = button("Reconocer texto (OCR)", self.recognize_selected, "subtle")
        self.read_capture.hide()
        details.addWidget(self.read_capture)
        topline.addWidget(self.copy_text)
        details.addLayout(topline)
        self.ocr_badge = label("", "ocrBadge")
        details.addWidget(self.ocr_badge)
        self.ocr_text = QPlainTextEdit()
        self.ocr_text.setObjectName("ocrText")
        self.ocr_text.setReadOnly(True)
        self.ocr_text.setAccessibleName("Texto reconocido del fotograma seleccionado")
        self.ocr_text.setPlaceholderText("Selecciona una captura para revisar el OCR.")
        details.addWidget(self.ocr_text, 1)
        self.ocr_boxes = QCheckBox("Marcar texto en la imagen")
        self.ocr_boxes.toggled.connect(self.update_boxes)
        details.addWidget(self.ocr_boxes)
        self.include_capture = QCheckBox("Incluir en la exportación")
        self.include_capture.toggled.connect(self.change_inclusion)
        details.addWidget(self.include_capture)
        self.suggestion = label("", "detail", True)
        self.suggestion.setTextFormat(Qt.TextFormat.PlainText)
        self.suggestion.hide()
        details.addWidget(self.suggestion)
        self.doubts_button = button("Revisar dudas", self.review_doubts, "secondary")
        details.addWidget(self.doubts_button)
        self.summary_button = button("Resumen automático", self.show_summary, "subtle")
        self.summary_button.hide()
        details.addWidget(self.summary_button)
        self.describe_frame = button("Describir imagen", self.describe_current, "subtle")
        self.describe_frame.hide()
        details.addWidget(self.describe_frame)
        self.visual_note = button("Añadir descripción…", self.edit_visual_note, "subtle")
        details.addWidget(self.visual_note)
        self.review.addWidget(inspector)
        self.inspector = inspector
        self.review.setStretchFactor(0, 1)
        self.review.setSizes([1000, 336])
        self.compact_review = QTabWidget()
        self.compact_review.tabBar().setDrawBase(False)
        self.review_views = QStackedWidget()
        self.review_views.addWidget(self.review)
        self.review_views.addWidget(self.compact_review)
        split.addWidget(self.review_views)
        self.model = FrameModel(self)
        self.table = QTableView()
        self.table.setAccessibleName("Fotogramas por escena y marca de tiempo")
        self.table.setMinimumHeight(94)
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.table.selectionModel().currentRowChanged.connect(self.preview)
        self.table.doubleClicked.connect(lambda _: self.open_frame())
        self.filmstrip = QListView()
        self.filmstrip.setObjectName("filmstrip")
        self.filmstrip.setAccessibleName("Línea de tiempo de capturas")
        self.filmstrip.setModel(self.model)
        self.filmstrip.setViewMode(QListView.ViewMode.IconMode)
        self.filmstrip.setFlow(QListView.Flow.LeftToRight)
        self.filmstrip.setWrapping(False)
        self.filmstrip.setMovement(QListView.Movement.Static)
        self.filmstrip.setSelectionBehavior(QListView.SelectionBehavior.SelectRows)
        self.filmstrip.setResizeMode(QListView.ResizeMode.Adjust)
        self.filmstrip.setLayoutMode(QListView.LayoutMode.Batched)
        self.filmstrip.setUniformItemSizes(True)
        self.filmstrip.setGridSize(QSize(156, 114))
        self.filmstrip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.filmstrip.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.filmstrip.setItemDelegate(FilmstripDelegate(self.filmstrip))
        self.filmstrip.setSelectionModel(self.table.selectionModel())
        self.filmstrip.doubleClicked.connect(lambda _: self.open_frame())
        self.timeline = QTabWidget()
        self.timeline.tabBar().setDrawBase(False)
        self.timeline.addTab(self.filmstrip, "Capturas")
        self.timeline.addTab(self.table, "Lista de capturas")
        self.zip_model = FrameModel(self)
        self.zip_strip = QListView()
        self.zip_strip.setObjectName("filmstrip")
        self.zip_strip.setModel(self.zip_model)
        self.zip_strip.setLayoutMode(QListView.LayoutMode.Batched)
        self.zip_strip.setUniformItemSizes(True)
        self.zip_strip.setViewMode(QListView.ViewMode.IconMode)
        self.zip_strip.setFlow(QListView.Flow.LeftToRight)
        self.zip_strip.setWrapping(False)
        self.zip_strip.setMovement(QListView.Movement.Static)
        self.zip_strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.zip_strip.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.zip_strip.setAccessibleName("ZIP para IA")
        self.zip_strip.setItemDelegate(FilmstripDelegate(self.zip_strip))
        self.zip_strip.clicked.connect(self.inspect_zip)
        self.zip_strip.activated.connect(self.inspect_zip)
        self.timeline.addTab(self.zip_strip, "ZIP para IA")
        self.timeline.setTabToolTip(2, "00_BRIEF.md + 01_IMAGES")
        self.timeline.currentChanged.connect(self.refresh_zip)
        self.timeline.currentChanged.connect(self.update_actions)
        self.timeline.setMinimumHeight(108)
        self.ruler = TimeRuler(self)
        self.ruler.seek.connect(self.jump_time)
        self.ruler.hover.connect(self.hover_time)
        self.ruler.leave.connect(self.leave_time)
        self.ruler.step.connect(self.step_time)
        self.ruler.setToolTip("Mueve el cursor para ver el vídeo. Haz clic para fijar el instante.")
        split.insertWidget(1, self.ruler)
        split.addWidget(self.timeline)
        split.setSizes([565, 36, 155])
        split.setStretchFactor(0, 1)
        column.addWidget(split, 1)
        self.timecode = label("00:00:00.000", "timecode")
        view_head.insertWidget(1, self.timecode)
        self.frame_detail = label(self.t("Selecciona un fotograma para verlo en el visor."), "detail", True)
        self.capture_actions = QWidget()
        actions = QHBoxLayout(self.capture_actions)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.addWidget(self.frame_detail, 1)
        self.scenes = QSpinBox()
        self.scenes.setSpecialValueText("Todas")
        self.scenes.setRange(0, 0)
        self.scenes.setAccessibleName("Filtrar por número de escena, cero muestra todas")
        self.scenes.setFixedWidth(106)
        self.scenes.valueChanged.connect(lambda _: self.refresh_table())
        scene_label = self.scene_label = label("Escena")
        scene_label.setBuddy(self.scenes)
        actions.addWidget(scene_label)
        actions.addWidget(self.scenes)
        self.pin_button = button("Añadir al ZIP", self.pin_current, "primary", "add")
        self.add_button = button("Añadir por tiempo…", self.add_dialog, "secondary", "add")
        self.open_button = button("Ampliar imagen", self.open_frame, "secondary", "expand")
        self.remove_button = button("Quitar del ZIP", self.remove_from_zip, "secondary", "remove")
        self.pick_capture = button("Elegir capturas…", self.choose_captures, "secondary", "add")
        self.remove_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.zip_strip)
        self.remove_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.remove_shortcut.activated.connect(self.remove_from_zip)
        actions.addWidget(self.remove_button)
        actions.addWidget(self.pick_capture)
        actions.addWidget(self.pin_button)
        actions.addWidget(self.add_button)
        actions.addWidget(self.open_button)
        column.addWidget(self.capture_actions)
        return view

    def footer(self, bar) -> QFrame:
        footer = QFrame(objectName="footer")
        stack = QVBoxLayout(footer)
        stack.setContentsMargins(18, 8, 18, 11)
        stack.setSpacing(7)
        self.progress_bar = QProgressBar()
        self.progress_bar.setAccessibleName("Progreso de la tarea")
        self.progress_bar.setTextVisible(False)
        stack.addWidget(self.progress_bar)
        row = QHBoxLayout()
        self.status_label = label("Listo para seleccionar un vídeo.", "status", True)
        self.status_source = self.status_label.text()
        self.status_label.setMinimumWidth(150)
        row.addWidget(self.status_label, 1)
        self.reopen_button = button("Abrir análisis…", self.reopen_analysis, "subtle", "open")
        self.copy_brief_button = button("Copiar mensaje", self.copy_brief, "secondary", "copy")
        row.addWidget(self.reopen_button)
        row.addWidget(self.copy_brief_button)
        self.folder_button = button("Abrir resultado", self.open_folder, "secondary", "open")
        self.cancel_button = button("Cancelar", self.cancel)
        self.analyze_button = button("Analizar vídeo", self.analyze, "primary", "play")
        self.export_button = button("Exportar…", self.export_dialog, "primary", "export")
        for action in (self.folder_button, self.cancel_button, self.analyze_button, self.export_button):
            (row if action is self.folder_button else bar).addWidget(action)
        stack.addLayout(row)
        return footer

    def update_tools(self):
        notices = []
        try:
            ffmpeg_tools()
        except AnalysisError:
            notices.append("Faltan archivos de vídeo. Reinstala la aplicación.")
        model = self.ocr_language.currentData()
        if model == "auto":
            model = DEFAULT_OCR
        if not all((tessdata() / f"{code}.traineddata").is_file() for code in model.split("+")):
            notices.append("Faltan datos de OCR en la instalación.")
        if self.audio_applicable() and not all(path.is_file() for path in whisper_files()):
            notices.append("Faltan archivos de transcripción en la instalación.")
        if self.video is not None and not self.video.audio:
            notices.append("El vídeo no tiene audio.")
        self.transcript.setEnabled(self.video is None or self.video.audio)
        self.update_audio_language()
        self.tool_detail.setText("\n".join(self.t(item) for item in notices))
        self.tool_detail.setVisible(bool(notices))

    def update_audio_language(self, *_):
        has_audio = self.video is None or self.video.audio
        self.audio_language.setEnabled(has_audio and self.transcript.isChecked())

    def detailed_output(self) -> bool:
        return self.output_profile.currentData() == "detail"

    def audio_applicable(self) -> bool:
        return self.detailed_output() or self.brief_purpose.currentData() != "web"

    def brief_request(self) -> BriefRequest:
        return BriefRequest(self.brief_purpose.currentData(), self.brief_goal.toPlainText(), self.transcript.isChecked(), self.language)

    def goal_text_changed(self):
        text = self.brief_goal.toPlainText()
        if len(text) > 450:
            self.brief_goal.setPlainText(text[:450])
            self.brief_goal.moveCursor(QTextCursor.MoveOperation.End)
        length = len(self.brief_goal.toPlainText())
        self.goal_length.setText(f"{length} / 450")
        self.goal_length.setVisible(length > 350)

    def purpose_changed(self):
        purpose = self.brief_purpose.currentData()
        if self.goal_purpose and self.goal_purpose != purpose:
            previous = self.brief_goal.toPlainText().strip()
            if previous and previous != self.t(DEFAULT_GOALS[self.goal_purpose]):
                self.goal_edits[self.goal_purpose] = previous
            else:
                self.goal_edits.pop(self.goal_purpose, None)
        if purpose != self.goal_purpose:
            self.brief_goal.setPlainText(self.goal_edits.get(purpose, self.t(DEFAULT_GOALS[purpose])))
            self.brief_goal.moveCursor(QTextCursor.MoveOperation.Start)
            self.goal_purpose = purpose
        self.settings.setValue("brief_purpose", purpose)
        mode = self.extraction_mode()
        if purpose == "web" and mode == "fixed":
            self.mode_group.button(1).setChecked(True)
        elif purpose != "web" and mode == "web":
            self.mode_group.button(2).setChecked(True)
        self.profile_changed()

    def purpose_selected(self, *_):
        if self.auto_analyze.isChecked() and not self.detailed_output() and self.video and not self.draft:
            self.analyze()

    def update_guidance(self):
        automatic = self.auto_analyze.isChecked() and not self.detailed_output()
        if not self.video:
            hint = "Elige el objetivo antes de pegar el enlace. La descarga empieza al pegarlo." if automatic else "La descarga empieza al pegar el enlace."
            self.video_detail.setText("TikTok, YouTube, Instagram, Facebook · " + self.t(hint))
        if self.video and automatic and not self.draft:
            goal = "Selecciona un objetivo para empezar. Para usar el actual, pulsa Analizar vídeo."
        else:
            goal = "Edita el objetivo si lo necesitas"
        self.goal_hint.setText(self.t(goal))
        self.delivery_hint.setText(self.t(self.delivery_instruction()))

    def delivery_instruction(self) -> str:
        if self.auto_save.isChecked():
            return "Al terminar, abre el resultado y comparte el ZIP con tu IA."
        if self.detailed_output():
            return "En Revisión, pulsa Exportar… para guardar el resultado."
        return "En Revisión, pulsa Guardar carpeta para crear el ZIP."

    def profile_changed(self):
        detailed = self.detailed_output()
        with_audio = self.audio_applicable()
        self.settings.setValue("output_profile", self.output_profile.currentData())
        self.full.setVisible(detailed)
        self.help_buttons["full"].setVisible(detailed)
        self.detail_panel.parentWidget().setVisible(detailed)
        self.edit_settings.setVisible(not detailed)
        self.goal_heading.setVisible(not detailed)
        self.goal_heading.parentWidget().setVisible(not detailed)
        self.brief_purpose.setVisible(not detailed)
        self.brief_goal.setVisible(not detailed)
        self.auto_analyze.setVisible(not detailed)
        self.transcript.setVisible(with_audio)
        self.help_buttons["audio"].setVisible(with_audio)
        self.audio_language.setVisible(with_audio)


        self.update_guidance()

        self.export_button.setText(self.t("Exportar…" if detailed else "Guardar carpeta"))
        self.update_tools()
        self.mode_changed()
        self.update_actions()

    def status(self, message: str, kind=""):
        self.status_source = message
        message = progress_text(self.language, message)
        self.status_label.setText(self.t(message))
        self.status_label.setToolTip(self.status_label.text())
        self.status_label.setProperty("kind", kind)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def show_output(self):
        self.output_label.setText(str(self.output))
        self.output_label.setToolTip(str(self.output))
        self.output_label.setCursorPosition(len(self.output_label.text()))

    def update_help(self):
        descriptions = settings_help(self.language)
        for key, info in self.help_buttons.items():
            source = "long" if key == "interval" and self.extraction_mode() in {"quick", "all"} else key
            explanation = descriptions[source]
            info.setAccessibleName(explanation)
            info.setToolTip(f'<div style="width: 320px; white-space: normal;">{explanation}</div>')

    def sync_slider(self, value):
        self.sample_slider.blockSignals(True)
        self.sample_slider.setValue(round(value * 10))
        self.sample_slider.blockSignals(False)

    def extraction_mode(self):
        return self.mode_group.checkedButton().property("mode")

    def mode_changed(self):
        mode = self.extraction_mode()
        self.settings.setValue("extraction", mode)
        self.max_edge.setItemText(0, f"{self.t('Automático')} · {1920 if mode == 'web' else 1280} px")
        self.target_row.setVisible(mode == "fixed")
        self.zip_row.setVisible(not self.detailed_output() and mode != "all")
        self.output_profile.setToolTip(
            self.t("Incluye las opciones de imágenes, storyboard y audio.")
            if self.detailed_output() or mode == "all" else self.t("Guarda el brief, hasta {} capturas numeradas y un ZIP para compartir.").format(self.zip_limit.value())
        )
        self.ending.setVisible(mode == "quick")
        self.help_buttons["ending"].setVisible(mode == "quick")
        self.help_buttons["blank"].setVisible(mode in {"quick", "web"})
        self.update_help()
        self.skip_blank.setVisible(mode in {"quick", "web"})
        by_count = mode == "fixed" and self.target_frames.value() > 0
        self.interval_row.setVisible(not by_count)
        self.interval.setVisible(mode in {"fixed", "web"})
        self.sample_slider.setVisible(mode in {"fixed", "web"})
        self.sampling.setVisible(mode in {"fixed", "web"} and not by_count)
        self.sampling.configure(self.interval.value(), self.video.duration if self.video else 10)
        self.long_interval.setVisible(mode in {"quick", "all"})
        self.crop_row.setVisible(mode == "web")
        if mode == "quick":
            self.interval_label.setText(self.t("Muestreo en tomas largas"))
            self.interval_label.setBuddy(self.long_interval)
            detail = "Inicio y centro de cada escena. Las tomas largas añaden muestras espaciadas."
        elif mode in {"fixed", "web"}:
            self.interval_label.setText(self.t("Intervalo entre muestras"))
            self.interval_label.setBuddy(self.interval)
            detail = "Un fotograma real por intervalo."
            if self.video:
                detail = self.t("Unas {} imágenes.").format(math.ceil(self.video.duration / self.interval.value()))
            if mode == "web":
                detail = "Muestras periódicas y tras los cortes. Usa el recorte para quitar la barra del navegador."
        else:
            self.interval_label.setText(self.t("Muestreo del storyboard"))
            self.interval_label.setBuddy(self.long_interval)
            detail = "Puede ocupar mucho espacio. El storyboard usa una selección."
            if self.video and self.video.estimated_count:
                count = self.video.estimated_count
                size = bytes_label(estimate_bytes(self.video, count, self.detailed_output() and self.full.isChecked(), self.max_edge.currentData() or 1280))
                detail = self.t("Unas {} imágenes · {} orientativos. El storyboard usa una selección.").format(count, size)
        if by_count:
            detail = self.t("{} capturas").format(self.target_frames.value())
        self.mode_detail.setText(self.t(detail))
        self.mode_detail.setObjectName("warning" if mode == "all" else "muted")
        self.mode_detail.style().unpolish(self.mode_detail)
        self.mode_detail.style().polish(self.mode_detail)
        self.update_settings_summary()

    def update_settings_summary(self, *_):
        items = [self.t(MODES[self.extraction_mode()])]
        if self.extraction_mode() == "fixed":
            items.append(self.t("{} capturas").format(self.target_frames.value()) if self.target_frames.value()
                         else self.interval.text())
        if self.max_edge.currentData():
            items.append(f"≤ {self.max_edge.currentData()} px")
        if self.ocr.isChecked():
            items.append("OCR: " + self.ocr_language.currentText())
        if self.audio_applicable() and self.transcript.isChecked() and (not self.video or self.video.audio):
            items.append(self.t("Transcribir el audio"))
        self.settings_summary.setText(" · ".join(items))
        self.update_package()

    def update_package(self):
        if not hasattr(self, "output_profile"):
            return
        with_audio = self.audio_applicable() and self.transcript.isChecked() and (not self.video or self.video.audio)
        mode = self.extraction_mode()
        rows = self.detail_rows
        by_count = mode == "fixed" and self.target_frames.value() > 0
        rows["Método de extracción"].setText(self.t("Número de capturas" if by_count else MODES[mode]))
        rows["Intervalo"].parentWidget().setVisible(not by_count)
        rows["Intervalo"].setText(self.interval.text() if mode in {"fixed", "web"} else self.long_interval.text())
        rows["Idioma del texto"].setText(self.ocr_language.currentText() if self.ocr.isChecked() else "—")
        rows["Idioma del audio"].setText(self.audio_language.currentText() if with_audio else "—")
        edge = self.max_edge.currentData() or (1920 if mode == "web" else 1280)
        resolution = f"≤ {edge} px"
        if self.video:
            width, height = self.video.display_size
            scale = min(1, edge / max(width, height))
            cropped = round(height * scale)
            if mode == "web":
                cropped -= math.floor(cropped * self.web_crop.value() / 100)
            resolution = f"{round(width * scale)} × {cropped}"
        if self.full.isChecked():
            resolution += " + " + (f"{self.video.display_size[0]} × {self.video.display_size[1]}" if self.video else self.t("Resolución completa"))
        rows["Resolución de presentación"].setText(resolution)
        duration = self.video.duration if self.video else 60
        estimate = None
        if by_count:
            estimate = self.target_frames.value()
            if self.video and self.video.estimated_count:
                estimate = min(estimate, self.video.estimated_count)
        elif mode in {"fixed", "web"}:
            estimate = math.ceil(duration / self.interval.value())
        elif mode == "all" and self.video:
            estimate = self.video.estimated_count
        if estimate:
            count = f"≈ {estimate}" + (" +" if mode == "web" else "")
            rows["Capturas"].setText(count if self.video or by_count else f"{count} / 60 s")
            if self.video:
                size = estimate_bytes(self.video, estimate, self.full.isChecked(), edge)
                rows["Tamaño estimado"].setText(f"≈ {bytes_label(size)}")
        else:
            rows["Capturas"].setText("—")
        rows["Tamaño estimado"].parentWidget().setVisible(bool(self.video and estimate))


    def pick_output(self):
        path = QFileDialog.getExistingDirectory(self, self.t("Selecciona una carpeta de salida"), str(self.output))
        if path:
            try:
                self.output = local_path(Path(path))
            except AnalysisError as error:
                self.status(str(error), "error")
                return
            self.settings.setValue("output", str(self.output))
            self.show_output()

    def pick_video(self):
        if self.job or self.closing:
            return
        source = QFileDialog.getOpenFileName(
            self, self.t("Selecciona un vídeo"), str(self.video.path.parent) if self.video else str(self.output),
            self.t("Vídeos") + " (*.mp4 *.mov *.mkv *.webm *.avi *.m4v *.mts *.m2ts *.wmv *.mpeg *.mpg *.flv *.ogv *.mxf);;" + self.t("Todos los archivos") + " (*)",
        )[0]
        if source:
            self.load_video(Path(source))

    def paste_link(self):
        if self.job or self.closing:
            return
        self.set_page(0)
        self.video_url.setFocus()
        self.video_url.selectAll()
        self.video_url.paste()

    def highlight_drop(self, active: bool):
        self.drop.setProperty("dragging", active)
        self.drop.update()
        self.drop.style().unpolish(self.drop)
        self.drop.style().polish(self.drop)

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if not self.job and not self.closing and len(urls) == 1 and urls[0].isLocalFile():
            self.highlight_drop(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.highlight_drop(False)
        event.accept()

    def dropEvent(self, event):
        self.highlight_drop(False)
        urls = event.mimeData().urls()
        if not self.job and not self.closing and len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()
            self.load_video(Path(urls[0].toLocalFile()))

    def url_edited(self, value: str):
        previous = self.previous_url_text
        self.previous_url_text = value
        # A pasted link inserts several characters at once. Typing can finish with Intro.
        prefix = len(os.path.commonprefix((previous, value)))
        suffix = len(os.path.commonprefix((previous[prefix:][::-1], value[prefix:][::-1])))
        if len(value) - prefix - suffix < 4:
            return
        try:
            video_link(value)
        except AnalysisError:
            return
        QTimer.singleShot(0, lambda: self.load_url() if self.video_url.text() == value else None)

    def load_url(self):
        if self.job or self.closing:
            return
        try:
            self.previous_url_text = self.video_url.text()
            link = video_link(self.video_url.text())
            output = local_path(self.output)
        except AnalysisError as error:
            self.status(str(error), "error")
            return
        self.start(lambda runner, progress: download_video(link, output, runner, progress),
                   self.download_loaded, f"Preparando la descarga de {link.platform}…")

    def download_loaded(self, video: Video):
        self.video_loaded(video, keep_goal=True)
        if self.auto_analyze.isChecked() and not self.detailed_output() and not self.closing:
            self.status("MP4 guardado. Preparando la referencia para IA…")
            QTimer.singleShot(0, self.analyze)
        else:
            self.status("MP4 guardado y listo para analizar.", "success")

    def video_loaded(self, video: Video, *, keep_goal: bool = False):
        if self.draft:
            self.stale.append(self.draft.folder)
            self.draft = None
        if not keep_goal and self.video and self.video.path != video.path:
            self.goal_edits.clear()
            self.brief_goal.setPlainText(self.t(DEFAULT_GOALS[self.brief_purpose.currentData()]))
            self.brief_goal.moveCursor(QTextCursor.MoveOperation.Start)
        self.video = video
        self.cache.reset()
        self.zip_model.show_scene([])
        self.timeline.setTabText(2, self.t("ZIP para IA"))
        if self.zip_job:
            self.zip_job.runner.cancel()
            self.zip_pending = False
        self.exported = None
        self.saved_package = None
        self.last_export = None
        self.set_page(0)
        self.show_video_details(video)
        if self.poster_job:
            self.poster_job.runner.cancel()
        job = Job(lambda runner, _: poster(video, runner), self)
        self.poster_job = job
        job.finished.connect(lambda: self.show_poster(job))
        job.start()
        self.scenes.setRange(0, 0)
        self.refresh_table()
        self.update_tools()
        self.mode_changed()
        self.update_guidance()
        if not keep_goal and self.width() < 960 and not self.detailed_output():
            self.controls.widget().layout().activate()
            self.controls.ensureWidgetVisible(self.brief_purpose, 0, 100)
        if self.auto_analyze.isChecked() and not self.detailed_output():
            self.status("Selecciona el objetivo o pulsa Analizar vídeo.")
        else:
            self.status("Pulsa Analizar vídeo para empezar.")

    def show_poster(self, job):
        job.deleteLater()
        if job is self.poster_job:
            self.poster_job = None
            if job.result and not self.draft and not self.closing:
                self.drop.set_preview(job.result)

    def show_video_details(self, video: Video):
        self.drop.set_source(video.path)
        self.select_button.setObjectName("subtle")
        self.select_button.setIcon(action_icon("open"))
        self.select_button.setText(self.t("Cambiar vídeo"))
        self.select_button.style().polish(self.select_button)
        self.upload_mark.hide()
        self.formats.hide()
        self.source_name.setTextFormat(Qt.TextFormat.PlainText)
        self.source_name.setText(video.path.name)
        self.source_name.setObjectName("filename")
        self.source_name.style().polish(self.source_name)
        self.source_name.setToolTip(str(video.path))
        width, height = video.display_size
        audio = self.t("Con audio" if video.audio else "Sin audio")
        fps = f"{video.fps:.3f} FPS" if video.fps else self.t("FPS desconocido")
        self.video_detail.setText(f"{video.path.suffix.lstrip('.').upper()} · {video.codec.upper()} · {audio}")
        self.metadata.show()
        for value, text in zip(self.readouts, (clock(video.duration), f"{width} × {height}", fps)):
            value.setText(text)
        self.update_package()
        self.review_source.setTextFormat(Qt.TextFormat.PlainText)
        self.review_source.setText(self.review_source.fontMetrics().elidedText(video.path.name, Qt.TextElideMode.ElideMiddle, 350))
        self.review_source.setToolTip(str(video.path))

    def load_video(self, path: Path):
        if self.job or self.closing:
            return
        self.set_page(0)
        def work(runner, _):
            _, ffprobe = ffmpeg_tools()
            return probe(path, ffprobe, runner)

        self.start(work, self.video_loaded, "Leyendo información del vídeo…")

    def analysis_options(self) -> Options:
        return Options(
            mode=self.extraction_mode(), interval=self.interval.value(), long_interval=self.long_interval.value(),
            ending=self.ending.isChecked(), full=self.detailed_output() and self.full.isChecked(),
            ocr=self.ocr.isChecked(), ocr_language=self.ocr_language.currentData(),
            transcript=self.audio_applicable() and self.transcript.isChecked() and bool(self.video and self.video.audio),
            audio_language=self.audio_language.currentData(),
            web_crop=self.web_crop.value(),
            skip_blank=self.skip_blank.isChecked(), visual=self.visual_model.isChecked(),
            max_edge=self.max_edge.currentData(), zip_limit=self.zip_limit.value(),
            sample_count=self.target_frames.value() if self.extraction_mode() == "fixed" else 0,
            visual_count=self.visual_count.value(), visual_area=self.visual_area.currentData(),
            visual_prompt=self.visual_prompt.text().strip(),
            automatic_summary=self.automatic_summary.isChecked(), summary_language=self.language,
        )

    def analyze(self):
        if self.video is None or self.job or self.closing:
            return
        options, video, output = self.analysis_options(), self.video, self.output
        auto_save, detailed = self.auto_save.isChecked(), self.detailed_output()
        request = self.brief_request()
        if options.mode == "all":
            count = self.t("{} imágenes aproximadamente").format(video.estimated_count) if video.estimated_count else self.t("Una imagen por fotograma")
            reply = QMessageBox.question(self, self.t("Todos los fotogramas"),
                                         self.t("Este modo guardará {}. Puede tardar y ocupar mucho espacio. ¿Continuar?").format(count))
            if reply != QMessageBox.StandardButton.Yes:
                return
        stale, self.stale = self.stale, []

        def work(runner, progress):
            for folder in stale:
                shutil.rmtree(folder, ignore_errors=True)
            runner.check()
            ffmpeg, _ = ffmpeg_tools()
            return analyze(video, options, output, ffmpeg, runner, progress)

        def ready(draft: Draft):
            if self.draft:
                self.stale.append(self.draft.folder)
            self.draft = draft
            self.saved_package = None
            self.exported = None
            self.cache.reset(draft)
            if draft.frames:
                self.drop.set_preview(draft.image(draft.frames[len(draft.frames) // 2]))
            self.set_page(2)
            self.scenes.blockSignals(True)
            self.scenes.setRange(0, len(draft.scenes))
            self.scenes.setValue(0)
            self.scenes.blockSignals(False)
            self.refresh_table()
            self.refresh_zip()
            self.show_analysis_status(draft)
            self.tool_detail.show()
            self.progress_bar.setValue(100)
            self.update_guidance()
            if auto_save:
                self.status("Análisis listo. Revisa los fotogramas si quieres ajustar la selección.", "success")
            else:
                self.status(self.delivery_instruction(), "success")
            if auto_save and not self.closing:
                chosen = ExportOptions(transcript=draft.options.transcript)
                QTimer.singleShot(0, lambda: self.export_draft(chosen if detailed else None, request))

        self.set_page(2)
        self.start(work, ready, "Preparando el análisis…")

    def show_analysis_status(self, draft: Draft):
        status = f"OCR: {progress_text(self.language, draft.ocr_status)}"
        if draft.detected_language:
            status += " · " + OCR_LANGUAGES[draft.detected_language]
        elif draft.ocr_model == DEFAULT_OCR:
            status += " · " + self.t("Español, inglés y francés")
        if draft.options.ocr:
            status += f" · {draft.ocr_backend}"
        if self.audio_applicable() or draft.options.transcript:
            status += f"\nAudio: {progress_text(self.language, draft.transcript_status)}"
            if draft.options.transcript:
                status += f" · {draft.audio_backend}"
        if draft.options.automatic_summary:
            status += f"\nQwen3-VL-4B · {draft.visual_backend} · {len(draft.summaries)}"
            if draft.summary_error:
                status += f" · {draft.summary_error}"
        elif draft.options.visual:
            status += f"\nSmolVLM2 · {sum(bool(frame.visual_suggestion) for frame in draft.frames)} / {draft.visual_attempts}"
        self.tool_detail.setText(status)

    def refresh_table(self, index: int | None = None):
        if self.draft:
            draft = self.draft
            self.model.show_scene(draft.frames, self.scenes.value(), draft.excluded_frames, draft)
            self.refresh_count()
            row = bisect_left(draft.frames, index, key=lambda frame: frame.index) - self.model.first if index is not None else 0
            if 0 <= row < self.model.rowCount():
                self.table.setCurrentIndex(self.model.index(row, 0))
                self.table.selectRow(row)
                self.table.scrollTo(self.model.index(row, 0))
                self.filmstrip.scrollTo(self.model.index(row, 0))
            else:
                self.preview()
        else:
            self.model.show_scene([])
            self.frame_summary.setText(self.t("Sin fotogramas"))
            self.preview()
        self.update_actions()

    def inspect_zip(self, index):
        if not index.isValid() or self.job or not self.draft:
            return
        frame = self.zip_model.frames[index.row()]
        self.scenes.blockSignals(True)
        self.scenes.setValue(0)
        self.scenes.blockSignals(False)
        self.refresh_table(frame.index)

    def refresh_zip(self, *_):
        if self.timeline.currentIndex() != 2 or not self.draft or self.detailed_output():
            return
        self.zip_model.show_scene([])
        self.timeline.setTabText(2, self.t("ZIP para IA"))
        if self.zip_job:
            self.zip_pending = True
            self.zip_job.runner.cancel()
            return
        draft = self.draft
        snapshot = replace(draft, frames=list(draft.frames), excluded_frames=set(draft.excluded_frames),
                           pinned_frames=set(draft.pinned_frames), storyboard_extra=set(draft.storyboard_extra))
        if not snapshot.frames or len(snapshot.excluded_frames) == len(snapshot.frames):
            return
        job = Job(lambda runner, _: select_captures(snapshot, runner), self)
        self.zip_job = job
        self.update_actions()
        job.finished.connect(self.zip_ready)
        job.start()

    def zip_ready(self):
        job = self.zip_job
        self.zip_job = None
        job.deleteLater()
        if self.zip_pending:
            self.zip_pending = False
            self.refresh_zip()
        elif not job.error and self.draft and self.timeline.currentIndex() == 2 and not self.closing:
            self.zip_model.show_scene(job.result, draft=self.draft)
            self.timeline.setTabText(2, f"{self.t('ZIP para IA')}  ·  {len(job.result)}")
            self.highlight_zip_frame()
            self.update_actions()
        elif job.error and not isinstance(job.error, Cancelled):
            self.status(self.error_message(job.error), "error")

    def highlight_zip_frame(self):
        frame = self.selected_frame()
        if not frame or self.timeline.currentIndex() != 2:
            return
        for row, item in enumerate(self.zip_model.frames):
            if item.index == frame.index:
                self.zip_strip.setCurrentIndex(self.zip_model.index(row, 0))
                return
        self.zip_strip.setCurrentIndex(QModelIndex())
        self.zip_strip.clearSelection()

    def choose_captures(self):
        if not self.draft or self.job or self.zip_job:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("Elegir capturas…"))
        dialog.resize(780, 480)
        layout = QVBoxLayout(dialog)
        view = QListView()
        view.setObjectName("filmstrip")
        view.setViewMode(QListView.ViewMode.IconMode)
        view.setMovement(QListView.Movement.Static)
        view.setResizeMode(QListView.ResizeMode.Adjust)
        view.setGridSize(QSize(146, 114))
        view.setLayoutMode(QListView.LayoutMode.Batched)
        view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        view.setItemDelegate(FilmstripDelegate(view))
        model = FrameModel(self)
        current = {frame.index for frame in self.zip_model.frames}
        candidates = [frame for frame in self.draft.frames if frame.index not in current]
        model.show_scene(candidates, draft=self.draft)
        view.setModel(model)
        layout.addWidget(view)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("Cancelar"))
        add = actions.addButton(self.t("Añadir al ZIP"), QDialogButtonBox.ButtonRole.AcceptRole)
        add.setEnabled(False)
        view.selectionModel().selectionChanged.connect(lambda: add.setEnabled(bool(view.selectedIndexes())))
        actions.accepted.connect(dialog.accept)
        actions.rejected.connect(dialog.reject)
        layout.addWidget(actions)
        if dialog.exec():
            selected = [candidates[index.row()] for index in view.selectedIndexes()]
            if selected:
                self.edit_package(current | {frame.index for frame in selected}, selected)
        model.deleteLater()
        dialog.deleteLater()

    def remove_from_zip(self):
        index = self.zip_strip.currentIndex()
        if not self.remove_button.isEnabled() or not index.isValid():
            return
        remaining = list(self.zip_model.frames)
        removed = remaining.pop(index.row())
        self.draft.pinned_frames.discard(removed.index)
        self.edit_package({frame.index for frame in remaining}, [])
        if remaining:
            self.refresh_table(remaining[min(index.row(), len(remaining) - 1)].index)

    def edit_package(self, selection, added):
        draft = self.draft
        draft.zip_selection = selection
        for frame in added:
            draft.excluded_frames.discard(frame.index)
            draft.pinned_frames.add(frame.index)
        self.refresh_count()
        self.refresh_zip()
        self.ruler.update()
        self.export_draft(None, update=True)

    def current_index(self):
        if not self.draft:
            return None
        if self.scrub_index is not None:
            return self.scrub_index
        frame = self.selected_frame()
        return frame.index if frame else None

    def hover_time(self, seconds):
        if self.draft and not self.job:
            self.scrub(nearest(self.draft.times, seconds, 0, len(self.draft.times)))

    def jump_time(self, seconds):
        self.hover_time(seconds)
        self.fixed_index = self.scrub_index

    def step_time(self, delta):
        if self.draft and not self.job:
            position = self.current_index() or 0
            self.fixed_index = max(0, min(len(self.draft.times) - 1, position + delta))
            self.scrub(self.fixed_index)

    def leave_time(self):
        if self.job or self.scrub_index is None:
            return
        if self.fixed_index is None:
            self.preview()
        else:
            self.scrub(self.fixed_index)

    def scrub(self, index):
        if index == self.scrub_index:
            return
        self.scrub_index = index
        self.ruler.update()
        self.timecode.setText(clock(self.draft.times[index]))
        self.frame_detail.setText(f"#{index + 1} / {len(self.draft.times)}")
        self.frame_detail.setToolTip(self.timecode.text())
        self.monitor.boxes = []
        self.read_capture.hide()
        self.suggestion.hide()
        self.describe_frame.hide()
        self.ocr_text.clear()
        self.ocr_text.setPlaceholderText(self.t("Selecciona una captura para revisar el OCR."))
        self.ocr_badge.hide()
        self.open_button.setEnabled(False)
        self.copy_text.setEnabled(False)
        self.ocr_boxes.setEnabled(False)
        self.visual_note.setEnabled(False)
        self.include_capture.setEnabled(False)
        self.remove_button.setEnabled(False)
        self.pin_button.setEnabled(index not in self.draft.pinned_frames and
                                   (self.timeline.currentIndex() != 2 or (
                                       not self.zip_job and all(f.index != index for f in self.zip_model.frames)
                                   )))
        self.cache.request(index)

    def show_scrub(self, index, image):
        if index != self.scrub_index or not self.draft:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(image):
            self.monitor.path = None
            for widget in self.monitor.empty:
                widget.hide()
            self.monitor.pixmap = pixmap
            self.monitor.update()
            self.monitor.setAccessibleDescription(clock(self.draft.times[index]))

    def scrub_error(self, message):
        self.preview()
        self.status(message, "error")

    def pin_current(self):
        index = self.current_index()
        if index is not None and not self.job and self.pin_button.isEnabled():
            self.add_at(self.draft.times[index], pin=True)

    def refresh_count(self):
        draft = self.draft
        if draft:
            count = len(draft.frames) - len(draft.excluded_frames)
            skipped = " · " + self.t("{} vacías omitidas").format(draft.removed_blank) if draft.removed_blank else ""
            self.update_package()
            scenes = len(draft.scenes)
            scene_label = self.t("Escena" if scenes == 1 else "Escenas")
            frame_count = self.t("1 captura") if count == 1 else self.t("{} capturas").format(count)
            self.frame_summary.setText(f"{clock(draft.video.duration)}   ·   {scenes} {scene_label}   ·   {frame_count}{skipped}")

    def selected_frame(self) -> Frame | None:
        row = self.table.currentIndex().row()
        if self.draft and 0 <= row < self.model.rowCount():
            return self.model.frames[self.model.first + row]
        return None

    def preview(self, *_):
        if self.scrub_index is not None:
            self.monitor.path = None
        self.scrub_index = self.fixed_index = None
        self.cache.request(None)
        frame = self.selected_frame()
        if frame and self.draft:
            scene = self.draft.scenes[frame.scene - 1]
            detail = f"{self.t('Escena')} {frame.scene:04} · {clock(scene.start)} – {clock(scene.end)}"
            self.highlight_zip_frame()
            self.timecode.setText(clock(frame.time))
            self.frame_detail.setText(detail)
            self.ruler.update()
            self.frame_detail.setToolTip(detail)
            self.monitor.show_image(self.draft.image(frame), f"{self.t('Escena')} {frame.scene}, {clock(frame.time)}")
            uncertain = {line.text for line in frame.text_lines if line.uncertain or frame.model_conflict}
            self.ocr_text.setPlainText("\n".join(
                line + " [?]" if line in uncertain else line for line in frame.ocr.splitlines()))
            code = self.draft.detected_language or self.draft.ocr_model
            name = self.t("Español, inglés y francés") if code == DEFAULT_OCR else OCR_LANGUAGES.get(code, "")
            self.ocr_badge.setText(name)
            self.ocr_badge.setVisible(bool(code))
            self.ocr_text.setPlaceholderText(self.t(
                "El OCR estaba desactivado en este análisis." if not self.draft.options.ocr
                else self.t("Reconocer texto (OCR)") if not frame.ocr_checked and self.draft.options.mode == "all"
                else "No se encontró texto legible en esta captura."
            ))
        else:
            self.frame_detail.setText(self.t("Selecciona un fotograma para verlo en el visor."))
            self.frame_detail.setToolTip("")
            self.monitor.show_image(None)
            self.ocr_text.clear()
            self.ocr_badge.hide()
            self.ocr_text.setPlaceholderText(self.t("Selecciona una captura para revisar el OCR."))
        self.update_boxes()
        self.include_capture.blockSignals(True)
        self.include_capture.setChecked(bool(frame and self.draft and frame.index not in self.draft.excluded_frames))
        self.include_capture.blockSignals(False)
        self.suggestion.setVisible(bool(frame and frame.visual_suggestion))
        if frame and frame.visual_suggestion:
            self.suggestion.setText(f"SmolVLM2 [?] · {self.t('Ver captura.')}\n{frame.visual_suggestion}")
        action = "Editar descripción…" if frame and frame.visual_note else "Añadir descripción…"
        if frame and frame.visual_suggestion and not frame.visual_note:
            action = "Revisar sugerencia…"
        self.visual_note.setText(self.t(action))
        self.visual_note.setToolTip(frame.visual_note if frame else "")
        self.update_actions()

    def change_inclusion(self, included: bool):
        frame = self.selected_frame()
        draft = self.draft
        if not frame or not draft:
            return
        selection = draft.zip_selection if not self.detailed_output() else None
        if not included and selection is not None and selection - draft.excluded_frames == {frame.index}:
            self.include_capture.blockSignals(True)
            self.include_capture.setChecked(True)
            self.include_capture.blockSignals(False)
            return
        if included:
            draft.excluded_frames.discard(frame.index)
        else:
            draft.excluded_frames.add(frame.index)
            draft.pinned_frames.discard(frame.index)
        row = self.table.currentIndex().row()
        self.model.dataChanged.emit(self.model.index(row, 0), self.model.index(row, 3), [Qt.ItemDataRole.DisplayRole])
        self.refresh_count()
        self.refresh_zip()
        self.ruler.update()
        self.update_actions()
        if selection is not None and frame.index in selection:
            self.export_draft(None, update=True)

    def download_visual_model(self):
        from .visual_download import install

        message = self.t("Se descargarán 3,33 GB de Hugging Face. El análisis se hará en este equipo sin subir vídeos. ¿Continuar?")
        if QMessageBox.question(self, self.t("Resumen automático"), message) == QMessageBox.StandardButton.Yes:
            self.start(install, self.model_ready, "Descargando modelo visual…")

    def model_ready(self, _):
        self.model_download.hide()
        self.automatic_summary.show()
        self.automatic_summary.setChecked(True)
        self.status("Modelo visual listo.")

    def toggle_automatic_summary(self, enabled):
        if enabled:
            self.visual_model.setChecked(False)

    def doubtful_frames(self):
        if not self.draft:
            return []
        draft = self.draft
        selection = draft.zip_selection
        if selection is None and self.saved_package and not self.detailed_output():
            selection = draft.saved_indices
        return [f for f in draft.frames if f.needs_review and f.index not in draft.excluded_frames
                and (selection is None or f.index in selection)]

    def review_doubts(self):
        draft = self.draft
        frames = self.doubtful_frames()
        if not draft or not frames or self.job:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("Revisar dudas"))
        dialog.resize(880, 630)
        layout = QVBoxLayout(dialog)
        columns = QHBoxLayout()
        listing = QListWidget()
        listing.setMaximumWidth(185)
        columns.addWidget(listing)
        preview = QLabel()
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setMinimumSize(260, 220)
        preview.setCursor(Qt.CursorShape.PointingHandCursor)
        preview.setToolTip(self.t("Ampliar imagen"))

        def enlarge(event):
            if listing.currentRow() >= 0:
                frame = frames[listing.currentRow()]
                ImageDialog(dialog, draft.image(frame, full=draft.options.full), frame).exec()

        preview.mousePressEvent = enlarge
        columns.addWidget(preview, 1)
        layout.addLayout(columns, 1)
        text = QPlainTextEdit()
        text.setMaximumHeight(105)
        layout.addWidget(label(self.t("Texto visible")))
        layout.addWidget(text)
        description = QPlainTextEdit()
        description.setMaximumHeight(100)
        layout.addWidget(label(self.t("Descripción de la captura")))
        layout.addWidget(description)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        actions.rejected.connect(dialog.reject)
        confirm = actions.addButton(self.t("Confirmar y continuar"), QDialogButtonBox.ButtonRole.ActionRole)
        layout.addWidget(actions)
        changed = False

        def show(index):
            if index < 0:
                return
            frame = frames[index]
            image = QPixmap(str(draft.image(frame)))
            preview.setPixmap(image.scaled(560, 270, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
            text.setPlainText(frame.ocr)
            description.setPlainText(frame.model_conflict or frame.visual_note)

        def save():
            nonlocal changed
            index = listing.currentRow()
            if index < 0:
                return
            frame = frames[index]
            frame.correct_text(text.toPlainText())
            if frame.model_conflict:
                draft.summaries = [replace(section, text=description.toPlainText().strip())
                                   if frame.index in section.indices else section for section in draft.summaries]
                draft.summaries = [section for section in draft.summaries if section.text]
                draft.overview = ""
                for other in draft.frames:
                    if other.model_conflict == frame.model_conflict and other.scene == frame.scene:
                        other.model_conflict = ""
                frame.model_conflict = ""
                draft.overview_uses_audio = False
            else:
                frame.visual_note = description.toPlainText().strip()
            changed = True
            frames[:] = [f for f in frames if f.needs_review]
            listing.clear()
            for item in frames:
                listing.addItem(clock(item.time))
            if frames:
                listing.setCurrentRow(min(index, len(frames) - 1))
            else:
                dialog.accept()

        for frame in frames:
            listing.addItem(clock(frame.time))
        listing.currentRowChanged.connect(show)
        confirm.clicked.connect(save)
        listing.setCurrentRow(0)
        dialog.exec()
        dialog.deleteLater()
        if changed:
            self.refresh_table()
            self.preview()
            self.update_actions()
            if self.saved_package and not self.detailed_output():
                # Keep the exported images stable when a corrected line changes the OCR ranking.
                if draft.saved_indices is not None and draft.zip_selection is None:
                    draft.zip_selection = set(draft.saved_indices) - draft.excluded_frames
                self.export_draft(None, self.saved_request, update=True)

    def show_summary(self):
        if not self.draft or not self.draft.summaries:
            return
        draft = self.draft
        entries = [(frame, frame.filename) for frame in draft.frames if frame.index not in draft.excluded_frames
                   and (draft.zip_selection is None or frame.index in draft.zip_selection)]
        summary = summary_for(draft, entries, draft.options.transcript)
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("Resumen automático"))
        dialog.resize(740, 550)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(summary_markdown(summary, self.language).replace("**", "").replace("## ", ""))
        layout.addWidget(text)
        dialog.exec()
        dialog.deleteLater()

    def describe_current(self):
        frame = self.selected_frame()
        draft = self.draft
        if not draft or not frame or self.job or self.scrub_index is not None:
            return
        options = self.analysis_options()

        def work(runner, progress):
            return suggest(draft.image(frame, full=draft.options.full), runner, options)

        def done(text):
            draft.visual_attempts += 1
            frame.visual_suggestion = text
            self.preview()
            self.status("Revisa las sugerencias antes de incluirlas en el ZIP." if text else "Sin descripción fiable.")

        self.start(work, done, "SmolVLM2")

    def edit_visual_note(self):
        frame = self.selected_frame()
        if not frame:
            return
        text, accepted = QInputDialog.getMultiLineText(
            self, self.t("Descripción de la captura"), f"{self.t('Escena')} {frame.scene:04} · {clock(frame.time)}",
            frame.visual_note or frame.visual_suggestion,
        )
        if accepted:
            frame.visual_note = text.strip()
            frame.visual_suggestion = ""
            self.refresh_zip()
            if self.timeline.currentIndex() == 2 or (self.saved_package and not self.detailed_output()):
                self.export_draft(None, update=True)
            self.preview()

    def update_boxes(self, *_):
        frame = self.selected_frame()
        self.monitor.boxes = frame.text_lines if frame and self.ocr_boxes.isChecked() else []
        self.monitor.update()

    def recognize_selected(self):
        frame = self.selected_frame()
        if frame and self.draft and not self.job:
            draft = self.draft

            def work(runner, progress):
                recognize(draft, [frame], runner, progress)

            def done(_):
                self.show_analysis_status(draft)
                self.preview()
                if self.timeline.currentIndex() == 2:
                    self.export_draft(None, update=True)

            self.start(work, done, "Reconocer texto (OCR)")

    def copy_ocr(self):
        frame = self.selected_frame()
        if frame and frame.ocr:
            QApplication.clipboard().setText(frame.ocr)
            self.status("Texto de la captura copiado.", "success")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "nav_buttons") and hasattr(self, "pages"):
            self.update_navigation()
        if hasattr(self, "setup_columns"):
            direction = QBoxLayout.Direction.LeftToRight if self.width() >= 960 else QBoxLayout.Direction.TopToBottom
            self.setup_columns.setDirection(direction)
            self.settings_columns.setDirection(direction)

        if not hasattr(self, "review_views"):
            return
        self.arrange_review()
        compact = self.height() < 710
        grid = QSize(116, 83) if compact else QSize(156, 114)
        self.filmstrip.setGridSize(grid)
        self.zip_strip.setGridSize(grid)
        self.timeline.setMaximumHeight(120 if compact else 167)
        self.ruler.setFixedHeight(46 if compact else 82)
        self.review_split.setSizes([self.height(), self.ruler.height(), 120 if compact else 167])
        self.frame_summary.setVisible(self.width() >= 1050)
        self.frame_detail.setVisible(self.draft is not None and self.width() >= 1050)

        self.ruler.setVisible(self.draft is not None)

    def arrange_review(self):
        wide = self.width() >= 960 or self.draft is None
        if wide and self.review_views.currentWidget() is self.compact_review:
            self.compact_review.clear()
            self.review.addWidget(self.monitor)
            self.review.addWidget(self.inspector)
            self.review.setStretchFactor(0, 1)
            self.review.setSizes([1000, 336])
            self.review_views.setCurrentWidget(self.review)
        elif not wide and self.review_views.currentWidget() is self.review:
            self.compact_review.addTab(self.monitor, self.t("Imagen"))
            self.compact_review.addTab(self.inspector, self.t("Texto visible"))
            self.review_views.setCurrentWidget(self.compact_review)
        if self.review_views.currentWidget() is self.review:
            self.inspector.setVisible(self.draft is not None)

    def add_dialog(self):
        draft = self.draft
        if not draft or self.job:
            return
        selected = self.selected_frame()
        start = max(0, selected.time) if selected else 0
        time, ok = QInputDialog.getDouble(
            self, self.t("Añadir un fotograma al storyboard"), self.t("Tiempo en segundos desde el inicio del vídeo"),
            start, 0, draft.video.duration, 3, step=0.5,
        )
        if ok:
            self.add_at(time, pin=True)

    def add_at(self, time, *, pin):
        draft = self.draft
        if not draft or self.job:
            return

        def work(runner, progress):
            ffmpeg, _ = ffmpeg_tools()
            return add_frame(draft, time, ffmpeg, runner, progress)

        def added(frame: Frame):
            if pin:
                draft.pinned_frames.add(frame.index)
                draft.excluded_frames.discard(frame.index)
            self.scenes.blockSignals(True)
            self.scenes.setValue(0)
            self.scenes.blockSignals(False)
            self.refresh_table(frame.index)
            self.show_analysis_status(draft)
            self.tool_detail.show()
            self.progress_bar.setValue(100)
            self.status(f"Fotograma disponible en el storyboard · {clock(frame.time)}.", "success")
            if pin and not self.detailed_output() and (self.timeline.currentIndex() == 2 or draft.zip_selection is not None):
                selection = draft.zip_selection
                if selection is None:
                    selection = {f.index for f in self.zip_model.frames}
                self.edit_package(selection | {frame.index}, [frame])
                return
            if pin and self.auto_save.isChecked() and not self.closing:
                options = self.last_export if self.detailed_output() else None
                if self.detailed_output() and options is None:
                    options = ExportOptions(transcript=draft.options.transcript)
                if options is not None:
                    options = replace(options, zip=True, frames=True)
                QTimer.singleShot(0, lambda: self.export_draft(options, update=options is None))

        self.start(work, added, "Buscando el fotograma más cercano…")

    def open_frame(self):
        frame = self.selected_frame()
        if frame and self.draft:
            path = self.draft.image(frame, full=self.draft.options.full)
            if path.is_file():
                ImageDialog(self, path, frame).exec()
            else:
                self.status("No se encontró la imagen del fotograma.", "error")

    def open_folder(self):
        if self.exported:
            self.open_path(self.exported)

    def open_path(self, path: Path):
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.status("Windows no pudo abrir el archivo o la carpeta.", "error")

    def copy_brief(self):
        if self.saved_request:
            QApplication.clipboard().setText(copy_message(self.saved_request))
            self.status("Mensaje copiado", "success")

    def reopen_analysis(self):
        path = QFileDialog.getExistingDirectory(self, self.t("Abrir análisis…"), str(self.output))
        if not path:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("Abrir análisis…"))
        dialog.resize(560, 320)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(Path(path).name, "detail", True))
        purpose = Select()
        for key, title in PURPOSES.items():
            purpose.addItem(self.t(title), key)
        layout.addWidget(purpose)
        goal = QPlainTextEdit()
        layout.addWidget(goal)
        purpose.currentIndexChanged.connect(lambda: goal.setPlainText(self.t(DEFAULT_GOALS[purpose.currentData()])))
        goal.setPlainText(self.t(DEFAULT_GOALS[purpose.currentData()]))
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        actions.rejected.connect(dialog.reject)
        save = actions.addButton(self.t("Guardar carpeta"), QDialogButtonBox.ButtonRole.AcceptRole)
        save.clicked.connect(dialog.accept)
        layout.addWidget(actions)
        if not dialog.exec():
            dialog.deleteLater()
            return
        request = BriefRequest(purpose.currentData(), goal.toPlainText().strip()[:450], True, self.language)
        dialog.deleteLater()
        output = self.output

        def work(runner, progress):
            folder = reopen_package(Path(path), output, request, runner, progress)
            return SavedPackage.record(folder)

        def done(package):
            self.saved_package = package
            self.saved_request = request
            self.exported = package.folder
            self.last_export = None
            self.folder_button.setToolTip(str(package.archive))
            self.status(f"{self.t('ZIP para IA')} · {package.archive.name}", "success")

        self.start(work, done, "Preparando la exportación…")

    def export_dialog(self):
        draft = self.draft
        if not draft or self.job or self.closing:
            return
        if not self.detailed_output():
            self.export_draft(None)
            return
        dialog = ExportDialog(self, draft)
        if dialog.exec():
            self.export_draft(dialog.options())

    def export_draft(self, options: ExportOptions | None, request: BriefRequest | None = None, *, update=False):
        draft = self.draft
        if not draft or self.job or self.closing:
            return
        request = request or self.brief_request()
        try:
            destination = local_path(self.output)
        except AnalysisError as error:
            self.status(str(error), "error")
            return

        previous = self.saved_package if update and self.saved_package and self.saved_package.folder.parent == destination else None

        def exported(result):
            path, self.saved_package = result
            self.saved_request = request if self.saved_package else None
            self.last_export = options
            self.exported = path
            self.progress_bar.setValue(100)
            message = "Carpeta y ZIP listos para ChatGPT y Codex" if options is None else "Exportación completada"
            if options is None:
                files = self.saved_package.files
                size = files[self.saved_package.archive.name][1]
                count = sum(name.endswith(".jpg") for name in files)
                size_text = bytes_label(size) if size < 1024**2 else f"{size / 1024**2:.2f} MiB"
                message = f"{self.t('ZIP actualizado' if previous else 'ZIP para IA')}  ·  {self.t('{} capturas').format(count)}  ·  {size_text}"
            archive = self.saved_package.archive if options is None else path / "package.zip"
            if archive.is_file():
                message = f"{self.t(message)}  ·  {archive.name}"
            self.status(message, "success")
            self.folder_button.setToolTip(str(archive if options is None else path))

        def work(runner, progress):
            if options is None:
                path = prepare_handoff(draft, destination, runner, progress, request, previous=previous)
                return path, SavedPackage.record(path)
            return export(draft, destination, options, runner, progress, language=request.language), None

        self.start(work, exported, "Actualizando ZIP…" if previous else "Preparando la exportación…")

    def update_actions(self):
        idle = self.job is None and not self.closing
        self.controls.setEnabled(idle)
        self.settings_page.setEnabled(idle)
        self.nav_buttons[0].setEnabled(idle)
        self.nav_buttons[1].setEnabled(idle)
        self.nav_buttons[2].setEnabled(self.draft is not None or self.pages.currentIndex() == 2)
        self.output_button.setEnabled(idle)
        self.auto_save.setEnabled(idle)
        self.auto_analyze.setEnabled(idle)
        self.output_profile.setEnabled(idle)
        self.brief_purpose.setEnabled(idle)
        self.brief_goal.setEnabled(idle)
        self.analyze_button.setVisible(self.draft is None or self.pages.currentIndex() != 2)
        self.analyze_button.setEnabled(idle and self.video is not None)
        self.analyze_button.setObjectName("primary" if self.draft is None else "secondary")
        self.analyze_button.setIcon(action_icon("play", self.draft is None))
        self.analyze_button.style().unpolish(self.analyze_button)
        self.analyze_button.style().polish(self.analyze_button)
        self.export_button.setVisible(self.draft is not None and self.pages.currentIndex() == 2)
        self.export_button.setEnabled(idle and bool(self.draft and len(self.draft.frames) > len(self.draft.excluded_frames)))
        self.reopen_button.setVisible(self.pages.currentIndex() == 0 and idle and not self.draft)
        self.copy_brief_button.setVisible(bool(self.saved_package and self.saved_request))
        self.copy_brief_button.setEnabled(idle)
        self.folder_button.setVisible(self.exported is not None)
        self.folder_button.setEnabled(idle and self.exported is not None)
        self.cancel_button.setVisible(not idle and not self.closing)
        self.progress_bar.setVisible(self.job is not None)
        self.cancel_button.setEnabled(bool(self.job and not self.job.runner.cancelled.is_set()))
        index = self.current_index()
        self.pin_button.setEnabled(idle and index is not None and index not in self.draft.pinned_frames)
        self.add_button.setEnabled(idle and self.draft is not None)
        self.scenes.setEnabled(idle and self.draft is not None)
        self.table.setEnabled(idle and self.draft is not None)
        self.filmstrip.setEnabled(idle and self.draft is not None)
        self.monitor.setEnabled(idle or self.draft is not None)
        self.arrange_review()
        has_draft = self.draft is not None
        self.timeline.setVisible(has_draft)
        self.timeline.setTabVisible(2, has_draft and not self.detailed_output())
        self.zip_strip.setEnabled(idle and has_draft)
        editing = has_draft and self.timeline.currentIndex() == 2 and not self.detailed_output()
        self.remove_button.setVisible(editing)
        self.pick_capture.setVisible(editing)
        self.remove_button.setEnabled(idle and self.zip_model.rowCount() > 1 and
                                      self.zip_strip.currentIndex().isValid() and self.scrub_index is None)
        self.pick_capture.setEnabled(idle and not self.zip_job and bool(self.draft and len(self.draft.frames) > self.zip_model.rowCount()))
        self.add_button.setVisible(not editing)
        self.scenes.setVisible(not editing)
        self.scene_label.setVisible(not editing)
        self.include_capture.setVisible(not editing)
        if editing:
            self.pin_button.setEnabled(idle and not self.zip_job and index is not None and
                                       all(frame.index != index for frame in self.zip_model.frames))
        self.ruler.setVisible(has_draft)
        self.ruler.setEnabled(idle and has_draft)
        self.timecode.setVisible(has_draft)
        self.frame_detail.setVisible(has_draft and self.width() >= 1050)
        self.capture_actions.setVisible(has_draft)
        if not has_draft:
            self.monitor.title.setText(self.t("Procesando vídeo…" if self.job else "Vídeo preparado" if self.video else "De vídeo a contexto."))
            self.monitor.subtitle.setText(self.t("Consulta el progreso de la tarea en la barra inferior." if self.job else "Selecciona el objetivo o pulsa Analizar vídeo." if self.video else "Importa un vídeo para convertirlo en capturas, texto\ny una referencia lista para tu IA."))
        self.update_notice.setEnabled(idle and not self.zip_job)
        self.language_menu.setEnabled(idle)
        frame = self.selected_frame()
        self.open_button.setEnabled(idle and self.scrub_index is None and frame is not None)
        self.read_capture.setVisible(bool(frame and self.draft.options.ocr and not frame.ocr_checked
                                          and self.scrub_index is None and self.draft.options.mode == "all"))
        self.read_capture.setEnabled(idle)
        self.copy_text.setEnabled(idle and self.scrub_index is None and bool(frame and frame.ocr))
        self.ocr_boxes.setEnabled(self.scrub_index is None and bool(frame and frame.text_lines))
        self.include_capture.setEnabled(idle and self.scrub_index is None and frame is not None)
        self.visual_note.setEnabled(idle and self.scrub_index is None and frame is not None)
        self.describe_frame.setVisible(bool(frame and self.scrub_index is None and self.visual_model.isChecked()
                                            and not frame.visual_suggestion))
        self.describe_frame.setEnabled(idle)
        doubts = len(self.doubtful_frames())
        self.doubts_button.setVisible(bool(doubts))
        self.doubts_button.setEnabled(idle)
        self.doubts_button.setText(f"{self.t('Revisar dudas')} · {doubts}")
        self.summary_button.setVisible(bool(self.draft and self.draft.summaries))
        self.summary_button.setEnabled(idle)

    def check_updates(self, manual=False):
        if self.update_check or self.closing:
            return
        job = Job(lambda *_: updates.check(), self)
        self.update_check = job
        self.update_button.setEnabled(False)
        self.update_button.setText(self.t("Buscando actualizaciones…"))
        job.finished.connect(lambda: self.checked_updates(job, manual))
        job.start()

    def checked_updates(self, job, manual):
        self.update_check = None
        job.deleteLater()
        self.update_button.setEnabled(True)
        self.update_button.setText(self.t("Buscar actualizaciones"))
        if self.closing:
            return
        if job.error:
            if manual:
                self.status("No se pudo consultar GitHub. Inténtalo más tarde.", "warning")
        elif job.result:
            self.pending_update = job.result
            self.update_notice.setText(self.t("Actualizar a {}").format(job.result.version))
            self.update_notice.show()
            if manual or (not self.job and not self.draft and not self.zip_job
                          and self.prompted_version != job.result.version):
                self.prompted_version = job.result.version
                self.offer_update()
        elif manual:
            self.status("Ya tienes la última versión.", "success")

    def offer_update(self):
        update = self.pending_update
        if not update or self.job or self.zip_job:
            return
        if self.draft and not self.exported:
            self.status("Guarda el análisis antes de actualizar.", "warning")
            return
        dialog = UpdateDialog(self, update)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    def download_update(self, dialog: UpdateDialog):
        self.update_dialog = dialog
        update, progress = dialog.update_info, dialog.transfer.emit
        self.start(lambda runner, _: updates.stage(update, runner, progress),
                   self.install_update, "Descargando actualización…")

    def install_update(self, package):
        dialog = self.update_dialog
        if self.closing:
            package.unlink(missing_ok=True)
            return
        dialog.heading.setText(self.t("Reiniciando la aplicación…"))
        self.status("Reiniciando la aplicación…")
        dialog.later.setEnabled(False)
        try:
            updates.launch(dialog.update_info)
        except OSError as error:
            package.unlink(missing_ok=True)
            self.status(str(error), "error")
            return
        self.close()

    def start(self, fn: Callable, success: Callable, message: str):
        if self.job:
            return
        job = Job(fn, self)
        self.job = job
        self.progress_bar.setValue(0)
        self.status(message)
        job.progress.connect(self.advance)
        job.finished.connect(lambda: self.finish(job, success))
        self.update_actions()
        job.start()

    def advance(self, value: int, message: str):
        if self.job and not self.job.runner.cancelled.is_set():
            self.progress_bar.setValue(value)
            self.status(message)
            self.status_label.setText(f"{self.status_label.text()}  {value} %")

    def finish(self, job: Job, success: Callable):
        self.job = None
        job.deleteLater()
        error = job.error
        if self.update_dialog and not error and job.runner.cancelled.is_set():
            job.result.unlink(missing_ok=True)
            error = Cancelled()
        if not error:
            success(job.result)
        else:
            self.progress_bar.setValue(0)
            if isinstance(error, Cancelled):
                self.status("Tarea cancelada.", "warning")
            else:
                self.status(self.error_message(error), "error")
        if self.update_dialog:
            self.update_dialog.done(QDialog.DialogCode.Rejected if error else QDialog.DialogCode.Accepted)
            self.update_dialog = None
        self.update_actions()
        if self.closing and not self.allow_close:
            self.clear_and_close()

    @staticmethod
    def error_message(error: Exception) -> str:
        if isinstance(error, PermissionError):
            return "Windows denegó el acceso. Revisa el archivo y los permisos de la carpeta de salida."
        if isinstance(error, OSError) and error.errno == errno.ENOSPC:
            return "Espacio insuficiente. Selecciona una unidad con más espacio libre."
        lines = [line.strip() for line in str(error).splitlines() if line.strip()]
        text = " ".join(lines[-3:])[:400] or type(error).__name__
        if isinstance(error, AnalysisError):
            if any(term in text.lower() for term in ("invalid data", "moov atom", "format ", "error while decoding")):
                return f"FFmpeg no pudo leer el vídeo. Revisa si el formato es compatible o el archivo está dañado. {text}"
            if "no space left" in text.lower():
                return "Espacio insuficiente en la unidad de salida."
        return text

    def cancel(self):
        if self.job:
            self.job.runner.cancel()
            self.status("Cancelando y limpiando archivos temporales…", "warning")
            self.update_actions()

    def clear_and_close(self):
        folders, self.stale = self.stale, []
        if self.draft:
            folders.append(self.draft.folder)
            self.draft = None

        def clean(_, __):
            for folder in folders:
                shutil.rmtree(folder, ignore_errors=True)

        def done(_):
            self.allow_close = True
            self.close()

        self.start(clean, done, "Cerrando y limpiando borradores…")

    def closeEvent(self, event):
        self.zip_pending = False
        if self.poster_job:
            self.poster_job.runner.cancel()
            self.poster_job.wait()
        if self.update_check:
            self.update_check.wait()
        if self.zip_job:
            self.zip_job.runner.cancel()
            self.zip_job.wait()
        self.cache.shutdown()
        if self.allow_close or (not self.job and not self.draft and not self.stale):
            event.accept()
            return
        event.ignore()
        if not self.closing:
            self.closing = True
            if self.job:
                self.cancel()
            else:
                self.clear_and_close()

    def showEvent(self, event):
        super().showEvent(event)
        if os.name == "nt" and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            dark = ctypes.c_int(1)
            hwnd = ctypes.c_void_p(int(self.winId()))
            dwm = ctypes.windll.dwmapi
            if dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark)) != 0:
                dwm.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(dark), ctypes.sizeof(dark))


def main():
    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VallsSolutions.SimplifyVideoAI")
    if getattr(sys, "frozen", False):
        for name in (".updater.exe", ".update-setup.exe", ".retired.exe"):
            try:
                (install_dir() / name).unlink(missing_ok=True)
            except OSError:
                pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setWindowIcon(QIcon(str(app_icon())))
    app.setStyle("Fusion")
    apply_theme(app)
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    window = Window(source)
    window.show()
    return app.exec()


def apply_theme(app: QApplication):
    palette = QPalette()
    for role, value in (
        (QPalette.ColorRole.Window, "#101214"), (QPalette.ColorRole.WindowText, "#eef2f5"),
        (QPalette.ColorRole.Base, "#12171c"), (QPalette.ColorRole.Text, "#eef2f5"),
        (QPalette.ColorRole.Button, "#262d34"), (QPalette.ColorRole.ButtonText, "#eef2f5"),
        (QPalette.ColorRole.Highlight, "#265375"), (QPalette.ColorRole.HighlightedText, "#ffffff"),
        (QPalette.ColorRole.PlaceholderText, "#96969e"),
    ):
        palette.setColor(role, QColor(value))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#84848a"))
    app.setPalette(palette)
    app.setStyleSheet(STYLE.replace("ASSET_ROOT", app_icon().parent.as_posix()))
