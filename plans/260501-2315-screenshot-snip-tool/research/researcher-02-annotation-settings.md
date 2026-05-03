# Research: WPF Annotation Editor & Settings Patterns
Date: 2026-05-01 | Researcher: 02

---

## 1. InkCanvas — Freehand Drawing

**Setup (XAML):**
```xml
<InkCanvas x:Name="inkCanvas" Background="Transparent"
           EditingMode="Ink" />
```

**Stroke customization (code-behind):**
```csharp
var da = new DrawingAttributes
{
    Color = Colors.Red,
    Width = 3,
    Height = 3,
    StylusTip = StylusTipShape.Ellipse,
    FitToCurve = true,
    IgnorePressure = true   // uniform thickness
};
inkCanvas.DefaultDrawingAttributes = da;
```

**DPI issue (.NET 8):** Known bug #6859 — touch/stylus strokes misaligned under Per-Monitor DPI. Mouse strokes are unaffected.
- Workaround: set `<applicationHighDpiMode>PerMonitorV2</applicationHighDpiMode>` in app manifest AND force `System` DPI awareness for the InkCanvas host window, or use mouse-only mode and skip stylus.
- Upstream fix not merged as of 2025. For screenshot tools (mouse-driven), this is a non-issue.

---

## 2. Shape Annotations on Canvas

**Architecture:** Each annotation = `ContentControl` child of `Canvas`, wrapped in a `ResizeAdorner`.

**Arrow (custom shape):**
```csharp
public class ArrowLine : Shape
{
    public static readonly DependencyProperty X1Property = ...;
    // Store start/end points, override DefiningGeometry:
    protected override Geometry DefiningGeometry
    {
        get {
            var geo = new StreamGeometry();
            using var ctx = geo.Open();
            ctx.BeginFigure(new Point(X1, Y1), true, false);
            ctx.LineTo(new Point(X2, Y2), true, false);
            // arrowhead: two lines at angle from endpoint
            double angle = Math.Atan2(Y2-Y1, X2-X1);
            double len = 12;
            ctx.BeginFigure(new Point(X2, Y2), true, false);
            ctx.LineTo(new Point(X2 - len*Math.Cos(angle-0.4),
                                 Y2 - len*Math.Sin(angle-0.4)), true, false);
            ctx.BeginFigure(new Point(X2, Y2), true, false);
            ctx.LineTo(new Point(X2 - len*Math.Cos(angle+0.4),
                                 Y2 - len*Math.Sin(angle+0.4)), true, false);
            return geo;
        }
    }
}
```

**Rectangle / Ellipse:** use `System.Windows.Shapes.Rectangle` / `Ellipse` added to `Canvas` directly. Set `Canvas.Left/Top` and `Width/Height` via drag.

**Dragging:**
```csharp
shape.MouseLeftButtonDown += (s, e) => { _dragStart = e.GetPosition(canvas); shape.CaptureMouse(); };
shape.MouseMove += (s, e) => {
    if (!shape.IsMouseCaptured) return;
    var pos = e.GetPosition(canvas);
    Canvas.SetLeft(shape, Canvas.GetLeft(shape) + pos.X - _dragStart.X);
    Canvas.SetTop(shape, Canvas.GetTop(shape) + pos.Y - _dragStart.Y);
    _dragStart = pos;
};
shape.MouseLeftButtonUp += (s, e) => shape.ReleaseMouseCapture();
```

**Text overlay:** Add `TextBox` to Canvas with transparent background, no border; commit on Enter/focus-loss.

---

## 3. Highlight Tool

```csharp
var highlight = new Rectangle
{
    Width = selectionRect.Width,
    Height = selectionRect.Height,
    Fill = new SolidColorBrush(Color.FromArgb(80, 255, 255, 0)), // 31% opacity
    IsHitTestVisible = false
};
Canvas.SetLeft(highlight, selectionRect.X);
Canvas.SetTop(highlight, selectionRect.Y);
annotationCanvas.Children.Add(highlight);
```

No special technique needed — semi-transparent `Rectangle` over the image canvas.

---

## 4. Blur / Mosaic (WriteableBitmap)

**Downscale+upscale pixelation on a cropped region:**
```csharp
// source: BitmapSource of full screenshot
// region: Int32Rect of area to pixelate
int blockSize = 10;
var cropped = new CroppedBitmap(source, region);
// Downscale
var small = new TransformedBitmap(cropped,
    new ScaleTransform(1.0/blockSize, 1.0/blockSize));
// Upscale with NearestNeighbor (no interpolation = blocky)
var pixelated = new TransformedBitmap(small,
    new ScaleTransform(blockSize, blockSize));
// Composite back: draw pixelated over original using DrawingVisual
var drawingVisual = new DrawingVisual();
using (var dc = drawingVisual.RenderOpen())
{
    dc.DrawImage(source, new Rect(0, 0, source.PixelWidth, source.PixelHeight));
    dc.DrawImage(pixelated, new Rect(region.X, region.Y, region.Width, region.Height));
}
var result = new RenderTargetBitmap(source.PixelWidth, source.PixelHeight, 96, 96, PixelFormats.Pbgra32);
result.Render(drawingVisual);
```

Key: `BitmapScalingMode.NearestNeighbor` on the upscaled transform gives the mosaic look.
Set on Image: `RenderOptions.SetBitmapScalingMode(img, BitmapScalingMode.NearestNeighbor)`.

---

## 5. Crop with Aspect Ratio

**Adorner-based handles pattern:**
```csharp
public class CropAdorner : Adorner
{
    private readonly Thumb _topLeft, _topRight, _bottomLeft, _bottomRight;
    private Rect _cropRect;
    private double? _aspectRatio; // null = free, else W/H

    public CropAdorner(UIElement adornedElement, double? aspectRatio = null) : base(adornedElement)
    {
        _aspectRatio = aspectRatio;
        // Create 4 corner Thumbs, attach DragDelta handlers
    }

    private void OnThumbDrag(object sender, DragDeltaEventArgs e)
    {
        // Adjust _cropRect based on which thumb dragged
        if (_aspectRatio.HasValue)
        {
            // Lock: after adjusting width, recompute height
            _cropRect = new Rect(_cropRect.X, _cropRect.Y,
                _cropRect.Width, _cropRect.Width / _aspectRatio.Value);
        }
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc)
    {
        dc.DrawRectangle(null, new Pen(Brushes.White, 1), _cropRect);
        // Draw rule-of-thirds grid lines
    }
}
```

**Activating the adorner:**
```csharp
var layer = AdornerLayer.GetAdornerLayer(imageControl);
layer.Add(new CropAdorner(imageControl, aspectRatio: 1.0)); // 1:1
```

---

## 6. Undo / Redo — Command Pattern

```csharp
public interface IAnnotationCommand
{
    void Execute();
    void Undo();
}

public class AddShapeCommand : IAnnotationCommand
{
    private readonly Canvas _canvas;
    private readonly UIElement _shape;
    public AddShapeCommand(Canvas canvas, UIElement shape) { _canvas = canvas; _shape = shape; }
    public void Execute() => _canvas.Children.Add(_shape);
    public void Undo() => _canvas.Children.Remove(_shape);
}

public class AnnotationHistory
{
    private readonly Stack<IAnnotationCommand> _undo = new();
    private readonly Stack<IAnnotationCommand> _redo = new();

    public void Do(IAnnotationCommand cmd)
    {
        cmd.Execute();
        _undo.Push(cmd);
        _redo.Clear();
    }
    public void Undo() { if (_undo.TryPop(out var cmd)) { cmd.Undo(); _redo.Push(cmd); } }
    public void Redo() { if (_redo.TryPop(out var cmd)) { cmd.Execute(); _undo.Push(cmd); } }
}
```

Also wrap `MoveShapeCommand` (stores old/new position) and `DeleteShapeCommand`.

---

## 7. Hardcodet.NotifyIcon.Wpf — .NET 8

**NuGet:** `Hardcodet.NotifyIcon.Wpf` v2.0.1 supports .NET 6+.
Alternative: `H.NotifyIcon` (more actively maintained, supports .NET 8 MAUI/WinUI/WPF).

**XAML (App.xaml resources):**
```xml
<tb:TaskbarIcon x:Key="TrayIcon"
    IconSource="/Assets/icon.ico"
    ToolTipText="ScreenshotSNIP"
    MenuActivation="RightClick"
    TrayLeftMouseDown="TrayIcon_LeftClick">
    <tb:TaskbarIcon.ContextMenu>
        <ContextMenu>
            <MenuItem Header="Open" Command="{Binding OpenCommand}" />
            <MenuItem Header="Exit" Command="{Binding ExitCommand}" />
        </ContextMenu>
    </tb:TaskbarIcon.ContextMenu>
</tb:TaskbarIcon>
```

**Left-click handler (code-behind):**
```csharp
private void TrayIcon_LeftClick(object sender, RoutedEventArgs e)
    => Application.Current.MainWindow?.Show();
```

**App startup (no main window shown):**
```csharp
// App.xaml: ShutdownMode="OnExplicitShutdown"
// App.xaml.cs OnStartup: don't show MainWindow, just init tray icon from resources
```

---

## 8. Settings Persistence (System.Text.Json + AppData)

```csharp
public class AppSettings
{
    public string HotkeyModifiers { get; set; } = "Ctrl+Shift";
    public string HotkeyKey { get; set; } = "S";
    public string SaveFolder { get; set; } = "";
    public string DefaultFormat { get; set; } = "png";
}

public static class SettingsService
{
    private static string Path => System.IO.Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
        "ScreenshotSNIP", "settings.json");

    public static AppSettings Load()
    {
        if (!File.Exists(Path)) return new AppSettings();
        return JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(Path)) ?? new();
    }

    public static void Save(AppSettings s)
    {
        Directory.CreateDirectory(System.IO.Path.GetDirectoryName(Path)!);
        File.WriteAllText(Path, JsonSerializer.Serialize(s, new JsonSerializerOptions { WriteIndented = true }));
    }
}
```

**Hotkey capture in UI:**
```csharp
private void HotkeyBox_KeyDown(object sender, KeyEventArgs e)
{
    e.Handled = true;
    var mods = new List<string>();
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control)) mods.Add("Ctrl");
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Shift)) mods.Add("Shift");
    if (Keyboard.Modifiers.HasFlag(ModifierKeys.Alt)) mods.Add("Alt");
    var key = e.Key == Key.System ? e.SystemKey : e.Key;
    if (key != Key.LeftCtrl && key != Key.RightCtrl &&
        key != Key.LeftShift && key != Key.RightShift &&
        key != Key.LeftAlt && key != Key.RightAlt)
    {
        ((TextBox)sender).Text = string.Join("+", mods) + "+" + key;
        _settings.HotkeyKey = key.ToString();
        _settings.HotkeyModifiers = string.Join("+", mods);
    }
}
```

---

## 9. RegisterHotKey — P/Invoke + HwndSource

```csharp
public class GlobalHotkey : IDisposable
{
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr hWnd, int id, uint fsModifiers, uint vk);
    [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr hWnd, int id);

    const int WM_HOTKEY = 0x0312;
    private HwndSource _source;
    private readonly int _id;
    private readonly Action _callback;

    public GlobalHotkey(Window window, int id, ModifierKeys mod, Key key, Action callback)
    {
        _id = id; _callback = callback;
        var helper = new WindowInteropHelper(window);
        _source = HwndSource.FromHwnd(helper.Handle);
        _source.AddHook(WndProc);
        RegisterHotKey(helper.Handle, id, (uint)mod, (uint)KeyInterop.VirtualKeyFromKey(key));
    }

    private IntPtr WndProc(IntPtr hwnd, int msg, IntPtr wParam, IntPtr lParam, ref bool handled)
    {
        if (msg == WM_HOTKEY && wParam.ToInt32() == _id)
        {
            _callback();
            handled = true;
        }
        return IntPtr.Zero;
    }

    public void Dispose()
    {
        _source.RemoveHook(WndProc);
        UnregisterHotKey(_source.Handle, _id);
    }
}
```

**Registration (in MainWindow.OnSourceInitialized):**
```csharp
protected override void OnSourceInitialized(EventArgs e)
{
    base.OnSourceInitialized(e);
    _hotkey = new GlobalHotkey(this, 1, ModifierKeys.Control | ModifierKeys.Shift,
        Key.S, () => StartScreenshot());
}
```

**Important:** Must call `OnSourceInitialized` (not constructor) — window handle not available earlier.

---

## Trade-offs / Decisions

| Topic | Recommended | Avoided | Reason |
|---|---|---|---|
| Tray icon | `H.NotifyIcon` | `Hardcodet` | More active maintenance, .NET 8 native |
| Blur | TransformedBitmap approach | WriteableBitmapEx | No extra dep, WPF-native |
| Shapes | Canvas + manual drag | 3rd party diagram lib | YAGNI, full control |
| Undo | Stack-based Command | ICommand + WPF binding | Simpler for non-UI operations |

---

## Unresolved Questions

1. Arrow shape: needs rubber-band preview while drawing (track MouseMove before MouseUp) — pattern not covered here.
2. InkCanvas + Canvas layering: z-order when switching tools (ink vs shape mode) needs explicit `EditingMode = None` toggle.
3. Crop adorner: handle hit-testing overlap when image has zoom/scale transform applied needs coordinate transform math.
4. H.NotifyIcon vs Hardcodet: verify H.NotifyIcon NuGet package name (`H.NotifyIcon.Wpf`) and whether it requires `UseWindowsFormsCompatibleContextMenuStrip`.

---

**Sources:**
- [dotnet/wpf DPI issue #6859](https://github.com/dotnet/wpf/issues/6859)
- [WPF Adorners — Microsoft Docs](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/controls/adorners)
- [Hardcodet wpf-notifyicon GitHub](https://github.com/hardcodet/wpf-notifyicon)
- [H.NotifyIcon GitHub](https://github.com/HavenDV/H.NotifyIcon)
- [RegisterHotKey — Magnus Montin blog](https://blog.magnusmontin.net/2015/03/31/implementing-global-hot-keys-in-wpf/)
- [WPF Diagram Designer — CodeProject](https://www.codeproject.com/articles/WPF-Diagram-Designer-Part-1)
- [InkCanvas .NET 8 API](https://learn.microsoft.com/en-us/dotnet/api/system.windows.controls.inkcanvas?view=windowsdesktop-8.0)
