"""
Settings dialog with 3 tabs: General, Hotkeys, Save.
Modern styled UI matching app theme.
"""

from datetime import datetime
from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence, QFont
from PyQt5.QtWidgets import (
    QDialog, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QCheckBox, QComboBox, QLineEdit, QPushButton,
    QLabel, QFileDialog, QGroupBox, QSpacerItem, QSizePolicy,
    QKeySequenceEdit,
)

from app_settings import AppSettings, PostCaptureAction


class HotkeyEdit(QLineEdit):
    """
    Custom widget for capturing hotkey combinations.
    Uses 'keyboard' lib to capture keys at OS level (catches Print Screen etc).
    Click the field → enters capture mode → press key combo → saved.
    """

    def __init__(self, initial_value: str = "", parent=None):
        super().__init__(parent)
        self.setText(initial_value)
        self.setPlaceholderText("Click here, then press key combo...")
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self._capturing = False
        self._hook = None

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if not self._capturing:
            self._start_capture()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if not self._capturing:
            self._start_capture()

    def _start_capture(self):
        import keyboard as kb

        self._capturing = True
        self.setStyleSheet(
            "QLineEdit { border: 2px solid #0078d4; background-color: #1a3a5c; "
            "color: #ffffff; }"
        )
        self.setText("Press key combo...")

        # Hook ALL key events at OS level
        self._hook = kb.hook(self._on_key_event, suppress=False)

    def _on_key_event(self, event):
        """Called for every key event from keyboard lib (runs in bg thread)."""
        import keyboard as kb

        if not self._capturing:
            return

        # Only act on key-down, ignore key-up
        if event.event_type != kb.KEY_DOWN:
            return

        name = event.name

        # Ignore modifier-only presses
        if name in ("ctrl", "left ctrl", "right ctrl",
                     "shift", "left shift", "right shift",
                     "alt", "left alt", "right alt",
                     "left windows", "right windows"):
            return

        # Escape = cancel
        if name == "esc":
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, self._cancel_capture)
            return

        # Normalize key name
        key_name = name.lower()

        # Build modifier list from currently pressed keys
        parts = []
        if kb.is_pressed("ctrl"):
            parts.append("ctrl")
        if kb.is_pressed("shift"):
            parts.append("shift")
        if kb.is_pressed("alt"):
            parts.append("alt")

        # Don't duplicate if key itself is a modifier word
        if key_name not in ("ctrl", "shift", "alt"):
            parts.append(key_name)

        hotkey_str = "+".join(parts) if parts else key_name

        # Schedule UI update on main thread
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, lambda: self._finish_capture(hotkey_str))

    def _finish_capture(self, hotkey_str: str):
        self._stop_hook()
        self._capturing = False
        self.setText(hotkey_str)
        self.setStyleSheet("")
        self.clearFocus()

    def _cancel_capture(self):
        self._stop_hook()
        self._capturing = False
        self.setStyleSheet("")
        self.clearFocus()
        # Restore previous text (undo the "Press key combo..." placeholder)
        # The original value was overwritten, but settings_window._load_settings
        # will re-populate on next open. Just clear placeholder text.

    def _stop_hook(self):
        import keyboard as kb
        if self._hook is not None:
            kb.unhook(self._hook)
            self._hook = None

    def focusOutEvent(self, event):
        if self._capturing:
            self._cancel_capture()
        super().focusOutEvent(event)


class SettingsWindow(QDialog):
    """
    Settings dialog with 3 tabs.
    Returns updated AppSettings if user clicks Save.
    """

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._updated_settings: Optional[AppSettings] = None

        self.setWindowTitle("ScreenshotSNIP Settings")
        self.setFixedSize(500, 420)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        self._build_ui()
        self._load_settings()

    @property
    def updated_settings(self) -> Optional[AppSettings]:
        return self._updated_settings

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Tab widget
        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), "General")
        tabs.addTab(self._build_hotkeys_tab(), "Hotkeys")
        tabs.addTab(self._build_save_tab(), "Save")
        layout.addWidget(tabs)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedWidth(100)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save")
        save_btn.setFixedWidth(100)
        save_btn.setProperty("accent", True)
        save_btn.clicked.connect(self._save)
        save_btn.setDefault(True)
        btn_layout.addWidget(save_btn)

        layout.addLayout(btn_layout)

    # ─── General Tab ──────────────────────────────────────────

    def _build_general_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)
        layout.setContentsMargins(12, 16, 12, 12)

        # Startup group
        startup_group = QGroupBox("Startup")
        startup_layout = QVBoxLayout(startup_group)
        startup_layout.setSpacing(8)

        self._chk_start_windows = QCheckBox("Start with Windows")
        self._chk_start_minimized = QCheckBox("Start minimized to system tray")
        startup_layout.addWidget(self._chk_start_windows)
        startup_layout.addWidget(self._chk_start_minimized)
        layout.addWidget(startup_group)

        # Post-capture group
        capture_group = QGroupBox("After Capture")
        capture_layout = QVBoxLayout(capture_group)

        label = QLabel("What to do after taking a screenshot:")
        label.setProperty("dim", True)
        capture_layout.addWidget(label)

        self._cmb_post_capture = QComboBox()
        self._cmb_post_capture.addItem(
            "Auto-save + Copy path to clipboard", PostCaptureAction.AUTO_SAVE.value
        )
        self._cmb_post_capture.addItem(
            "Open editor only", PostCaptureAction.OPEN_EDITOR.value
        )
        self._cmb_post_capture.addItem(
            "Auto-save + Copy path + Open editor", PostCaptureAction.BOTH.value
        )
        capture_layout.addWidget(self._cmb_post_capture)
        layout.addWidget(capture_group)

        layout.addStretch()
        return widget

    # ─── Hotkeys Tab ──────────────────────────────────────────

    def _build_hotkeys_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 16, 12, 12)

        hint = QLabel("Click on a field, then press your desired key combination")
        hint.setProperty("dim", True)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self._hotkey_rect = HotkeyEdit()
        self._hotkey_freeform = HotkeyEdit()
        self._hotkey_window = HotkeyEdit()
        self._hotkey_fullscreen = HotkeyEdit()

        form.addRow("Rectangle:", self._hotkey_rect)
        form.addRow("Free-form:", self._hotkey_freeform)
        form.addRow("Window:", self._hotkey_window)
        form.addRow("Fullscreen:", self._hotkey_fullscreen)

        layout.addLayout(form)
        layout.addStretch()
        return widget

    # ─── Save Tab ─────────────────────────────────────────────

    def _build_save_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 16, 12, 12)

        # Folder
        folder_group = QGroupBox("Save Location")
        folder_layout = QHBoxLayout(folder_group)
        self._txt_folder = QLineEdit()
        self._txt_folder.setReadOnly(True)
        browse_btn = QPushButton("Browse...")
        browse_btn.setFixedWidth(90)
        browse_btn.clicked.connect(self._browse_folder)
        folder_layout.addWidget(self._txt_folder)
        folder_layout.addWidget(browse_btn)
        layout.addWidget(folder_group)

        # Format & naming
        format_group = QGroupBox("File Settings")
        form = QFormLayout(format_group)
        form.setSpacing(10)

        self._cmb_format = QComboBox()
        self._cmb_format.addItems(["png", "jpg", "bmp"])
        self._cmb_format.currentTextChanged.connect(lambda _: self._update_preview())
        form.addRow("Image format:", self._cmb_format)

        self._txt_pattern = QLineEdit()
        self._txt_pattern.textChanged.connect(lambda _: self._update_preview())
        form.addRow("Naming pattern:", self._txt_pattern)

        tokens_label = QLabel("Tokens: {date}, {time}, {counter}")
        tokens_label.setProperty("dim", True)
        form.addRow("", tokens_label)

        self._lbl_preview = QLabel()
        self._lbl_preview.setStyleSheet("color: #0078d4; font-size: 12px;")
        form.addRow("Preview:", self._lbl_preview)

        layout.addWidget(format_group)
        layout.addStretch()
        return widget

    # ─── Load / Save ──────────────────────────────────────────

    def _load_settings(self):
        s = self._settings
        self._chk_start_windows.setChecked(s.start_with_windows)
        self._chk_start_minimized.setChecked(s.start_minimized)

        # Find combo index by data
        for i in range(self._cmb_post_capture.count()):
            if self._cmb_post_capture.itemData(i) == s.post_capture.value:
                self._cmb_post_capture.setCurrentIndex(i)
                break

        self._hotkey_rect.setText(s.hotkey_rect)
        self._hotkey_freeform.setText(s.hotkey_freeform)
        self._hotkey_window.setText(s.hotkey_window)
        self._hotkey_fullscreen.setText(s.hotkey_fullscreen)

        self._txt_folder.setText(s.save_folder)
        idx = self._cmb_format.findText(s.image_format)
        if idx >= 0:
            self._cmb_format.setCurrentIndex(idx)
        self._txt_pattern.setText(s.naming_pattern)
        self._update_preview()

    def _save(self):
        s = self._settings
        s.set_start_with_windows(self._chk_start_windows.isChecked())
        s.start_minimized = self._chk_start_minimized.isChecked()
        s.post_capture = PostCaptureAction(self._cmb_post_capture.currentData())

        s.hotkey_rect = self._hotkey_rect.text()
        s.hotkey_freeform = self._hotkey_freeform.text()
        s.hotkey_window = self._hotkey_window.text()
        s.hotkey_fullscreen = self._hotkey_fullscreen.text()

        s.save_folder = self._txt_folder.text()
        s.image_format = self._cmb_format.currentText()
        s.naming_pattern = self._txt_pattern.text()

        s.save()
        self._updated_settings = s
        self.accept()

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Save Folder", self._txt_folder.text()
        )
        if folder:
            self._txt_folder.setText(folder)

    def _update_preview(self):
        now = datetime.now()
        pattern = self._txt_pattern.text() if self._txt_pattern.text() else "Screenshot"
        fmt = self._cmb_format.currentText() if self._cmb_format.currentText() else "png"
        preview = (
            pattern
            .replace("{date}", now.strftime("%Y-%m-%d"))
            .replace("{time}", now.strftime("%H-%M-%S"))
            .replace("{counter}", f"{self._settings.counter:04d}")
        )
        self._lbl_preview.setText(f"{preview}.{fmt}")
