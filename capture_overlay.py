"""
Fullscreen transparent overlay for screen region selection.
Supports: Rectangle, Free-form (lasso), Window selection modes.
Freezes desktop before showing overlay to avoid capturing itself.
"""

from enum import Enum
from typing import Optional

from PyQt5.QtCore import Qt, QPoint, QRect, QSize, pyqtSignal, QTimer
from PyQt5.QtGui import (
    QPixmap, QPainter, QColor, QPen, QBrush, QFont, QPolygon, QCursor,
    QPainterPath, QRegion,
)
from PyQt5.QtWidgets import QWidget, QApplication

from screen_capture import (
    capture_full_screen, get_virtual_screen_bounds, get_visible_windows,
    find_window_at, WindowInfo,
)
from PIL import Image
from pil_qt_bridge import pil_to_qpixmap


class CaptureMode(Enum):
    RECTANGLE = "rectangle"
    FREEFORM = "freeform"
    WINDOW = "window"
    FULLSCREEN = "fullscreen"


class CaptureOverlay(QWidget):
    """
    Fullscreen transparent overlay that lets user select a screen region.
    Emits region_captured(QPixmap) when selection is complete.
    """

    region_captured = pyqtSignal(object)  # emits PIL.Image

    def __init__(self, mode: CaptureMode = CaptureMode.RECTANGLE):
        super().__init__()
        self._mode = mode
        self._frozen_image: Optional[Image.Image] = None
        self._frozen_pixmap: Optional[QPixmap] = None

        # Selection state
        self._start_point: Optional[QPoint] = None
        self._current_point: Optional[QPoint] = None
        self._is_dragging = False

        # Free-form points
        self._freeform_points: list[QPoint] = []

        # Window mode
        self._windows: list[WindowInfo] = []
        self._hovered_window: Optional[WindowInfo] = None

        # Virtual screen offset (for multi-monitor negative coords)
        self._vx, self._vy, self._vw, self._vh = get_virtual_screen_bounds()

        self._setup_window()

    def _setup_window(self):
        """Configure window flags for fullscreen transparent overlay."""
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.BypassWindowManagerHint  # ensure we get key events
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)

        # Cover entire virtual screen (all monitors)
        self.setGeometry(self._vx, self._vy, self._vw, self._vh)

    def show_overlay(self):
        """Capture the screen, then show the overlay on top."""
        # Step 1: Capture BEFORE showing overlay
        self._frozen_image = capture_full_screen()

        # Convert PIL Image to QPixmap
        self._frozen_pixmap = pil_to_qpixmap(self._frozen_image)

        # Pre-load window list for window mode
        if self._mode == CaptureMode.WINDOW:
            self._windows = get_visible_windows()
            self.setCursor(Qt.PointingHandCursor)

        # Step 2: Show overlay
        self.showFullScreen()
        # Override geometry after showFullScreen (which may only cover primary)
        self.setGeometry(self._vx, self._vy, self._vw, self._vh)
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.OtherFocusReason)

        # Use keyboard lib to catch Esc (more reliable than Qt for overlay)
        import keyboard as kb
        self._esc_hook = kb.on_press_key("esc", lambda _: self._close_from_thread(), suppress=False)
        self.grabKeyboard()

    # ─── Paint ──────────────────────────────────────────────────

    def paintEvent(self, event):
        if not self._frozen_pixmap:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw frozen desktop dimmed
        painter.drawPixmap(0, 0, self._frozen_pixmap)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))  # dim overlay

        if self._mode == CaptureMode.RECTANGLE:
            self._paint_rectangle(painter)
        elif self._mode == CaptureMode.FREEFORM:
            self._paint_freeform(painter)
        elif self._mode == CaptureMode.WINDOW:
            self._paint_window_highlight(painter)

        painter.end()

    def _paint_rectangle(self, painter: QPainter):
        """Draw rectangular selection with clear area and dimension label."""
        if not self._start_point or not self._current_point:
            return

        rect = self._get_selection_rect()
        if rect.isEmpty():
            return

        # Clear the selected area (show original brightness)
        painter.drawPixmap(rect, self._frozen_pixmap, rect)

        # Selection border
        pen = QPen(QColor("#0078d4"), 2, Qt.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(rect)

        # Corner handles
        self._draw_corner_handles(painter, rect)

        # Dimension label
        self._draw_dimension_label(painter, rect)

    def _paint_freeform(self, painter: QPainter):
        """Draw free-form polygon selection."""
        if len(self._freeform_points) < 2:
            return

        # Build polygon path
        path = QPainterPath()
        path.moveTo(self._freeform_points[0])
        for pt in self._freeform_points[1:]:
            path.lineTo(pt)

        # Clear inside the polygon (show original brightness)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, self._frozen_pixmap)
        painter.setClipping(False)

        # Draw border
        pen = QPen(QColor("#0078d4"), 2, Qt.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

    def _paint_window_highlight(self, painter: QPainter):
        """Highlight the window under the cursor."""
        if not self._hovered_window:
            return

        win = self._hovered_window
        # Convert screen coords to overlay-local
        rect = QRect(
            win.left - self._vx, win.top - self._vy,
            win.width, win.height,
        )

        # Clear the window area
        painter.drawPixmap(rect, self._frozen_pixmap, rect)

        # Highlight border
        pen = QPen(QColor("#0078d4"), 3, Qt.SolidLine)
        painter.setPen(pen)
        painter.setBrush(QColor(0, 120, 212, 40))
        painter.drawRect(rect)

        # Window title label
        font = QFont("Segoe UI", 11)
        font.setBold(True)
        painter.setFont(font)
        label_rect = QRect(rect.x(), rect.y() - 28, rect.width(), 26)
        painter.fillRect(label_rect, QColor(0, 120, 212, 200))
        painter.setPen(QColor("white"))
        painter.drawText(label_rect, Qt.AlignCenter,
                         self._hovered_window.title[:60])

    def _draw_corner_handles(self, painter: QPainter, rect: QRect):
        """Draw small squares at rectangle corners."""
        handle_size = 6
        color = QColor("#0078d4")
        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        corners = [
            rect.topLeft(), rect.topRight(),
            rect.bottomLeft(), rect.bottomRight(),
        ]
        for corner in corners:
            painter.drawRect(
                corner.x() - handle_size // 2,
                corner.y() - handle_size // 2,
                handle_size, handle_size,
            )

    def _draw_dimension_label(self, painter: QPainter, rect: QRect):
        """Draw 'W × H' label near the selection."""
        w, h = rect.width(), rect.height()
        text = f"{w} × {h}"

        font = QFont("Segoe UI", 10)
        painter.setFont(font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text) + 16
        th = fm.height() + 8

        # Position: below-center of selection, or above if near bottom
        lx = rect.center().x() - tw // 2
        ly = rect.bottom() + 8
        if ly + th > self.height():
            ly = rect.top() - th - 8

        label_rect = QRect(lx, ly, tw, th)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 180))
        painter.drawRoundedRect(label_rect, 4, 4)
        painter.setPen(QColor("white"))
        painter.drawText(label_rect, Qt.AlignCenter, text)

    # ─── Mouse Events ──────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        pos = event.pos()

        if self._mode == CaptureMode.RECTANGLE:
            self._start_point = pos
            self._current_point = pos
            self._is_dragging = True

        elif self._mode == CaptureMode.FREEFORM:
            self._freeform_points = [pos]
            self._is_dragging = True

        elif self._mode == CaptureMode.WINDOW:
            self._complete_window_capture()

    def mouseMoveEvent(self, event):
        pos = event.pos()

        if self._mode == CaptureMode.RECTANGLE and self._is_dragging:
            self._current_point = pos
            self.update()

        elif self._mode == CaptureMode.FREEFORM and self._is_dragging:
            self._freeform_points.append(pos)
            self.update()

        elif self._mode == CaptureMode.WINDOW:
            # Hit-test against window rects
            screen_x = pos.x() + self._vx
            screen_y = pos.y() + self._vy
            new_win = find_window_at(screen_x, screen_y, self._windows)
            if new_win != self._hovered_window:
                self._hovered_window = new_win
                self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        if self._mode == CaptureMode.RECTANGLE and self._is_dragging:
            self._is_dragging = False
            self._complete_rectangle_capture()

        elif self._mode == CaptureMode.FREEFORM and self._is_dragging:
            self._is_dragging = False
            self._complete_freeform_capture()

    def _close_from_thread(self):
        """Called from keyboard lib thread — schedule close on main thread."""
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, self.close)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    def closeEvent(self, event):
        self.releaseKeyboard()
        # Remove Esc hook
        import keyboard as kb
        if hasattr(self, "_esc_hook") and self._esc_hook:
            kb.unhook(self._esc_hook)
            self._esc_hook = None
        super().closeEvent(event)

    # ─── Capture Completion ────────────────────────────────────

    def _get_selection_rect(self) -> QRect:
        """Get normalized selection rectangle."""
        if not self._start_point or not self._current_point:
            return QRect()
        return QRect(self._start_point, self._current_point).normalized()

    def _complete_rectangle_capture(self):
        """Crop the frozen image to the selected rectangle."""
        rect = self._get_selection_rect()
        if rect.width() < 3 or rect.height() < 3:
            self.close()
            return

        cropped = self._frozen_image.crop((
            rect.x(), rect.y(),
            rect.x() + rect.width(),
            rect.y() + rect.height(),
        ))
        self.region_captured.emit(cropped)
        self.close()

    def _complete_freeform_capture(self):
        """Crop the frozen image to the free-form polygon bounding box."""
        if len(self._freeform_points) < 10:
            self.close()
            return

        # Get bounding box of polygon
        xs = [p.x() for p in self._freeform_points]
        ys = [p.y() for p in self._freeform_points]
        x1, y1 = min(xs), min(ys)
        x2, y2 = max(xs), max(ys)

        if x2 - x1 < 3 or y2 - y1 < 3:
            self.close()
            return

        # Crop to bounding box
        cropped = self._frozen_image.crop((x1, y1, x2, y2))

        # Create mask from polygon (relative to bounding box)
        from PIL import ImageDraw
        mask = Image.new("L", (x2 - x1, y2 - y1), 0)
        draw = ImageDraw.Draw(mask)
        polygon = [(p.x() - x1, p.y() - y1) for p in self._freeform_points]
        draw.polygon(polygon, fill=255)

        # Apply mask as alpha channel
        result = Image.new("RGBA", cropped.size)
        result.paste(cropped, mask=mask)

        self.region_captured.emit(result)
        self.close()

    def _complete_window_capture(self):
        """Capture the highlighted window region."""
        if not self._hovered_window:
            self.close()
            return

        win = self._hovered_window
        cropped = self._frozen_image.crop((
            win.left - self._vx, win.top - self._vy,
            win.left - self._vx + win.width,
            win.top - self._vy + win.height,
        ))
        self.region_captured.emit(cropped)
        self.close()
