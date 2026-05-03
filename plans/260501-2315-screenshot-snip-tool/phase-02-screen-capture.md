# Phase 2 — Screen Capture + Overlay

## Context Links
- [Research: Capture & Overlay](research/researcher-01-capture-overlay.md) — BitBlt, EnumWindows, Polygon lasso, DPI
- [Phase 1](phase-01-project-setup.md) — project must build first

## Overview
- **Priority:** P1
- **Status:** Complete
- **Effort:** 6h
- **Description:** Implement BitBlt screen capture (multi-monitor aware) and fullscreen transparent overlay supporting rectangular drag, free-form lasso, and window selection modes.

## Key Insights
- BitBlt captures physical pixels; WPF overlay uses logical units → must convert via DPI scale factor
- Freeze technique: capture BEFORE overlay appears, use captured bitmap as overlay background
- Show overlay with `Opacity=0`, capture, set frozen image, then `Opacity=1`
- Virtual screen can have negative X/Y (left/top monitors) — use SM_XVIRTUALSCREEN/SM_YVIRTUALSCREEN
- DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS) > GetWindowRect for accurate window bounds
- Free-form: Polygon on Canvas preferred over InkCanvas lasso for pixel-accurate crop
- Window mode: EnumWindows to collect visible window rects, highlight on hover, click to select

## Requirements
### Functional
- `ScreenCapture.CaptureVirtualScreen()` → returns BitmapSource of entire virtual desktop
- `ScreenCapture.CaptureRegion(Int32Rect)` → crops from virtual screen bitmap
- `ScreenCapture.GetVisibleWindows()` → list of (hwnd, rect, title)
- `CaptureOverlay` shows frozen desktop, supports 3 selection modes via enum
- Rectangular: click-drag draws selection rectangle, release captures region
- Free-form: click-drag draws polygon path, release captures polygon bounds
- Window: hover highlights window rect, click captures that window
- Fullscreen: immediate capture (no overlay needed, handled in App.xaml.cs)
- ESC cancels overlay

### Non-Functional
- Works across multi-monitor with mixed DPI
- Overlay appears within 200ms of trigger
- No memory leaks from GDI handles (cleanup in finally blocks)

## Architecture

### Data Flow
```
Trigger (hotkey/tray) 
  → ScreenCapture.CaptureVirtualScreen()     [GDI BitBlt → System.Drawing.Bitmap → BitmapSource]
  → new CaptureOverlay(frozenBitmap, mode)    [fullscreen, frozen bg, selection UI]
  → User selects region                       [rect/polygon/window click]
  → ScreenCapture.CaptureRegion(selection)    [crop from frozen bitmap]
  → Return BitmapSource to caller             [via event/callback]
```

### CaptureOverlay Modes
```csharp
public enum CaptureMode { Rectangle, FreeForm, Window, Fullscreen }
```

### ScreenCapture.cs — Static utility class
```
CaptureVirtualScreen() → BitmapSource
CaptureRegion(BitmapSource, Int32Rect) → BitmapSource
CapturePolygon(BitmapSource, PointCollection) → BitmapSource
GetVisibleWindows() → List<WindowInfo>
BitmapToBitmapSource(Bitmap) → BitmapSource  [conversion helper]
```

### CaptureOverlay.xaml/.cs — Window
```
XAML: AllowsTransparency=True, WindowStyle=None, Topmost=True
  Grid:
    Image (frozen desktop, dimmed via Opacity=0.85)
    Canvas (selection drawing — rect/polygon/window highlight)
    
Code-behind:
  Mode property → switches mouse handler behavior
  MouseDown/Move/Up → draw selection shape
  KeyDown ESC → close
  Completed event → returns cropped BitmapSource
```

## Related Code Files
- **Create:** `ScreenCapture.cs`, `CaptureOverlay.xaml`, `CaptureOverlay.xaml.cs`
- **Read:** `App.xaml.cs` (will be wired in Phase 6)

## Implementation Steps

### 1. ScreenCapture.cs — P/Invoke declarations
All BitBlt + GDI imports, GetSystemMetrics, EnumWindows, DwmGetWindowAttribute.
Define RECT struct, WindowInfo record, SRCCOPY const.

### 2. ScreenCapture.CaptureVirtualScreen()
```csharp
public static BitmapSource CaptureVirtualScreen()
{
    int x = GetSystemMetrics(SM_XVIRTUALSCREEN);
    int y = GetSystemMetrics(SM_YVIRTUALSCREEN);
    int w = GetSystemMetrics(SM_CXVIRTUALSCREEN);
    int h = GetSystemMetrics(SM_CYVIRTUALSCREEN);
    
    IntPtr desktopDC = GetDC(IntPtr.Zero);
    IntPtr memDC = CreateCompatibleDC(desktopDC);
    IntPtr hBitmap = CreateCompatibleBitmap(desktopDC, w, h);
    IntPtr old = SelectObject(memDC, hBitmap);
    try
    {
        BitBlt(memDC, 0, 0, w, h, desktopDC, x, y, SRCCOPY);
        var bmp = System.Drawing.Image.FromHbitmap(hBitmap);
        return BitmapToBitmapSource(bmp);
    }
    finally
    {
        SelectObject(memDC, old);
        DeleteObject(hBitmap);
        DeleteDC(memDC);
        ReleaseDC(IntPtr.Zero, desktopDC);
    }
}
```
Store virtual screen offset (x, y) as static fields for coordinate translation.

### 3. CaptureRegion + CapturePolygon
- `CaptureRegion`: use `CroppedBitmap(source, Int32Rect)`
- `CapturePolygon`: DrawingVisual + StreamGeometry clip + RenderTargetBitmap (from research)

### 4. GetVisibleWindows()
EnumWindows callback → filter IsWindowVisible + has title → DwmGetWindowAttribute for bounds.
Return `List<WindowInfo>` where `WindowInfo(IntPtr Hwnd, Rect Bounds, string Title)`.

### 5. BitmapToBitmapSource helper
```csharp
static BitmapSource BitmapToBitmapSource(System.Drawing.Bitmap bmp)
{
    var hBitmap = bmp.GetHbitmap();
    try
    {
        return Imaging.CreateBitmapSourceFromHBitmap(
            hBitmap, IntPtr.Zero, Int32Rect.Empty,
            BitmapSizeOptions.FromEmptyOptions());
    }
    finally { DeleteObject(hBitmap); }
}
```

### 6. CaptureOverlay.xaml
```xml
<Window AllowsTransparency="True" WindowStyle="None" Topmost="True"
        WindowState="Maximized" ShowInTaskbar="False"
        Background="Transparent" Cursor="Cross">
    <Grid>
        <Image x:Name="FrozenDesktop" Stretch="Fill" Opacity="0.85"/>
        <Canvas x:Name="SelectionCanvas" Background="Transparent"/>
        <!-- Dimension label (shows WxH during drag) -->
        <TextBlock x:Name="DimensionLabel" Visibility="Collapsed"
                   Foreground="White" FontSize="12" Background="#80000000"
                   Padding="4,2" />
    </Grid>
</Window>
```

### 7. CaptureOverlay.xaml.cs — Rectangle mode
- `MouseLeftButtonDown`: record start point, create `Rectangle` shape (dashed border, semi-transparent fill)
- `MouseMove`: update Rectangle width/height, show dimension label
- `MouseLeftButtonUp`: convert logical coords → physical pixels (multiply by DPI scale), call CaptureRegion

### 8. CaptureOverlay.xaml.cs — Free-form mode
- `MouseLeftButtonDown`: start new PointCollection, create Polygon on canvas
- `MouseMove`: add points to collection, update Polygon.Points
- `MouseLeftButtonUp`: close polygon, call CapturePolygon

### 9. CaptureOverlay.xaml.cs — Window mode
- On load: call GetVisibleWindows(), cache list
- `MouseMove`: hit-test cursor against window rects, draw highlight Rectangle at matched window
- `MouseLeftButtonDown`: capture the highlighted window's rect region
- Convert physical rects to logical coords for overlay display

### 10. Common overlay logic
- ESC → close overlay, fire Cancelled event
- Completed event: `event Action<BitmapSource>? RegionCaptured`
- DPI conversion helper: `Point LogicalToPhysical(Point logical)` using `VisualTreeHelper.GetDpi(this)`

### 11. Multi-monitor overlay
For multi-monitor: set overlay window to cover virtual screen bounds (not just primary).
```csharp
// In overlay Loaded event:
Left = SystemParameters.VirtualScreenLeft;
Top = SystemParameters.VirtualScreenTop;
Width = SystemParameters.VirtualScreenWidth;
Height = SystemParameters.VirtualScreenHeight;
WindowState = WindowState.Normal; // don't use Maximized — only covers primary
```

## Todo List
- [ ] ScreenCapture.cs — P/Invoke declarations + structs
- [ ] CaptureVirtualScreen() with GDI cleanup
- [ ] BitmapToBitmapSource helper
- [ ] CaptureRegion (CroppedBitmap)
- [ ] CapturePolygon (DrawingVisual + clip)
- [ ] GetVisibleWindows (EnumWindows + DWM bounds)
- [ ] CaptureOverlay.xaml layout
- [ ] Rectangle selection mode
- [ ] Free-form selection mode
- [ ] Window selection mode (hover highlight + click)
- [ ] ESC to cancel
- [ ] Dimension label during drag
- [ ] DPI coordinate conversion
- [ ] Multi-monitor overlay positioning
- [ ] GDI handle leak testing

## Success Criteria
- Rectangular capture works on single monitor at 100% and 150% DPI
- Multi-monitor capture includes all monitors with correct positioning
- Free-form captures polygon-shaped region (transparent outside)
- Window mode highlights correct window on hover, captures on click
- ESC closes overlay without capture
- No GDI handle leaks (verify via Task Manager handles count)

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| GDI handle leak | Med | High | try/finally on all GDI ops, test with handle counter |
| DPI coord mismatch | Med | High | Unit test: known coords at 150% DPI → verify pixel output |
| Overlay appears in capture | Low | High | Freeze technique: capture before show, opacity trick |
| Multi-monitor negative coords | Med | Med | Use SM_XVIRTUALSCREEN, test with negative-offset monitor |
| AllowsTransparency perf | Low | Low | Overlay is short-lived; acceptable for screenshot tool |

## Security Considerations
- BitBlt captures everything visible — no DRM/protected content handling
- No elevation needed; runs in user context
- GDI resources must be freed to prevent system resource exhaustion

## Next Steps
- Phase 3: EditorWindow receives BitmapSource from overlay
- Phase 6: Wire overlay trigger from tray/hotkey
