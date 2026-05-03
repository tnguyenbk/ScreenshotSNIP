"""
Application settings with JSON persistence to %AppData%/ScreenshotSNIP/settings.json.
"""

import json
import os
import winreg
import sys
from datetime import datetime
from enum import Enum
from pathlib import Path


class PostCaptureAction(Enum):
    AUTO_SAVE = "auto_save"
    OPEN_EDITOR = "open_editor"
    BOTH = "both"


# Default save folder
_PICTURES = Path(os.path.expanduser("~/Pictures/ScreenshotSNIP"))
_SETTINGS_DIR = Path(os.environ.get("APPDATA", "")) / "ScreenshotSNIP"
_SETTINGS_FILE = _SETTINGS_DIR / "settings.json"

# Default hotkeys
_DEFAULTS = {
    "start_with_windows": False,
    "start_minimized": True,
    "post_capture": PostCaptureAction.BOTH.value,
    "hotkey_rect": "ctrl+shift+s",
    "hotkey_freeform": "ctrl+shift+f",
    "hotkey_window": "ctrl+shift+w",
    "hotkey_fullscreen": "print screen",
    "save_folder": str(_PICTURES),
    "image_format": "png",
    "naming_pattern": "Screenshot_{date}_{counter}",
    "counter": 1,
}


class AppSettings:
    """Manages all application settings with JSON persistence."""

    def __init__(self):
        self.start_with_windows: bool = _DEFAULTS["start_with_windows"]
        self.start_minimized: bool = _DEFAULTS["start_minimized"]
        self.post_capture: PostCaptureAction = PostCaptureAction.BOTH
        self.hotkey_rect: str = _DEFAULTS["hotkey_rect"]
        self.hotkey_freeform: str = _DEFAULTS["hotkey_freeform"]
        self.hotkey_window: str = _DEFAULTS["hotkey_window"]
        self.hotkey_fullscreen: str = _DEFAULTS["hotkey_fullscreen"]
        self.save_folder: str = _DEFAULTS["save_folder"]
        self.image_format: str = _DEFAULTS["image_format"]
        self.naming_pattern: str = _DEFAULTS["naming_pattern"]
        self.counter: int = _DEFAULTS["counter"]

    def to_dict(self) -> dict:
        return {
            "start_with_windows": self.start_with_windows,
            "start_minimized": self.start_minimized,
            "post_capture": self.post_capture.value,
            "hotkey_rect": self.hotkey_rect,
            "hotkey_freeform": self.hotkey_freeform,
            "hotkey_window": self.hotkey_window,
            "hotkey_fullscreen": self.hotkey_fullscreen,
            "save_folder": self.save_folder,
            "image_format": self.image_format,
            "naming_pattern": self.naming_pattern,
            "counter": self.counter,
        }

    def from_dict(self, data: dict):
        self.start_with_windows = data.get("start_with_windows", _DEFAULTS["start_with_windows"])
        self.start_minimized = data.get("start_minimized", _DEFAULTS["start_minimized"])
        self.post_capture = PostCaptureAction(
            data.get("post_capture", _DEFAULTS["post_capture"])
        )
        self.hotkey_rect = data.get("hotkey_rect", _DEFAULTS["hotkey_rect"])
        self.hotkey_freeform = data.get("hotkey_freeform", _DEFAULTS["hotkey_freeform"])
        self.hotkey_window = data.get("hotkey_window", _DEFAULTS["hotkey_window"])
        self.hotkey_fullscreen = data.get("hotkey_fullscreen", _DEFAULTS["hotkey_fullscreen"])
        self.save_folder = data.get("save_folder", _DEFAULTS["save_folder"])
        self.image_format = data.get("image_format", _DEFAULTS["image_format"])
        self.naming_pattern = data.get("naming_pattern", _DEFAULTS["naming_pattern"])
        self.counter = data.get("counter", _DEFAULTS["counter"])

    def save(self):
        """Save settings to JSON file."""
        _SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        with open(_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls) -> "AppSettings":
        """Load settings from JSON file. Returns defaults if file missing/corrupt."""
        settings = cls()
        try:
            if _SETTINGS_FILE.exists():
                with open(_SETTINGS_FILE, "r", encoding="utf-8") as f:
                    settings.from_dict(json.load(f))
        except (json.JSONDecodeError, ValueError, KeyError):
            pass  # return defaults
        return settings

    def generate_filename(self) -> str:
        """Generate filename from pattern, replacing {date}, {time}, {counter} tokens."""
        now = datetime.now()
        name = (
            self.naming_pattern
            .replace("{date}", now.strftime("%Y-%m-%d"))
            .replace("{time}", now.strftime("%H-%M-%S"))
            .replace("{counter}", f"{self.counter:04d}")
        )
        self.counter += 1
        return f"{name}.{self.image_format}"

    def set_start_with_windows(self, enable: bool):
        """Add/remove app from Windows startup via Registry."""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE,
            )
            if enable:
                exe_path = sys.executable
                script = os.path.abspath("main.py")
                winreg.SetValueEx(key, "ScreenshotSNIP", 0, winreg.REG_SZ,
                                  f'"{exe_path}" "{script}"')
            else:
                try:
                    winreg.DeleteValue(key, "ScreenshotSNIP")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
            self.start_with_windows = enable
        except OSError:
            pass  # registry write blocked
