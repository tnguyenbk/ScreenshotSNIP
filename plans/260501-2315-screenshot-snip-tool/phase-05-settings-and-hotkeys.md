# Phase 5 — Settings, Hotkeys, Clipboard

## Context Links
- [Research: Annotation & Settings](research/researcher-02-annotation-settings.md) — AppSettings, RegisterHotKey, hotkey capture UI
- [Phase 1](phase-01-project-setup.md) — project must build

## Overview
- **Priority:** P2
- **Status:** Complete
- **Effort:** 4h
- **Description:** Settings model with JSON persistence, 3-tab settings window, global hotkey manager via RegisterHotKey P/Invoke, and clipboard helper for image/path copy. Can be developed in parallel with Phase 2/3.

## Key Insights
- Settings in `%AppData%/ScreenshotSNIP/settings.json` via System.Text.Json
- Hotkeys registered via RegisterHotKey P/Invoke — requires window handle (HwndSource)
- Must register in OnSourceInitialized (handle not available in constructor)
- Hotkey capture UI: TextBox with KeyDown handler that builds modifier+key string
- Startup registration: HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run registry key
- Filename pattern: `{date}`, `{time}`, `{counter}` tokens replaced at save time

## Requirements
### Functional
- **AppSettings model:** all configurable properties with sensible defaults
- **Load/Save:** JSON file in AppData, auto-create directory
- **SettingsWindow:** 3 tabs (General, Hotkeys, Save)
  - General: start with Windows toggle, start minimized, post-capture behavior (auto-save/editor/both)
  - Hotkeys: configurable hotkey per capture mode (rect, freeform, window, fullscreen)
  - Save: folder path (browse button), format (PNG/JPG/BMP dropdown), naming pattern
- **HotkeyManager:** register/unregister global hotkeys, fire callbacks on press
- **ClipboardHelper:** copy BitmapSource to clipboard, copy file path string to clipboard
- Settings changes apply immediately (hotkeys re-registered on save)

### Non-Functional
- Settings file < 1KB
- Hotkey registration failure shows user-friendly error (key already in use by another app)

## Architecture

### AppSettings.cs
```csharp
public class AppSettings
{
    // General
    public bool StartWithWindows { get; set; } = false;
    public bool StartMinimized { get; set; } = true;
    public PostCaptureAction PostCapture { get; set; } = PostCaptureAction.Both;

    // Hotkeys (modifier+key as string, e.g. "Ctrl+Shift+S")
    public string HotkeyRect { get; set; } = "Ctrl+Shift+S";
    public string HotkeyFreeForm { get; set; } = "Ctrl+Shift+F";
    public string HotkeyWindow { get; set; } = "Ctrl+Shift+W";
    public string HotkeyFullscreen { get; set; } = "PrintScreen";

    // Save
    public string SaveFolder { get; set; } = "";  // default: Pictures/ScreenshotSNIP
    public string ImageFormat { get; set; } = "png";
    public string NamingPattern { get; set; } = "Screenshot_{date}_{time}";
    public int Counter { get; set; } = 1;

    // Persistence
    public static AppSettings Load() { ... }
    public void Save() { ... }
    public string GetDefaultSaveFolder() => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "ScreenshotSNIP");
}

public enum PostCaptureAction { AutoSave, OpenEditor, Both }
```

### HotkeyManager.cs
```
Register(IntPtr hwnd, int id, string hotkeyString, Action callback)
Unregister(int id)
UnregisterAll()
ParseHotkeyString(string) → (ModifierKeys, Key)
WndProc hook → dispatch callback by id
Implements IDisposable
```

### ClipboardHelper.cs
```
CopyImage(BitmapSource) → void
CopyFilePath(string path) → void
```

### SettingsWindow.xaml
```
TabControl (3 tabs)
  Tab "General":
    CheckBox: Start with Windows
    CheckBox: Start minimized
    ComboBox: Post-capture action
  Tab "Hotkeys":
    4x TextBox (readonly, captures key combo on focus+keydown)
    Labels: Rectangle, Free-form, Window, Fullscreen
  Tab "Save":
    TextBox + Browse button: Save folder
    ComboBox: Format (PNG/JPG/BMP)
    TextBox: Naming pattern
    Label: Preview of generated filename
  Buttons: Save | Cancel
```

## Related Code Files
- **Create:** `AppSettings.cs`, `HotkeyManager.cs`, `ClipboardHelper.cs`, `SettingsWindow.xaml`, `SettingsWindow.xaml.cs`
- **Modify:** `App.xaml.cs` (load settings on startup — Phase 6 integration)

## Implementation Steps

### 1. AppSettings.cs — Model + persistence
```csharp
private static readonly string SettingsPath = Path.Combine(
    Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
    "ScreenshotSNIP", "settings.json");

public static AppSettings Load()
{
    if (!File.Exists(SettingsPath)) return new AppSettings();
    var json = File.ReadAllText(SettingsPath);
    return JsonSerializer.Deserialize<AppSettings>(json) ?? new();
}

public void Save()
{
    var dir = Path.GetDirectoryName(SettingsPath)!;
    Directory.CreateDirectory(dir);
    var json = JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true });
    File.WriteAllText(SettingsPath, json);
}
```

### 2. Filename generation
```csharp
public string GenerateFilename()
{
    var name = NamingPattern
        .Replace("{date}", DateTime.Now.ToString("yyyy-MM-dd"))
        .Replace("{time}", DateTime.Now.ToString("HH-mm-ss"))
        .Replace("{counter}", Counter.ToString("D4"));
    Counter++;
    return $"{name}.{ImageFormat}";
}
```

### 3. Startup registration
```csharp
public void SetStartWithWindows(bool enable)
{
    using var key = Registry.CurrentUser.OpenSubKey(
        @"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", true)!;
    if (enable)
        key.SetValue("ScreenshotSNIP", $"\"{Process.GetCurrentProcess().MainModule!.FileName}\"");
    else
        key.DeleteValue("ScreenshotSNIP", false);
    StartWithWindows = enable;
}
```

### 4. HotkeyManager.cs
```csharp
public class HotkeyManager : IDisposable
{
    private readonly Dictionary<int, Action> _callbacks = new();
    private HwndSource? _source;
    private IntPtr _hwnd;

    public void Initialize(Window window)
    {
        var helper = new WindowInteropHelper(window);
        _hwnd = helper.Handle;
        _source = HwndSource.FromHwnd(_hwnd);
        _source.AddHook(WndProc);
    }

    public bool Register(int id, string hotkeyString, Action callback)
    {
        var (mod, key) = ParseHotkeyString(hotkeyString);
        if (!NativeMethods.RegisterHotKey(_hwnd, id, (uint)mod, (uint)KeyInterop.VirtualKeyFromKey(key)))
            return false; // key in use
        _callbacks[id] = callback;
        return true;
    }

    public void Unregister(int id)
    {
        NativeMethods.UnregisterHotKey(_hwnd, id);
        _callbacks.Remove(id);
    }

    public void UnregisterAll()
    {
        foreach (var id in _callbacks.Keys.ToList()) Unregister(id);
    }

    private IntPtr WndProc(IntPtr hwnd, int msg, IntPtr wParam, IntPtr lParam, ref bool handled)
    {
        if (msg == 0x0312 && _callbacks.TryGetValue(wParam.ToInt32(), out var cb))
        {
            cb();
            handled = true;
        }
        return IntPtr.Zero;
    }

    public static (ModifierKeys mod, Key key) ParseHotkeyString(string s)
    {
        var parts = s.Split('+');
        var mod = ModifierKeys.None;
        Key key = Key.None;
        foreach (var p in parts)
        {
            switch (p.Trim().ToLower())
            {
                case "ctrl": mod |= ModifierKeys.Control; break;
                case "shift": mod |= ModifierKeys.Shift; break;
                case "alt": mod |= ModifierKeys.Alt; break;
                default: Enum.TryParse(p.Trim(), true, out key); break;
            }
        }
        return (mod, key);
    }

    public void Dispose() { UnregisterAll(); _source?.RemoveHook(WndProc); }
}
```

### 5. ClipboardHelper.cs
```csharp
public static class ClipboardHelper
{
    public static void CopyImage(BitmapSource image)
    {
        Clipboard.SetImage(image);
    }

    public static void CopyFilePath(string path)
    {
        Clipboard.SetText(path);
        // Also set file drop list for paste-as-file in Explorer
        var files = new StringCollection { path };
        Clipboard.SetFileDropList(files);
    }
}
```

### 6. SettingsWindow.xaml — 3-tab layout
Standard WPF TabControl. Each tab uses StackPanel with labeled controls. Fixed window size ~450x350.

### 7. SettingsWindow.xaml.cs
- Constructor loads current AppSettings
- Hotkey TextBoxes: PreviewKeyDown handler builds modifier+key string
- Browse button: `FolderBrowserDialog` or `CommonOpenFileDialog` (via WindowsAPICodePack or manual P/Invoke)
- Naming pattern preview: update on TextChanged
- Save button: validate, save settings, re-register hotkeys, close
- Cancel: close without saving

### 8. Hotkey capture in TextBox
```csharp
private void HotkeyBox_PreviewKeyDown(object sender, KeyEventArgs e)
{
    e.Handled = true;
    var mods = new List<string>();
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control)) mods.Add("Ctrl");
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Shift)) mods.Add("Shift");
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Alt)) mods.Add("Alt");
    var key = e.Key == Key.System ? e.SystemKey : e.Key;
    if (key is Key.LeftCtrl or Key.RightCtrl or Key.LeftShift or Key.RightShift
        or Key.LeftAlt or Key.RightAlt) return; // wait for non-modifier
    var tb = (TextBox)sender;
    tb.Text = mods.Count > 0 ? string.Join("+", mods) + "+" + key : key.ToString();
}
```

## Todo List
- [ ] AppSettings.cs — model with defaults
- [ ] AppSettings Load/Save (JSON + AppData)
- [ ] GenerateFilename with pattern tokens
- [ ] SetStartWithWindows (Registry)
- [ ] HotkeyManager.cs — Register/Unregister/WndProc
- [ ] HotkeyManager.ParseHotkeyString
- [ ] ClipboardHelper.CopyImage
- [ ] ClipboardHelper.CopyFilePath (text + file drop list)
- [ ] SettingsWindow.xaml — 3 tabs layout
- [ ] General tab (startup, minimized, post-capture)
- [ ] Hotkeys tab (4 capture TextBoxes)
- [ ] Save tab (folder, format, pattern, preview)
- [ ] Hotkey capture PreviewKeyDown handler
- [ ] Save/Cancel button handlers
- [ ] Folder browse dialog

## Success Criteria
- Settings persist across app restart
- Hotkeys register successfully, fire callbacks
- Duplicate hotkey shows error message
- Start-with-Windows adds/removes registry entry
- Clipboard: pasting in Paint shows image, pasting in Explorer shows file
- Filename pattern produces correct output

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Hotkey conflict with other apps | Med | Med | Return false from Register, show error in UI |
| Registry write blocked by policy | Low | Low | Wrap in try/catch, show warning |
| Settings file corrupted | Low | Med | Catch JsonException, return defaults |
| PrintScreen key conflict with OS | Med | Med | Document: may need to disable Windows Snipping Tool hotkey |

## Security Considerations
- Registry write limited to HKCU (no admin needed)
- Settings file in user's AppData — user-scoped
- No sensitive data stored in settings
- Clipboard operations: standard WPF API, no elevation

## Next Steps
- Phase 6: App.xaml.cs loads settings, initializes HotkeyManager, wires callbacks
