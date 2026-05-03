"""
ScreenshotSNIP — Lightweight screenshot tool for Windows.
Entry point: system tray app with global hotkeys.

Usage: python main.py
"""

import sys
import os
import ctypes
from pathlib import Path

from PyQt5.QtCore import Qt, QObject, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QAction, QMessageBox

from app_settings import AppSettings, PostCaptureAction
from app_theme import get_stylesheet
from screen_capture import capture_full_screen
from capture_overlay import CaptureOverlay, CaptureMode
from editor_window import EditorWindow
from settings_window import SettingsWindow
from hotkey_manager import HotkeyManager
from image_editor import save_image

from PIL import Image


# ─── Single Instance via Win32 Mutex ───────────────────────────

def check_single_instance() -> bool:
    """Returns True if this is the only instance running."""
    kernel32 = ctypes.windll.kernel32
    mutex_name = "ScreenshotSNIP_SingleInstance_Mutex"
    handle = kernel32.CreateMutexW(None, True, mutex_name)
    last_error = ctypes.get_last_error()
    ERROR_ALREADY_EXISTS = 183
    if last_error == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return False
    # Keep handle alive for lifetime of process (do not close)
    return True


# ─── Main Application ─────────────────────────────────────────

class _HotkeyBridge(QObject):
    """Thread-safe bridge: keyboard lib (bg thread) → Qt main thread via signal."""
    trigger = pyqtSignal(str)


class ScreenshotSNIPApp:
    """Main application controller: tray icon, hotkeys, capture flow."""

    def __init__(self, app: QApplication):
        self._app = app
        self._settings = AppSettings.load()
        self._hotkey_manager = HotkeyManager()
        self._tray_icon: QSystemTrayIcon = None
        self._overlay: CaptureOverlay = None

        # Thread-safe bridge for hotkey callbacks
        self._hotkey_bridge = _HotkeyBridge()
        self._hotkey_bridge.trigger.connect(self._on_hotkey_triggered)

        # Ensure save folder exists
        if not self._settings.save_folder:
            self._settings.save_folder = str(
                Path(os.path.expanduser("~/Pictures/ScreenshotSNIP"))
            )
        Path(self._settings.save_folder).mkdir(parents=True, exist_ok=True)

        self._init_tray()
        self._register_hotkeys()

    # ─── System Tray ──────────────────────────────────────────

    def _init_tray(self):
        icon_path = self._find_icon()
        icon = QIcon(icon_path) if icon_path else QIcon()

        self._tray_icon = QSystemTrayIcon(icon, self._app)
        self._tray_icon.setToolTip("ScreenshotSNIP")

        # Context menu
        menu = QMenu()
        menu.setStyleSheet(self._app.styleSheet())

        rect_action = menu.addAction("📐  Rectangular Capture")
        rect_action.triggered.connect(
            lambda: self._start_capture(CaptureMode.RECTANGLE)
        )

        freeform_action = menu.addAction("✏️  Free-form Capture")
        freeform_action.triggered.connect(
            lambda: self._start_capture(CaptureMode.FREEFORM)
        )

        window_action = menu.addAction("🪟  Window Capture")
        window_action.triggered.connect(
            lambda: self._start_capture(CaptureMode.WINDOW)
        )

        fullscreen_action = menu.addAction("🖥️  Fullscreen Capture")
        fullscreen_action.triggered.connect(
            lambda: self._start_capture(CaptureMode.FULLSCREEN)
        )

        menu.addSeparator()

        settings_action = menu.addAction("⚙️  Settings")
        settings_action.triggered.connect(self._open_settings)

        menu.addSeparator()

        exit_action = menu.addAction("❌  Exit")
        exit_action.triggered.connect(self._exit)

        self._tray_icon.setContextMenu(menu)

        # Left-click = quick rectangular capture
        self._tray_icon.activated.connect(self._on_tray_activated)

        self._tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:  # left click
            self._start_capture(CaptureMode.RECTANGLE)

    def _find_icon(self) -> str:
        """Find icon file relative to script location."""
        base = Path(__file__).parent
        for name in ["icon.png", "icon.ico"]:
            path = base / "assets" / name
            if path.exists():
                return str(path)
        return ""

    # ─── Hotkeys ──────────────────────────────────────────────

    def _register_hotkeys(self):
        self._hotkey_manager.unregister_all()

        mappings = [
            (self._settings.hotkey_rect, CaptureMode.RECTANGLE),
            (self._settings.hotkey_freeform, CaptureMode.FREEFORM),
            (self._settings.hotkey_window, CaptureMode.WINDOW),
            (self._settings.hotkey_fullscreen, CaptureMode.FULLSCREEN),
        ]

        for hotkey, mode in mappings:
            if hotkey:
                success = self._hotkey_manager.register(
                    hotkey, lambda m=mode: self._hotkey_bridge.trigger.emit(m.value)
                )
                if not success:
                    self._tray_icon.showMessage(
                        "Hotkey Error",
                        f"Could not register '{hotkey}' — may be in use.",
                        QSystemTrayIcon.Warning, 3000,
                    )

    def _on_hotkey_triggered(self, mode_value: str):
        """Slot called on main thread when a hotkey fires."""
        mode = CaptureMode(mode_value)
        self._start_capture(mode)

    # ─── Capture Flow ─────────────────────────────────────────

    def _start_capture(self, mode: CaptureMode):
        if mode == CaptureMode.FULLSCREEN:
            image = capture_full_screen()
            self._post_capture(image)
            return

        self._overlay = CaptureOverlay(mode)
        self._overlay.region_captured.connect(self._post_capture)
        self._overlay.destroyed.connect(self._on_overlay_closed)
        self._overlay.show_overlay()

    def _on_overlay_closed(self):
        """Re-register hotkeys after overlay closes to ensure hooks stay active."""
        QTimer.singleShot(200, self._register_hotkeys)

    def _post_capture(self, image: Image.Image):
        """Handle captured image based on post-capture settings."""
        action = self._settings.post_capture

        saved_path = None
        if action in (PostCaptureAction.AUTO_SAVE, PostCaptureAction.BOTH):
            filename = self._settings.generate_filename()
            saved_path = save_image(
                image, self._settings.save_folder,
                filename, self._settings.image_format,
            )
            self._settings.save()

            # Copy path to clipboard
            QApplication.clipboard().setText(saved_path)

            self._tray_icon.showMessage(
                "Screenshot Saved",
                os.path.basename(saved_path),
                QSystemTrayIcon.Information, 3000,
            )

        if action in (PostCaptureAction.OPEN_EDITOR, PostCaptureAction.BOTH):
            editor = EditorWindow(image, self._settings)
            editor.image_saved.connect(self._on_editor_saved)
            editor.show()

    def _on_editor_saved(self, path: str):
        self._tray_icon.showMessage(
            "Screenshot Saved",
            os.path.basename(path),
            QSystemTrayIcon.Information, 3000,
        )

    # ─── Settings ─────────────────────────────────────────────

    def _open_settings(self):
        dialog = SettingsWindow(self._settings)
        if dialog.exec_() and dialog.updated_settings:
            self._settings = dialog.updated_settings
            self._register_hotkeys()

    # ─── Exit ─────────────────────────────────────────────────

    def _exit(self):
        self._hotkey_manager.dispose()
        self._tray_icon.hide()
        self._app.quit()


# ─── Entry Point ───────────────────────────────────────────────

def main():
    # Enable High DPI scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # keep running in tray

    # Single instance check
    if not check_single_instance():
        QMessageBox.information(
            None, "ScreenshotSNIP",
            "ScreenshotSNIP is already running.\n"
            "Check the system tray.",
        )
        sys.exit(0)

    # Apply theme
    app.setStyleSheet(get_stylesheet())

    # Create and run app
    snip = ScreenshotSNIPApp(app)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
