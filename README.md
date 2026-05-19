<p align="center">
  <img src="assets/icon.png" alt="ScreenshotSNIP" width="96">
</p>

<h1 align="center">ScreenshotSNIP</h1>

<p align="center">
  Lightweight screenshot tool for Windows — capture, annotate, and save in seconds.
</p>

---

## Features

- **Rectangular capture** — drag to select any region
- **Free-form capture** — draw any shape to capture
- **Window capture** — click to capture a specific window
- **Fullscreen capture** — capture the entire screen instantly
- **Built-in editor** — crop, draw, add arrows, text, blur, and highlight
- **Global hotkeys** — capture from anywhere without switching windows
- **System tray** — runs quietly in the background
- **Auto-save** — screenshots saved automatically with customizable naming
- **Clipboard integration** — file path copied to clipboard after save

## Default Hotkeys

| Action | Hotkey |
|--------|--------|
| Rectangular capture | `Ctrl+Shift+S` |
| Free-form capture | `Ctrl+Shift+F` |
| Window capture | `Ctrl+Shift+W` |
| Fullscreen capture | `Print Screen` |

All hotkeys are customizable in Settings.

## Installation

### Requirements

- Windows 10/11
- Python 3.10+

### From source

```bash
git clone https://github.com/tnguyenbk/ScreenshotSNIP.git
cd ScreenshotSNIP
pip install PyQt5 Pillow keyboard pywin32
python main.py
```

### Pre-built executable

Download `ScreenshotSNIP.exe` from [Releases](https://github.com/tnguyenbk/ScreenshotSNIP/releases) and run — no installation needed.

## Usage

1. Run `main.py` or the `.exe` — the app starts in the system tray
2. Use a hotkey or right-click the tray icon to capture
3. Select a region, then edit or auto-save
4. The saved file path is copied to your clipboard

## Settings

Right-click the tray icon → **Settings** to configure:

- Save folder and image format (PNG/JPG/BMP)
- Filename pattern with `{date}`, `{time}`, `{counter}` tokens
- Post-capture action: auto-save, open editor, or both
- Custom hotkeys
- Start with Windows

## Building

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --icon=assets/icon.ico --name=ScreenshotSNIP main.py
```

The executable will be in the `dist/` folder.

## License

MIT
