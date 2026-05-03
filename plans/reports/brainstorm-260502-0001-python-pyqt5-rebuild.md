# Brainstorm Report — ScreenshotSNIP v2 (Python + PyQt5)

**Date:** 2026-05-02
**Status:** Approved → Proceeding to plan + implement

## Problem Statement
Rebuild ScreenshotSNIP as lightweight Python + PyQt5 app. C# WPF version was 155MB and ugly UI. Must be professional-quality, modern UI with auto dark/light theme.

## Tech Stack (Decided)
- Python 3.11 + PyQt5 5.15 (installed)
- Pillow 11.3 (installed)
- mss — fast screen capture (to install)
- keyboard — global hotkeys (to install)
- darkdetect — auto dark/light theme (to install)

## Architecture (~10 files, all in root)
- main.py — entry, mutex, tray, app init
- capture_overlay.py — transparent overlay (rect/freeform/window)
- editor_window.py — annotation editor + toolbar
- settings_window.py — 3-tab settings dialog
- screen_capture.py — mss capture, window enum
- image_editor.py — blur, crop, flatten, save
- hotkey_manager.py — global hotkey via keyboard lib
- app_settings.py — JSON settings %AppData%
- app_theme.py — QSS dark/light theme + auto-detect

## UI Design
- Auto dark/light theme following Windows setting
- Custom QSS: rounded corners, hover effects, proper spacing
- Color picker popup grid
- Modern toolbar with icons + text
- Dark: #1e1e1e bg, #2d2d2d surface, #0078d4 accent
- Light: #f0f0f0 bg, #ffffff surface, #0078d4 accent

## Features
- 4 capture modes (rect, freeform, window, fullscreen)
- Editor: pen, arrow, rect, ellipse, text, highlight, blur, crop
- Undo/redo command pattern
- Settings: hotkeys, auto-save folder, naming pattern, post-capture behavior
- System tray: left-click capture, right-click menu
- Auto-save + copy path to clipboard
- Single instance (Win32 mutex)

## Key Decisions
- mss over ctypes BitBlt (simpler, handles DXGI)
- keyboard over pynput (simpler API)
- Pillow for all image ops (blur, crop, save)
- QSS over default widgets (modern look)
- darkdetect for auto theme switching
