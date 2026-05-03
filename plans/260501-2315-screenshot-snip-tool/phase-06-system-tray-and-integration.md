# Phase 6 — System Tray + Integration

## Context Links
- [Research: Annotation & Settings](research/researcher-02-annotation-settings.md) — H.NotifyIcon, tray XAML
- [Phase 1](phase-01-project-setup.md) — App.xaml.cs skeleton
- [Phase 2](phase-02-screen-capture.md) — ScreenCapture + CaptureOverlay
- [Phase 3](phase-03-editor-window.md) — EditorWindow
- [Phase 5](phase-05-settings-and-hotkeys.md) — AppSettings, HotkeyManager, ClipboardHelper

## Overview
- **Priority:** P1
- **Status:** Complete
- **Effort:** 3h
- **Description:** Final integration phase. Wire tray icon (H.NotifyIcon), connect hotkeys to capture modes, implement post-capture flow (auto-save / editor / both), and handle app lifecycle.

## Key Insights
- H.NotifyIcon.Wpf: declare `TaskbarIcon` in App.xaml resources or create in code-behind
- Left-click = quick rectangular capture (most common action)
- Right-click = context menu: 4 capture modes, separator, Settings, Exit
- Post-capture flow is configurable: auto-save only, open editor only, or both
- Auto-save: capture → save to folder → copy path to clipboard → show balloon notification
- App has no main window — lives entirely in tray. `ShutdownMode="OnExplicitShutdown"`
- Hidden helper window needed for hotkey registration (HwndSource requires a window handle)

## Requirements
### Functional
- Tray icon visible on app start
- Left-click tray → start rectangular capture
- Right-click tray → context menu with: Rect, Free-form, Window, Fullscreen, separator, Settings, Exit
- Hotkeys trigger corresponding capture modes
- Post-capture flow respects AppSettings.PostCapture:
  - AutoSave: save + copy path + balloon notification
  - OpenEditor: open EditorWindow
  - Both: save first, then open editor (editor can re-save with annotations)
- Exit menu item: unregister hotkeys, dispose tray, call Application.Shutdown()
- Balloon notification on auto-save: "Screenshot saved to {path}" (click opens folder)

### Non-Functional
- App startup to tray-ready < 500ms
- No visible window on startup (start minimized to tray)

## Architecture

### App.xaml.cs — Full lifecycle
```
OnStartup:
  1. Mutex check (Phase 1)
  2. Load AppSettings
  3. Create hidden window (for hotkey registration)
  4. Initialize HotkeyManager with hidden window
  5. Register hotkeys from settings
  6. Create TaskbarIcon (tray)
  7. Wire tray events

StartCapture(CaptureMode):
  1. ScreenCapture.CaptureVirtualScreen()
  2. If Fullscreen → skip overlay, use full bitmap
  3. Else → show CaptureOverlay(frozen, mode)
  4. On region captured → PostCaptureFlow(bitmap)

PostCaptureFlow(BitmapSource):
  1. If AutoSave or Both:
     - path = ImageEditor.SaveToFile(bitmap, settings)
     - ClipboardHelper.CopyFilePath(path)
     - Show balloon: "Saved: {filename}"
     - Increment counter, save settings
  2. If OpenEditor or Both:
     - new EditorWindow(bitmap).Show()

OnExit:
  - HotkeyManager.Dispose()
  - TaskbarIcon.Dispose()
```

### Hidden window for hotkey registration
```csharp
// Invisible window — sole purpose is providing HWND for RegisterHotKey
var helperWindow = new Window
{
    Width = 0, Height = 0,
    WindowStyle = WindowStyle.None,
    ShowInTaskbar = false,
    ShowActivated = false
};
helperWindow.Show();
helperWindow.Hide();
// Now has a handle for HotkeyManager.Initialize()
```

### Tray context menu (code-behind, not XAML — simpler for dynamic state)
```csharp
var menu = new ContextMenu();
menu.Items.Add(MenuItem("Rectangular Capture", () => StartCapture(CaptureMode.Rectangle)));
menu.Items.Add(MenuItem("Free-form Capture", () => StartCapture(CaptureMode.FreeForm)));
menu.Items.Add(MenuItem("Window Capture", () => StartCapture(CaptureMode.Window)));
menu.Items.Add(MenuItem("Fullscreen Capture", () => StartCapture(CaptureMode.Fullscreen)));
menu.Items.Add(new Separator());
menu.Items.Add(MenuItem("Settings", OpenSettings));
menu.Items.Add(MenuItem("Exit", ExitApp));
```

## Related Code Files
- **Modify:** `App.xaml`, `App.xaml.cs`
- **Read:** `ScreenCapture.cs`, `CaptureOverlay.xaml.cs`, `EditorWindow.xaml.cs`, `AppSettings.cs`, `HotkeyManager.cs`, `ClipboardHelper.cs`, `ImageEditor.cs`

## Implementation Steps

### 1. App.xaml — Add tray resources
```xml
<Application ShutdownMode="OnExplicitShutdown"
             Startup="App_OnStartup" Exit="App_OnExit">
    <Application.Resources>
        <!-- Tray icon created in code-behind for flexibility -->
    </Application.Resources>
</Application>
```

### 2. App.xaml.cs — Fields
```csharp
private static Mutex? _mutex;
private TaskbarIcon? _trayIcon;
private HotkeyManager? _hotkeyManager;
private AppSettings _settings = new();
private Window? _helperWindow;
```

### 3. App_OnStartup — Full init
```csharp
private void App_OnStartup(object sender, StartupEventArgs e)
{
    // Single instance
    _mutex = new Mutex(true, "ScreenshotSNIP_SingleInstance", out bool created);
    if (!created) { Shutdown(); return; }

    // Load settings
    _settings = AppSettings.Load();
    if (string.IsNullOrEmpty(_settings.SaveFolder))
        _settings.SaveFolder = _settings.GetDefaultSaveFolder();
    Directory.CreateDirectory(_settings.SaveFolder);

    // Hidden window for hotkeys
    _helperWindow = new Window { Width=0, Height=0, WindowStyle=WindowStyle.None,
        ShowInTaskbar=false, ShowActivated=false };
    _helperWindow.Show(); _helperWindow.Hide();

    // Hotkeys
    _hotkeyManager = new HotkeyManager();
    _hotkeyManager.Initialize(_helperWindow);
    RegisterHotkeys();

    // Tray
    InitTrayIcon();
}
```

### 4. RegisterHotkeys helper
```csharp
private void RegisterHotkeys()
{
    _hotkeyManager!.UnregisterAll();
    TryRegister(1, _settings.HotkeyRect, CaptureMode.Rectangle);
    TryRegister(2, _settings.HotkeyFreeForm, CaptureMode.FreeForm);
    TryRegister(3, _settings.HotkeyWindow, CaptureMode.Window);
    TryRegister(4, _settings.HotkeyFullscreen, CaptureMode.Fullscreen);
}

private void TryRegister(int id, string hotkey, CaptureMode mode)
{
    if (string.IsNullOrEmpty(hotkey)) return;
    if (!_hotkeyManager!.Register(id, hotkey, () => StartCapture(mode)))
        _trayIcon?.ShowBalloonTip("Hotkey Error",
            $"Could not register {hotkey} — may be in use by another app.",
            BalloonIcon.Warning);
}
```

### 5. InitTrayIcon
```csharp
private void InitTrayIcon()
{
    _trayIcon = new TaskbarIcon
    {
        Icon = new System.Drawing.Icon("assets/icon.ico"),
        ToolTipText = "ScreenshotSNIP",
        ContextMenu = BuildContextMenu()
    };
    _trayIcon.TrayLeftMouseDown += (_, _) => StartCapture(CaptureMode.Rectangle);
}
```

### 6. StartCapture
```csharp
private void StartCapture(CaptureMode mode)
{
    if (mode == CaptureMode.Fullscreen)
    {
        var bmp = ScreenCapture.CaptureVirtualScreen();
        PostCaptureFlow(bmp);
        return;
    }

    var frozen = ScreenCapture.CaptureVirtualScreen();
    var overlay = new CaptureOverlay(frozen, mode);
    overlay.RegionCaptured += PostCaptureFlow;
    overlay.Show();
}
```

### 7. PostCaptureFlow
```csharp
private void PostCaptureFlow(BitmapSource captured)
{
    if (_settings.PostCapture is PostCaptureAction.AutoSave or PostCaptureAction.Both)
    {
        var filename = _settings.GenerateFilename();
        var path = ImageEditor.SaveToFile(captured, _settings.SaveFolder, _settings.ImageFormat, filename);
        ClipboardHelper.CopyFilePath(path);
        _settings.Save(); // persist incremented counter
        _trayIcon?.ShowBalloonTip("Screenshot Saved",
            Path.GetFileName(path), BalloonIcon.Info);
    }

    if (_settings.PostCapture is PostCaptureAction.OpenEditor or PostCaptureAction.Both)
    {
        var editor = new EditorWindow(captured);
        editor.Show();
    }
}
```

### 8. OpenSettings
```csharp
private void OpenSettings()
{
    var win = new SettingsWindow(_settings);
    if (win.ShowDialog() == true)
    {
        _settings = win.UpdatedSettings;
        RegisterHotkeys(); // re-register with new keys
    }
}
```

### 9. ExitApp
```csharp
private void ExitApp()
{
    _hotkeyManager?.Dispose();
    _trayIcon?.Dispose();
    _helperWindow?.Close();
    Shutdown();
}

private void App_OnExit(object sender, ExitEventArgs e)
{
    _mutex?.ReleaseMutex();
    _mutex?.Dispose();
}
```

### 10. Balloon click → open save folder
```csharp
_trayIcon.TrayBalloonTipClicked += (_, _) =>
{
    Process.Start("explorer.exe", _settings.SaveFolder);
};
```

## Todo List
- [ ] App.xaml — ShutdownMode, Startup/Exit events
- [ ] App.xaml.cs — full startup sequence (mutex → settings → helper window → hotkeys → tray)
- [ ] Hidden helper window for HWND
- [ ] RegisterHotkeys with error balloons
- [ ] InitTrayIcon (icon, tooltip, left-click, context menu)
- [ ] Context menu: 4 modes + Settings + Exit
- [ ] StartCapture (fullscreen shortcut + overlay for others)
- [ ] PostCaptureFlow (auto-save / editor / both)
- [ ] Balloon notification on save + click to open folder
- [ ] OpenSettings with hotkey re-registration
- [ ] ExitApp cleanup (dispose manager, tray, mutex)
- [ ] End-to-end test: hotkey → capture → save → clipboard

## Success Criteria
- App starts with tray icon, no visible window
- Left-click tray → rectangular capture overlay appears
- Right-click tray → menu with all options
- Hotkeys trigger correct capture mode
- Auto-save: file appears in folder, path in clipboard, balloon shown
- Editor: opens with captured image, save works
- Both: file saved AND editor opens
- Settings changes persist and hotkeys re-register
- Exit: tray icon removed, process terminates cleanly
- Second instance blocked by mutex

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Helper window flickers on show/hide | Low | Low | ShowActivated=false, Width/Height=0 |
| Tray icon not removed on crash | Med | Low | OS cleans up on process exit; user can hover to clear ghost icon |
| Hotkey re-registration race | Low | Med | UnregisterAll before re-registering |
| Capture overlay blocks hotkey window | Low | Med | Overlay is topmost but separate from helper window; hotkey HWND persists |

## Security Considerations
- Tray app runs in user session — no elevation
- Hotkey registration is per-session, no system-wide side effects
- Auto-save folder must be writable; handle access denied gracefully

## Next Steps
- This is the final phase. After completion:
  - Full end-to-end testing across all capture modes
  - Multi-monitor + mixed DPI validation
  - Self-contained publish: `dotnet publish -c Release`
  - Optional: code review pass for cleanup
