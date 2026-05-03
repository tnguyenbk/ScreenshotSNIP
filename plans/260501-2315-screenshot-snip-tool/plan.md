---
title: "ScreenshotSNIP — Lightweight Windows Screenshot Tool"
description: "C# WPF .NET 8 screenshot tool with capture, annotation, blur, crop, hotkeys, system tray"
status: completed
priority: P2
effort: 24h
branch: main
tags: [wpf, dotnet8, screenshot, windows, desktop]
created: 2026-05-01
completed: 2026-05-01
---

# ScreenshotSNIP — Implementation Plan

## Architecture

All code in project root. ~12 files. Single-exe deployment via .NET 8 self-contained publish.

```
ScreenshotSNIP/
├── ScreenshotSNIP.csproj
├── app.manifest                    DPI awareness (PerMonitorV2)
├── App.xaml / App.xaml.cs          Entry, mutex, tray, hotkeys
├── CaptureOverlay.xaml/.cs         Fullscreen overlay (rect/freeform/window)
├── EditorWindow.xaml/.cs           Annotation editor + toolbar
├── SettingsWindow.xaml/.cs         3-tab settings UI
├── ScreenCapture.cs                BitBlt P/Invoke, multi-monitor, window enum
├── ImageEditor.cs                  Crop, blur/mosaic, highlight, flatten+save
├── HotkeyManager.cs                Global hotkey register/unregister
├── AppSettings.cs                  Settings model + JSON load/save
├── ClipboardHelper.cs              Copy image/path to clipboard
├── AnnotationCommand.cs            IAnnotationCommand + undo/redo history
└── assets/icon.ico                 App icon
```

## Data Flow

```
Hotkey/Tray click → ScreenCapture.CaptureVirtualScreen() → BitmapSource
  → CaptureOverlay (frozen bg + selection) → cropped region BitmapSource
    → [if auto-save] ImageEditor.Save() → ClipboardHelper.CopyPath()
    → [if editor]   EditorWindow (annotate/crop/blur) → Save → CopyPath
```

## Phases

| # | Phase | Status | Effort | File |
|---|-------|--------|--------|------|
| 1 | Project Setup | Complete | 2h | [phase-01](phase-01-project-setup.md) |
| 2 | Screen Capture + Overlay | Complete | 6h | [phase-02](phase-02-screen-capture.md) |
| 3 | Editor Window | Complete | 6h | [phase-03](phase-03-editor-window.md) |
| 4 | Annotation Commands | Complete | 3h | [phase-04](phase-04-annotation-commands.md) |
| 5 | Settings + Hotkeys | Complete | 4h | [phase-05](phase-05-settings-and-hotkeys.md) |
| 6 | System Tray + Integration | Complete | 3h | [phase-06](phase-06-system-tray-and-integration.md) |

## Dependencies

```
Phase 1 → Phase 2 → Phase 3
Phase 1 → Phase 4 (can parallel with 3)
Phase 1 → Phase 5 (can parallel with 2/3)
Phase 2 + 3 + 4 + 5 → Phase 6
```

## Rollback

Each phase produces distinct files. Revert = delete files from that phase. No shared state mutations until Phase 6 integration.

## Success Criteria

- [x] 4 capture modes work across multi-monitor + mixed DPI
- [x] Editor: draw, annotate, blur, crop, save
- [x] Undo/redo for all annotation actions
- [x] Hotkeys configurable + persist across restarts
- [x] System tray with left-click capture + right-click menu
- [x] Auto-save + copy path to clipboard
- [x] Single instance via named mutex
- [x] Self-contained single exe publish
