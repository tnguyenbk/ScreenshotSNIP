# Brainstorm Report — ScreenshotSNIP

**Date:** 2026-05-01
**Status:** Approved → Proceeding to plan

## Problem Statement
Build lightweight Windows screenshot tool similar to Snipping Tool with: auto-save to configurable folder + copy path, crop by ratio, annotation/blur/highlight, configurable hotkeys.

## Tech Stack (Decided)
- C# WPF on .NET 8 (LTS)
- Hardcodet.NotifyIcon.Wpf — system tray
- System.Drawing — image save/crop/blur
- BitBlt (P/Invoke) — screen capture
- InkCanvas + Canvas shapes — annotations
- Self-contained single exe (~15-20MB)

## Architecture
All code files in project root (~10 files):
- App.xaml/.cs — Entry, mutex, tray
- CaptureOverlay.xaml/.cs — Transparent fullscreen overlay
- EditorWindow.xaml/.cs — Annotation editor
- SettingsWindow.xaml/.cs — Settings (General, Hotkeys, Save tabs)
- ScreenCapture.cs — BitBlt capture, multi-monitor
- ImageEditor.cs — Crop, blur, highlight, save
- HotkeyManager.cs — Global hotkey via RegisterHotKey
- AppSettings.cs — JSON settings in AppData
- ClipboardHelper.cs — Copy image/path

## Features
- **Capture modes:** Rectangular, Free-form, Window, Fullscreen
- **Post-capture:** Configurable (auto-save / editor / both)
- **Editor:** Pen, arrow, rect, ellipse, text, highlight, blur/mosaic, crop (1:1/custom), undo/redo
- **Settings:** Start with Windows, hotkeys per mode, save folder/format/naming pattern
- **System tray:** Left-click = quick capture, right-click = menu

## Key Decisions
- BitBlt over DXGI (simple, sufficient for one-shot)
- InkCanvas + Canvas hybrid (no extra deps)
- JSON settings in AppData
- PerMonitorV2 DPI awareness

## Risks
- DPI scaling → PerMonitorV2 manifest
- Multi-monitor offsets → Handle negative coordinates
- InkCanvas DPI bug → Manual DPI transform if needed
