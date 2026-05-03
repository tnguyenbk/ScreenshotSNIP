"""
Screen capture via mss + window enumeration via ctypes.
Supports multi-monitor, DPI-aware capture.
"""

import ctypes
import ctypes.wintypes
from dataclasses import dataclass
from typing import Optional

import mss
from PIL import Image


@dataclass
class WindowInfo:
    """Information about a visible window."""
    hwnd: int
    left: int
    top: int
    width: int
    height: int
    title: str


# ─── Win32 API declarations ────────────────────────────────────

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

DWMWA_EXTENDED_FRAME_BOUNDS = 9

EnumWindowsProc = ctypes.WINFUNCTYPE(
    ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM
)


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


def capture_full_screen() -> Image.Image:
    """Capture the entire virtual desktop (all monitors) as a PIL Image."""
    with mss.mss() as sct:
        # monitor 0 = all monitors combined
        monitor = sct.monitors[0]
        screenshot = sct.grab(monitor)
        return Image.frombytes("RGB", screenshot.size, screenshot.rgb)


def capture_monitor(index: int = 1) -> Image.Image:
    """Capture a specific monitor. Index 1 = primary monitor."""
    with mss.mss() as sct:
        if index < len(sct.monitors):
            screenshot = sct.grab(sct.monitors[index])
            return Image.frombytes("RGB", screenshot.size, screenshot.rgb)
        return capture_full_screen()


def capture_region(left: int, top: int, width: int, height: int) -> Image.Image:
    """Capture a specific region in physical pixel coordinates."""
    with mss.mss() as sct:
        region = {"left": left, "top": top, "width": width, "height": height}
        screenshot = sct.grab(region)
        return Image.frombytes("RGB", screenshot.size, screenshot.rgb)


def get_virtual_screen_bounds() -> tuple[int, int, int, int]:
    """Returns (left, top, width, height) of the virtual screen spanning all monitors."""
    with mss.mss() as sct:
        m = sct.monitors[0]
        return m["left"], m["top"], m["width"], m["height"]


def get_monitor_list() -> list[dict]:
    """Returns list of monitor geometries from mss."""
    with mss.mss() as sct:
        # Skip index 0 (combined virtual screen)
        return [
            {"left": m["left"], "top": m["top"],
             "width": m["width"], "height": m["height"]}
            for m in sct.monitors[1:]
        ]


def get_visible_windows() -> list[WindowInfo]:
    """Enumerate all visible windows with titles using DWM extended frame bounds."""
    windows: list[WindowInfo] = []
    shell_hwnd = user32.GetShellWindow()

    def enum_callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        if hwnd == shell_hwnd:
            return True

        # Get window title
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True

        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value
        if not title:
            return True

        # Get DWM extended frame bounds (more accurate than GetWindowRect)
        rect = RECT()
        result = dwmapi.DwmGetWindowAttribute(
            hwnd, DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(rect), ctypes.sizeof(rect)
        )
        if result != 0:
            # Fallback to GetWindowRect
            user32.GetWindowRect(hwnd, ctypes.byref(rect))

        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w > 0 and h > 0:
            windows.append(WindowInfo(
                hwnd=hwnd,
                left=rect.left, top=rect.top,
                width=w, height=h,
                title=title,
            ))
        return True

    user32.EnumWindows(EnumWindowsProc(enum_callback), 0)
    return windows


def find_window_at(x: int, y: int, windows: Optional[list[WindowInfo]] = None) -> Optional[WindowInfo]:
    """Find the topmost window at screen coordinates (x, y)."""
    if windows is None:
        windows = get_visible_windows()
    for win in windows:
        if (win.left <= x < win.left + win.width and
                win.top <= y < win.top + win.height):
            return win
    return None
