# Research: WPF Screenshot Capture & Overlay Selection
Date: 2026-05-01 | Researcher: researcher-01

---

## 1. BitBlt P/Invoke — Desktop Capture

**Preferred over `CopyFromScreen`**: BitBlt works correctly with DPI-scaled monitors and hardware-accelerated surfaces.

```csharp
[DllImport("gdi32.dll")] static extern bool BitBlt(IntPtr hdcDest, int xDest, int yDest,
    int w, int h, IntPtr hdcSrc, int xSrc, int ySrc, uint rop);
[DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr hwnd);
[DllImport("user32.dll")] static extern int ReleaseDC(IntPtr hwnd, IntPtr hdc);
[DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr hdc);
[DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleBitmap(IntPtr hdc, int w, int h);
[DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr hdc, IntPtr obj);
[DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr hdc);
[DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr obj);

const uint SRCCOPY = 0x00CC0020;

// Multi-monitor: use virtual screen coords (can be negative on left/top monitors)
[DllImport("user32.dll")] static extern int GetSystemMetrics(int nIndex);
// SM_XVIRTUALSCREEN=76, SM_YVIRTUALSCREEN=77, SM_CXVIRTUALSCREEN=78, SM_CYVIRTUALSCREEN=79

static Bitmap CaptureVirtualScreen()
{
    int x = GetSystemMetrics(76), y = GetSystemMetrics(77);
    int w = GetSystemMetrics(78), h = GetSystemMetrics(79);

    IntPtr desktopDC = GetDC(IntPtr.Zero);
    IntPtr memDC = CreateCompatibleDC(desktopDC);
    IntPtr hBitmap = CreateCompatibleBitmap(desktopDC, w, h);
    IntPtr old = SelectObject(memDC, hBitmap);

    BitBlt(memDC, 0, 0, w, h, desktopDC, x, y, SRCCOPY);

    SelectObject(memDC, old);
    Bitmap bmp = Image.FromHbitmap(hBitmap);
    DeleteObject(hBitmap); DeleteDC(memDC); ReleaseDC(IntPtr.Zero, desktopDC);
    return bmp;
}
```

**DPI note**: BitBlt captures physical pixels. To map logical WPF coords → physical: multiply by `VisualTreeHelper.GetDpi(visual).PixelsPerDip`. `CopyFromScreen` lies at 100% DPI equivalent on scaled displays.

---

## 2. Transparent Overlay + Freeze Technique

**Pattern**: Capture desktop BEFORE showing overlay → render as ImageBrush background → overlay draws on top.

```csharp
// Step 1: capture BEFORE window shows
var frozen = CaptureVirtualScreen(); // BitBlt above

// Step 2: overlay window
<Window AllowsTransparency="True" WindowStyle="None"
        Background="Transparent" Topmost="True"
        WindowState="Maximized" ShowInTaskbar="False">
    <Grid>
        <!-- Frozen desktop as background (semi-dim) -->
        <Image x:Name="FrozenDesktop" Stretch="Fill" Opacity="0.85"/>
        <!-- Selection canvas on top -->
        <Canvas x:Name="SelectionCanvas" Background="Transparent"/>
    </Grid>
</Window>

// Step 3: set frozen image in code-behind
FrozenDesktop.Source = BitmapToImageSource(frozen);
```

**Critical**: Show window with `Opacity=0`, capture, set image source, then set `Opacity=1`. This avoids the window appearing in the screenshot.

**AllowsTransparency caveat**: Disables hardware acceleration (uses software rendering). Acceptable for short-lived overlay. Alternative: use `WindowChrome` + `SetLayeredWindowAttributes` via P/Invoke for better perf.

---

## 3. Window Capture (EnumWindows + Highlight)

```csharp
[DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc cb, IntPtr lp);
[DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
[DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hwnd, out RECT rect);
[DllImport("user32.dll")] static extern int GetWindowTextLength(IntPtr hwnd);
[DllImport("user32.dll")] static extern int GetWindowText(IntPtr hwnd, StringBuilder sb, int max);
[DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr hwnd, int attr, out RECT val, int sz);

delegate bool EnumWindowsProc(IntPtr hwnd, IntPtr lp);

[StructLayout(LayoutKind.Sequential)]
struct RECT { public int Left, Top, Right, Bottom; }

// DWM extended frame bounds (more accurate than GetWindowRect for DWM-composed windows)
const int DWMWA_EXTENDED_FRAME_BOUNDS = 9;

static List<(IntPtr hwnd, RECT rect, string title)> GetVisibleWindows()
{
    var list = new List<(IntPtr, RECT, string)>();
    EnumWindows((hwnd, _) =>
    {
        if (!IsWindowVisible(hwnd)) return true;
        int len = GetWindowTextLength(hwnd);
        if (len == 0) return true;
        var sb = new StringBuilder(len + 1);
        GetWindowText(hwnd, sb, sb.Capacity);
        // Prefer DWM bounds (handles shadow/rounded corners correctly)
        if (DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, out RECT rect,
            Marshal.SizeOf<RECT>()) == 0)
            list.Add((hwnd, rect, sb.ToString()));
        return true;
    }, IntPtr.Zero);
    return list;
}
```

**Hover highlight**: On `MouseMove` over overlay, hit-test cursor point against window rects. Draw a `Rectangle` with colored border at matching rect. Convert physical px → WPF logical units via DPI factor.

---

## 4. Free-Form (Lasso) Selection

**Option A — InkCanvas** (simplest):
```csharp
var ink = new InkCanvas { EditingMode = InkCanvasEditingMode.Select,
    Background = Transparent, IsHitTestVisible = true };
// Listen to SelectionChanged; get bounding box of lasso via ink.GetSelectionBounds()
```
InkCanvas lasso uses `IncrementalLassoHitTester` internally. Good for strokes; awkward for pixel region.

**Option B — Polyline on Canvas** (recommended for pixel crop):
```csharp
var points = new PointCollection();
var poly = new Polygon { Stroke = Brushes.White, StrokeThickness = 1.5,
    Fill = new SolidColorBrush(Color.FromArgb(40, 0, 120, 215)) };
canvas.MouseDown += (_, e) => { points.Clear(); capturing = true; };
canvas.MouseMove += (_, e) => { if (capturing) { points.Add(e.GetPosition(canvas)); poly.Points = new(points); }};
canvas.MouseUp += (_, e) => { capturing = false; CropToPolygon(points); };

// Crop: render frozen bitmap into DrawingVisual with polygon clip
static BitmapSource CropToPolygon(PointCollection pts, BitmapSource src)
{
    var dv = new DrawingVisual();
    using var dc = dv.RenderOpen();
    var geo = new StreamGeometry();
    using (var ctx = geo.Open()) {
        ctx.BeginFigure(pts[0], true, true);
        ctx.PolyLineTo(pts.Skip(1).ToList(), true, false);
    }
    dc.PushClip(geo);
    dc.DrawImage(src, new Rect(0, 0, src.PixelWidth, src.PixelHeight));
    var rtb = new RenderTargetBitmap(src.PixelWidth, src.PixelHeight, 96, 96, PixelFormats.Pbgra32);
    rtb.Render(dv);
    return rtb;
}
```

---

## 5. Multi-Monitor Enumeration

Use `System.Windows.Forms.Screen` (add `System.Windows.Forms` reference or use `WindowsForms` interop):
```csharp
foreach (var s in System.Windows.Forms.Screen.AllScreens)
{
    // s.Bounds: physical pixel rect (may have negative X/Y for left/top monitors)
    // s.DeviceName: \\.\DISPLAY1
    // s.Primary: bool
    Console.WriteLine($"{s.DeviceName}: {s.Bounds}, Primary={s.Primary}");
}
```

**Virtual screen origin**: left monitor at X=-1920 means negative coords. BitBlt's `xSrc/ySrc` must use these. `SM_XVIRTUALSCREEN` / `SM_YVIRTUALSCREEN` give the minimum corner.

**Pure P/Invoke alternative** (no WinForms dep):
```csharp
[DllImport("user32.dll")] static extern bool EnumDisplayMonitors(IntPtr hdc, IntPtr clip,
    MonitorEnumProc cb, IntPtr data);
delegate bool MonitorEnumProc(IntPtr hMonitor, IntPtr hdcMonitor, ref RECT rect, IntPtr data);
```

---

## 6. PerMonitorV2 DPI — .NET 8 WPF

**app.manifest** (required, not optional):
```xml
<application xmlns="urn:schemas-microsoft-com:asm.v3">
  <windowsSettings>
    <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">
      PerMonitorV2
    </dpiAwareness>
    <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">
      True/PM
    </dpiAware>
  </windowsSettings>
</application>
```

**csproj** (also needed for .NET 8):
```xml
<ApplicationManifest>app.manifest</ApplicationManifest>
```

**Runtime DPI query**:
```csharp
// Per-visual DPI (WPF):
var dpi = VisualTreeHelper.GetDpi(myWindow);
double scaleX = dpi.DpiScaleX; // e.g. 1.25 for 120 DPI

// Per-monitor raw DPI via P/Invoke:
[DllImport("shcore.dll")] static extern int GetDpiForMonitor(
    IntPtr hMonitor, int dpiType, out uint dpiX, out uint dpiY);
// MDT_EFFECTIVE_DPI = 0

// WPF Window DPI changed event (.NET 4.6.2+):
HwndSource.FromHwnd(hwnd).AddHook(WndProc);
// Handle WM_DPICHANGED (0x02E0)
```

**Key rule**: Capture at physical pixels (BitBlt), display in WPF at logical units. When placing overlay `Rectangle` at physical coords → divide by `dpi.PixelsPerDip` to get WPF logical coords.

---

## Trade-off Summary

| Technique | Pros | Cons |
|-----------|------|------|
| BitBlt | Physical pixels, works with DWM | GDI, needs cleanup |
| CopyFromScreen | Simple | Broken at >100% DPI |
| AllowsTransparency | Easy WPF | Disables GPU accel |
| Windows.Graphics.Capture | Modern, handles protected content | WinRT dep, min Win10 1803 |
| InkCanvas lasso | Built-in | Ink-focused, not pixel-crop |
| Polygon clip | Full control | Manual hit-test |

**Recommendation**: BitBlt for capture + AllowsTransparency overlay with frozen bitmap + Polygon lasso for selection. For .NET 8 targeting Win10+, consider `Windows.Graphics.Capture` as a modern alternative (handles HDR, protected windows).

---

## Unresolved Questions
1. Does the target app need to capture DRM/protected windows (e.g. Netflix)? → Requires `Windows.Graphics.Capture` which can opt-in with `IsCursorCaptureEnabled`.
2. Is cursor inclusion in capture required? BitBlt excludes cursor by default; `CAPTUREBLT` flag may be needed.
3. .NET 8 target minimum Windows version? PerMonitorV2 requires Win10 1703+.

---

## Sources
- [Cyotek: Capturing screenshots using P/Invoke](https://www.cyotek.com/blog/capturing-screenshots-using-csharp-and-p-invoke)
- [Apriorit: Multi-monitor screenshots WinAPI](https://www.apriorit.com/dev-blog/193-multi-monitor-screenshot)
- [Microsoft: Window.AllowsTransparency](https://learn.microsoft.com/en-us/dotnet/api/system.windows.window.allowstransparency?view=windowsdesktop-8.0)
- [Microsoft: Transparent Windows in WPF](https://learn.microsoft.com/en-us/archive/blogs/dwayneneed/transparent-windows-in-wpf)
- [Microsoft: PerMonitorDPI .NET 8](https://learn.microsoft.com/en-us/answers/questions/2033882/how-to-set-permonitor-dpiawareness-for-net-8-windo)
- [Microsoft: Developing Per-Monitor DPI-Aware WPF](https://learn.microsoft.com/en-us/windows/win32/hidpi/declaring-managed-apps-dpi-aware)
- [pinvoke.net: GetWindowRect](https://www.pinvoke.net/default.aspx/user32.getwindowrect)
- [WPF Screen Capture (Win32 samples)](https://github.com/microsoft/Windows.UI.Composition-Win32-Samples/blob/master/dotnet/WPF/ScreenCapture/README.md)
