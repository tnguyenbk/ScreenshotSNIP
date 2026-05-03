"""
Annotation editor window with toolbar and drawing tools.
Tools: Pen, Arrow, Rectangle, Ellipse, Text, Highlight, Blur, Crop.
Supports undo/redo via command pattern.
"""

from enum import Enum
from typing import Optional
from dataclasses import dataclass, field

from PyQt5.QtCore import Qt, QPoint, QRect, QRectF, pyqtSignal, QSize
from PyQt5.QtGui import (
    QPixmap, QPainter, QColor, QPen, QBrush, QFont, QImage,
    QPainterPath, QIcon, QKeySequence, QPolygonF,
)
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QToolBar, QToolButton, QAction, QActionGroup,
    QLabel, QScrollArea, QVBoxLayout, QHBoxLayout, QComboBox,
    QSpinBox, QFileDialog, QStatusBar, QSizePolicy, QLineEdit,
    QButtonGroup, QFrame, QMenu, QColorDialog,
)

from PIL import Image
from pil_qt_bridge import pil_to_qpixmap, pil_to_qimage
from image_editor import apply_blur, crop_image, save_image
from app_settings import AppSettings
from app_theme import get_palette


# ─── Enums & Data ──────────────────────────────────────────────

class EditorTool(Enum):
    PEN = "pen"
    ARROW = "arrow"
    RECTANGLE = "rectangle"
    ELLIPSE = "ellipse"
    TEXT = "text"
    HIGHLIGHT = "highlight"
    BLUR = "blur"
    CROP = "crop"


@dataclass
class Annotation:
    """A single annotation drawn on the canvas."""
    tool: EditorTool
    color: QColor
    width: int
    points: list  # list of QPoint for pen/arrow, or [start, end] for shapes
    text: str = ""
    rect: Optional[QRect] = None  # for rect/ellipse/highlight/blur/text


# ─── Undo/Redo Commands ───────────────────────────────────────

class AnnotationHistory:
    """Stack-based undo/redo for annotations."""

    def __init__(self):
        self._undo_stack: list = []
        self._redo_stack: list = []
        self.on_changed = None  # callback

    def push(self, state: list):
        """Push a snapshot of annotations."""
        self._undo_stack.append([self._copy_annotation(a) for a in state])
        self._redo_stack.clear()
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._notify()

    def undo(self, current_state: list) -> Optional[list]:
        """Undo: save current → return previous."""
        if not self._undo_stack:
            return None
        self._redo_stack.append([self._copy_annotation(a) for a in current_state])
        state = self._undo_stack.pop()
        self._notify()
        return state

    def redo(self, current_state: list) -> Optional[list]:
        """Redo: save current → return next."""
        if not self._redo_stack:
            return None
        self._undo_stack.append([self._copy_annotation(a) for a in current_state])
        state = self._redo_stack.pop()
        self._notify()
        return state

    @property
    def can_undo(self):
        return len(self._undo_stack) > 0

    @property
    def can_redo(self):
        return len(self._redo_stack) > 0

    def _notify(self):
        if self.on_changed:
            self.on_changed()

    @staticmethod
    def _copy_annotation(a: Annotation) -> Annotation:
        return Annotation(
            tool=a.tool, color=QColor(a.color), width=a.width,
            points=[QPoint(p.x(), p.y()) for p in a.points],
            text=a.text,
            rect=QRect(a.rect) if a.rect else None,
        )


# ─── Canvas Widget ─────────────────────────────────────────────

class EditorCanvas(QWidget):
    """
    The drawing surface. Holds the base image + annotation list.
    All drawing is done via QPainter in paintEvent.
    """

    def __init__(self, image: Image.Image, parent=None):
        super().__init__(parent)
        self._base_image = image
        self._base_pixmap = self._pil_to_pixmap(image)

        # Annotations
        self.annotations: list[Annotation] = []
        self.history = AnnotationHistory()

        # Current drawing state
        self.current_tool = EditorTool.PEN
        self.current_color = QColor("#ff0000")
        self.current_width = 3

        # In-progress annotation
        self._drawing = False
        self._current_annotation: Optional[Annotation] = None

        # Text input
        self._text_edit: Optional[QLineEdit] = None

        # Crop state
        self._crop_rect: Optional[QRect] = None
        self._crop_ratio: Optional[float] = None  # None = free

        self.setFixedSize(self._base_pixmap.size())
        self.setMouseTracking(True)

    def set_base_image(self, image: Image.Image):
        """Replace the base image (used after crop/blur undo)."""
        self._base_image = image
        self._base_pixmap = self._pil_to_pixmap(image)
        self.setFixedSize(self._base_pixmap.size())
        self.update()

    def get_flattened_image(self) -> Image.Image:
        """Render base image + all annotations into a single PIL Image."""
        pixmap = QPixmap(self._base_pixmap.size())
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.drawPixmap(0, 0, self._base_pixmap)
        self._paint_annotations(painter, self.annotations)
        painter.end()

        qimage = pixmap.toImage().convertToFormat(QImage.Format_RGBA8888)
        width, height = qimage.width(), qimage.height()
        ptr = qimage.bits()
        ptr.setsize(width * height * 4)
        return Image.frombytes("RGBA", (width, height), bytes(ptr))

    # ─── Paint ────────────────────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Base image
        painter.drawPixmap(0, 0, self._base_pixmap)

        # Committed annotations
        self._paint_annotations(painter, self.annotations)

        # In-progress annotation
        if self._current_annotation:
            self._paint_single_annotation(painter, self._current_annotation)

        # Crop overlay
        if self._crop_rect and self.current_tool == EditorTool.CROP:
            self._paint_crop_overlay(painter)

        painter.end()

    def _paint_annotations(self, painter: QPainter, annotations: list[Annotation]):
        for ann in annotations:
            self._paint_single_annotation(painter, ann)

    def _paint_single_annotation(self, painter: QPainter, ann: Annotation):
        pen = QPen(ann.color, ann.width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        if ann.tool == EditorTool.PEN and len(ann.points) > 1:
            path = QPainterPath(ann.points[0])
            for pt in ann.points[1:]:
                path.lineTo(pt)
            painter.drawPath(path)

        elif ann.tool == EditorTool.ARROW and len(ann.points) == 2:
            self._draw_arrow(painter, ann.points[0], ann.points[1], ann.color, ann.width)

        elif ann.tool == EditorTool.RECTANGLE and ann.rect:
            painter.drawRect(ann.rect)

        elif ann.tool == EditorTool.ELLIPSE and ann.rect:
            painter.drawEllipse(ann.rect)

        elif ann.tool == EditorTool.HIGHLIGHT and ann.rect:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 0, 80))
            painter.drawRect(ann.rect)

        elif ann.tool == EditorTool.TEXT and ann.rect:
            font = QFont("Segoe UI", max(12, ann.width * 4))
            painter.setFont(font)
            painter.setPen(ann.color)
            painter.drawText(ann.rect, Qt.AlignLeft | Qt.TextWordWrap, ann.text)

        elif ann.tool == EditorTool.BLUR and ann.rect:
            # Blur is applied to base image, just draw the indicator border
            painter.setPen(QPen(QColor(255, 165, 0, 150), 1, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(ann.rect)

    def _draw_arrow(self, painter: QPainter, start: QPoint, end: QPoint,
                    color: QColor, width: int):
        """Draw a line with an arrowhead at the end."""
        import math
        painter.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))

        # Line
        painter.drawLine(start, end)

        # Arrowhead
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        angle = math.atan2(dy, dx)
        arrow_len = max(12, width * 4)
        arrow_angle = 0.4

        p1x = end.x() - arrow_len * math.cos(angle - arrow_angle)
        p1y = end.y() - arrow_len * math.sin(angle - arrow_angle)
        p2x = end.x() - arrow_len * math.cos(angle + arrow_angle)
        p2y = end.y() - arrow_len * math.sin(angle + arrow_angle)

        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        triangle = QPolygonF([
            end, QPoint(int(p1x), int(p1y)), QPoint(int(p2x), int(p2y)),
        ])
        painter.drawPolygon(triangle)

    def _paint_crop_overlay(self, painter: QPainter):
        """Dark overlay outside crop region, bright inside."""
        cr = self._crop_rect
        # Darken everything outside crop rect
        outer = QPainterPath()
        outer.addRect(QRectF(self.rect()))
        inner = QPainterPath()
        inner.addRect(QRectF(cr))
        overlay_path = outer - inner
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 120))
        painter.drawPath(overlay_path)

        # Crop border
        painter.setPen(QPen(QColor("white"), 2, Qt.DashLine))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(cr)

        # Rule of thirds grid
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
        for i in range(1, 3):
            x = cr.x() + cr.width() * i // 3
            y = cr.y() + cr.height() * i // 3
            painter.drawLine(x, cr.y(), x, cr.y() + cr.height())
            painter.drawLine(cr.x(), y, cr.x() + cr.width(), y)

        # Dimension label
        text = f"{cr.width()} × {cr.height()}"
        font = QFont("Segoe UI", 10)
        painter.setFont(font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text) + 12
        th = fm.height() + 6
        lx = cr.center().x() - tw // 2
        ly = cr.bottom() + 6
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 180))
        painter.drawRoundedRect(lx, ly, tw, th, 4, 4)
        painter.setPen(QColor("white"))
        painter.drawText(QRect(lx, ly, tw, th), Qt.AlignCenter, text)

    # ─── Mouse Events ─────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        pos = event.pos()
        tool = self.current_tool

        if tool == EditorTool.TEXT:
            self._start_text_input(pos)
            return

        # Save state for undo before starting
        self.history.push(self.annotations)

        if tool == EditorTool.PEN:
            self._current_annotation = Annotation(
                tool=tool, color=QColor(self.current_color),
                width=self.current_width, points=[pos],
            )
        elif tool in (EditorTool.ARROW,):
            self._current_annotation = Annotation(
                tool=tool, color=QColor(self.current_color),
                width=self.current_width, points=[pos, pos],
            )
        elif tool in (EditorTool.RECTANGLE, EditorTool.ELLIPSE,
                      EditorTool.HIGHLIGHT, EditorTool.BLUR, EditorTool.CROP):
            self._current_annotation = Annotation(
                tool=tool, color=QColor(self.current_color),
                width=self.current_width, points=[pos],
                rect=QRect(pos, pos),
            )
            if tool == EditorTool.CROP:
                self._crop_rect = QRect(pos, pos)

        self._drawing = True

    def mouseMoveEvent(self, event):
        if not self._drawing or not self._current_annotation:
            return

        pos = event.pos()
        ann = self._current_annotation

        if ann.tool == EditorTool.PEN:
            ann.points.append(pos)

        elif ann.tool == EditorTool.ARROW:
            ann.points[1] = pos

        elif ann.tool in (EditorTool.RECTANGLE, EditorTool.ELLIPSE,
                          EditorTool.HIGHLIGHT, EditorTool.BLUR):
            ann.rect = QRect(ann.points[0], pos).normalized()

        elif ann.tool == EditorTool.CROP:
            new_rect = QRect(ann.points[0], pos).normalized()
            if self._crop_ratio:
                # Enforce aspect ratio
                w = new_rect.width()
                h = int(w / self._crop_ratio)
                new_rect.setHeight(h)
            self._crop_rect = new_rect
            ann.rect = new_rect

        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or not self._drawing:
            return

        self._drawing = False
        ann = self._current_annotation
        if not ann:
            return

        if ann.tool == EditorTool.BLUR and ann.rect:
            self._apply_blur(ann.rect)
        elif ann.tool == EditorTool.CROP:
            # Crop rect stays visible until Apply button
            pass
        elif ann.tool != EditorTool.TEXT:
            self.annotations.append(ann)

        self._current_annotation = None
        self.update()

    # ─── Text Input ────────────────────────────────────────────

    def _start_text_input(self, pos: QPoint):
        """Place a QLineEdit at the click position."""
        if self._text_edit:
            self._commit_text()

        self.history.push(self.annotations)

        self._text_edit = QLineEdit(self)
        self._text_edit.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(0,0,0,40);
                color: {self.current_color.name()};
                border: 1px solid #0078d4;
                border-radius: 3px;
                font-size: {max(14, self.current_width * 4)}px;
                font-family: "Segoe UI";
                padding: 2px 4px;
            }}
        """)
        self._text_edit.move(pos)
        self._text_edit.resize(200, 30)
        self._text_edit.show()
        self._text_edit.setFocus()
        self._text_edit.returnPressed.connect(self._commit_text)

    def _commit_text(self):
        """Convert QLineEdit to a text annotation."""
        if not self._text_edit:
            return

        text = self._text_edit.text().strip()
        pos = self._text_edit.pos()
        self._text_edit.deleteLater()
        self._text_edit = None

        if not text:
            return

        font = QFont("Segoe UI", max(12, self.current_width * 4))
        from PyQt5.QtGui import QFontMetrics
        fm = QFontMetrics(font)
        w = fm.horizontalAdvance(text) + 8
        h = fm.height() + 4

        self.annotations.append(Annotation(
            tool=EditorTool.TEXT,
            color=QColor(self.current_color),
            width=self.current_width,
            points=[pos],
            text=text,
            rect=QRect(pos.x(), pos.y(), w, h),
        ))
        self.update()

    # ─── Blur ──────────────────────────────────────────────────

    def _apply_blur(self, rect: QRect):
        """Apply mosaic blur to the base image in the selected region."""
        x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
        if w < 5 or h < 5:
            return

        self._base_image = apply_blur(self._base_image, (x, y, w, h))
        self._base_pixmap = self._pil_to_pixmap(self._base_image)
        self.update()

    # ─── Crop ──────────────────────────────────────────────────

    def apply_crop(self):
        """Apply the current crop rect to the base image."""
        if not self._crop_rect:
            return

        cr = self._crop_rect
        if cr.width() < 5 or cr.height() < 5:
            return

        self.history.push(self.annotations)
        self._base_image = crop_image(
            self._base_image, (cr.x(), cr.y(), cr.width(), cr.height())
        )
        self._base_pixmap = self._pil_to_pixmap(self._base_image)
        self.setFixedSize(self._base_pixmap.size())
        self._crop_rect = None
        self.annotations.clear()  # annotations no longer align after crop
        self.update()

    def cancel_crop(self):
        self._crop_rect = None
        self.update()

    def set_crop_ratio(self, ratio: Optional[float]):
        """Set aspect ratio for crop. None = free."""
        self._crop_ratio = ratio

    # ─── Undo / Redo ──────────────────────────────────────────

    def undo(self):
        state = self.history.undo(self.annotations)
        if state is not None:
            self.annotations = state
            self.update()

    def redo(self):
        state = self.history.redo(self.annotations)
        if state is not None:
            self.annotations = state
            self.update()

    # ─── Helpers ──────────────────────────────────────────────

    @staticmethod
    def _pil_to_pixmap(image: Image.Image) -> QPixmap:
        if image.mode != "RGBA":
            image = image.convert("RGBA")
        return pil_to_qpixmap(image)


# ─── Editor Window ─────────────────────────────────────────────

class EditorWindow(QMainWindow):
    """
    Main annotation editor window.
    Receives a captured PIL Image and provides drawing/editing tools.
    """

    image_saved = pyqtSignal(str)  # emits file path

    def __init__(self, image: Image.Image, settings: Optional[AppSettings] = None,
                 parent=None):
        super().__init__(parent)
        self._settings = settings or AppSettings.load()
        self._palette = get_palette()
        self.setWindowTitle("ScreenshotSNIP Editor")
        self.setMinimumSize(500, 400)

        # Canvas
        self._canvas = EditorCanvas(image, self)

        # Scroll area for canvas
        scroll = QScrollArea()
        scroll.setWidget(self._canvas)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignCenter)
        self.setCentralWidget(scroll)

        # Toolbar
        self._build_toolbar()

        # Status bar
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._update_status()

        # Size window to image (capped at 90% screen)
        screen = self.screen().availableGeometry() if self.screen() else QRect(0, 0, 1920, 1080)
        w = min(image.width + 40, int(screen.width() * 0.9))
        h = min(image.height + 140, int(screen.height() * 0.9))
        self.resize(w, h)

        # Undo/redo update callback
        self._canvas.history.on_changed = self._update_undo_redo

    # ─── Toolbar ──────────────────────────────────────────────

    def _build_toolbar(self):
        toolbar = QToolBar("Tools")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(20, 20))
        self.addToolBar(toolbar)

        # Tool buttons (checkable, exclusive)
        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)

        tools = [
            ("✏️ Pen", EditorTool.PEN, "P"),
            ("➜ Arrow", EditorTool.ARROW, "A"),
            ("▭ Rect", EditorTool.RECTANGLE, "R"),
            ("⬭ Ellipse", EditorTool.ELLIPSE, "E"),
            ("T Text", EditorTool.TEXT, "T"),
            ("🖍 Highlight", EditorTool.HIGHLIGHT, "H"),
            ("▦ Blur", EditorTool.BLUR, "B"),
            ("⬔ Crop", EditorTool.CROP, "C"),
        ]

        self._tool_actions = {}
        for label, tool, shortcut in tools:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setShortcut(shortcut)
            action.setData(tool)
            action.triggered.connect(lambda checked, t=tool: self._set_tool(t))
            self._tool_group.addAction(action)
            toolbar.addAction(action)
            self._tool_actions[tool] = action

        self._tool_actions[EditorTool.PEN].setChecked(True)

        toolbar.addSeparator()

        # ─ Color button ─
        self._color_btn = QToolButton()
        self._color_btn.setText("🎨")
        self._color_btn.setToolTip("Pick color")
        self._color_btn.clicked.connect(self._pick_color)
        self._update_color_btn()
        toolbar.addWidget(self._color_btn)

        # ─ Stroke width ─
        self._width_spin = QSpinBox()
        self._width_spin.setRange(1, 20)
        self._width_spin.setValue(3)
        self._width_spin.setToolTip("Stroke width")
        self._width_spin.setFixedWidth(60)
        self._width_spin.valueChanged.connect(
            lambda v: setattr(self._canvas, "current_width", v)
        )
        toolbar.addWidget(self._width_spin)

        toolbar.addSeparator()

        # ─ Crop ratio (hidden until crop mode) ─
        self._crop_label = QLabel(" Ratio:")
        self._crop_combo = QComboBox()
        self._crop_combo.addItems(["Free", "1:1", "4:3", "16:9"])
        self._crop_combo.setFixedWidth(80)
        self._crop_combo.currentTextChanged.connect(self._on_crop_ratio_changed)

        self._crop_apply_btn = QToolButton()
        self._crop_apply_btn.setText("✓ Apply")
        self._crop_apply_btn.setProperty("accent", True)
        self._crop_apply_btn.clicked.connect(self._apply_crop)

        self._crop_cancel_btn = QToolButton()
        self._crop_cancel_btn.setText("✕ Cancel")
        self._crop_cancel_btn.clicked.connect(self._cancel_crop)

        self._crop_widgets = [
            self._crop_label, self._crop_combo,
            self._crop_apply_btn, self._crop_cancel_btn,
        ]
        for w in self._crop_widgets:
            toolbar.addWidget(w)
            w.setVisible(False)

        toolbar.addSeparator()

        # ─ Undo / Redo ─
        self._undo_action = QAction("↩ Undo", self)
        self._undo_action.setShortcut(QKeySequence.Undo)
        self._undo_action.triggered.connect(self._canvas.undo)
        self._undo_action.setEnabled(False)
        toolbar.addAction(self._undo_action)

        self._redo_action = QAction("↪ Redo", self)
        self._redo_action.setShortcut(QKeySequence.Redo)
        self._redo_action.triggered.connect(self._canvas.redo)
        self._redo_action.setEnabled(False)
        toolbar.addAction(self._redo_action)

        toolbar.addSeparator()

        # ─ Save / Copy / Cancel ─
        save_action = QAction("💾 Save", self)
        save_action.setShortcut(QKeySequence.Save)
        save_action.triggered.connect(self._save)
        toolbar.addAction(save_action)

        copy_action = QAction("📋 Copy", self)
        copy_action.setShortcut(QKeySequence.Copy)
        copy_action.triggered.connect(self._copy)
        toolbar.addAction(copy_action)

        cancel_action = QAction("✕ Close", self)
        cancel_action.setShortcut(QKeySequence(Qt.Key_Escape))
        cancel_action.triggered.connect(self.close)
        toolbar.addAction(cancel_action)

    def _set_tool(self, tool: EditorTool):
        self._canvas.current_tool = tool
        # Show/hide crop widgets
        is_crop = tool == EditorTool.CROP
        for w in self._crop_widgets:
            w.setVisible(is_crop)
        if not is_crop:
            self._canvas.cancel_crop()
        self._update_status()

    def _pick_color(self):
        color = QColorDialog.getColor(
            self._canvas.current_color, self, "Pick Color"
        )
        if color.isValid():
            self._canvas.current_color = color
            self._update_color_btn()

    def _update_color_btn(self):
        c = self._canvas.current_color.name()
        self._color_btn.setStyleSheet(
            f"QToolButton {{ border: 2px solid {c}; border-radius: 6px; "
            f"background-color: {c}; min-width: 28px; min-height: 28px; }}"
        )

    def _on_crop_ratio_changed(self, text: str):
        if text == "Free":
            self._canvas.set_crop_ratio(None)
        elif ":" in text:
            parts = text.split(":")
            self._canvas.set_crop_ratio(float(parts[0]) / float(parts[1]))

    def _apply_crop(self):
        self._canvas.apply_crop()
        # Resize window to new image size
        img = self._canvas._base_image
        screen = self.screen().availableGeometry() if self.screen() else QRect(0, 0, 1920, 1080)
        w = min(img.width + 40, int(screen.width() * 0.9))
        h = min(img.height + 140, int(screen.height() * 0.9))
        self.resize(w, h)

    def _cancel_crop(self):
        self._canvas.cancel_crop()

    def _update_undo_redo(self):
        self._undo_action.setEnabled(self._canvas.history.can_undo)
        self._redo_action.setEnabled(self._canvas.history.can_redo)

    def _update_status(self):
        tool = self._canvas.current_tool.value.capitalize()
        img = self._canvas._base_image
        self._status.showMessage(
            f"Tool: {tool}  |  Image: {img.width}×{img.height}  |  "
            f"Ctrl+Z Undo  Ctrl+Y Redo  Ctrl+S Save"
        )

    # ─── Save / Copy ──────────────────────────────────────────

    def _save(self):
        image = self._canvas.get_flattened_image()
        folder = self._settings.save_folder or self._settings.get_default_save_folder()
        filename = self._settings.generate_filename()
        path = save_image(image, folder, filename, self._settings.image_format)
        self._settings.save()

        # Copy path to clipboard
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(path)

        self.image_saved.emit(path)
        self._status.showMessage(f"Saved: {path}", 5000)
        self.close()

    def _copy(self):
        image = self._canvas.get_flattened_image()
        qimg = pil_to_qimage(image.convert("RGBA"))
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setImage(qimg)
        self._status.showMessage("Copied to clipboard", 3000)
        self.close()

    # ─── Key handling ─────────────────────────────────────────

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)
