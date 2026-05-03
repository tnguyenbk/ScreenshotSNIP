# Phase 3 — Editor Window

## Context Links
- [Research: Annotation & Settings](research/researcher-02-annotation-settings.md) — InkCanvas, shapes, blur, crop adorner
- [Phase 2](phase-02-screen-capture.md) — provides BitmapSource input
- [Phase 4](phase-04-annotation-commands.md) — undo/redo wired here

## Overview
- **Priority:** P1
- **Status:** Complete
- **Effort:** 6h
- **Description:** Annotation editor window with toolbar, InkCanvas for freehand, Canvas for shapes (arrow/rect/ellipse/text/highlight), blur/mosaic tool, and crop with aspect ratio lock.

## Key Insights
- Dual-layer: InkCanvas (freehand pen) + Canvas (shapes) stacked in same Grid cell
- Toggle `InkCanvas.EditingMode = None` when using shape tools to prevent ink interference
- Arrow = custom Shape subclass with DefiningGeometry (StreamGeometry arrowhead)
- Blur = TransformedBitmap downscale+upscale with NearestNeighbor, composited via DrawingVisual
- Crop = Adorner with 4 corner Thumbs, optional aspect ratio lock
- Highlight = semi-transparent yellow Rectangle (IsHitTestVisible=false)
- Text = TextBox on Canvas, commit on Enter/focus-loss, convert to TextBlock after commit
- All shape additions go through AnnotationHistory.Do() (Phase 4) for undo/redo
- ImageEditor.cs handles flatten (merge all layers → single BitmapSource) and save to disk

## Requirements
### Functional
- Toolbar: Pen, Arrow, Rectangle, Ellipse, Text, Highlight, Blur, Crop, Undo, Redo, Save, Copy, Cancel
- Color picker (basic: 8 preset colors + custom)
- Stroke width selector (1/2/3/5/8 px)
- Pen: freehand drawing via InkCanvas
- Arrow/Rect/Ellipse: click-drag on canvas, rubber-band preview
- Text: click to place TextBox, type, Enter to commit
- Highlight: drag rect, semi-transparent yellow overlay
- Blur: drag rect over region to pixelate
- Crop: enter crop mode, drag handles, apply crops image
- Save: flatten all layers → save to configured folder
- Copy: flatten → copy BitmapSource to clipboard
- Cancel: close without saving

### Non-Functional
- Editor opens within 300ms of capture completion
- Smooth drag/resize at 60fps for shapes
- Flatten preserves DPI of original capture

## Architecture

### EditorWindow.xaml layout
```
Window (ResizeMode=CanResize, min 400x300)
  DockPanel
    ToolBar (DockPanel.Dock=Top)
      ToggleButtons: Pen|Arrow|Rect|Ellipse|Text|Highlight|Blur|Crop
      Separator
      ColorPicker (8 swatches + custom button)
      StrokeWidth ComboBox
      Separator
      Buttons: Undo|Redo|Save|Copy|Cancel
    ScrollViewer (fills remaining)
      Grid (sized to image)
        Image (original capture, z=0)
        InkCanvas (freehand layer, z=1, Background=Transparent)
        Canvas (shapes layer, z=2, Background=Transparent)
```

### Tool state machine
```
enum EditorTool { Pen, Arrow, Rectangle, Ellipse, Text, Highlight, Blur, Crop }

Pen       → InkCanvas.EditingMode = Ink
Arrow     → InkCanvas.EditingMode = None, Canvas handles mouse
Rect      → same
Ellipse   → same
Text      → InkCanvas.EditingMode = None, click places TextBox
Highlight → same as Rect but semi-transparent fill
Blur      → drag rect, on release apply pixelation to underlying image
Crop      → show CropAdorner, apply crops the base image
```

### ImageEditor.cs — Static utility
```
Flatten(Image, InkCanvas, Canvas) → BitmapSource  [RenderTargetBitmap]
ApplyBlur(BitmapSource, Int32Rect, int blockSize) → BitmapSource
SaveToFile(BitmapSource, string path, ImageFormat) → void
```

## Related Code Files
- **Create:** `EditorWindow.xaml`, `EditorWindow.xaml.cs`, `ImageEditor.cs`
- **Read:** `AnnotationCommand.cs` (Phase 4, wired here)

## Implementation Steps

### 1. EditorWindow.xaml — Layout
Toolbar with ToggleButtons (grouped via shared Checked handler to enforce single selection).
ScrollViewer containing Grid with Image + InkCanvas + Canvas layers.

### 2. EditorWindow.xaml.cs — Constructor
```csharp
public EditorWindow(BitmapSource capturedImage)
{
    InitializeComponent();
    BaseImage.Source = capturedImage;
    // Size window to image (capped at screen bounds)
    Width = Math.Min(capturedImage.PixelWidth / VisualTreeHelper.GetDpi(this).PixelsPerDip + 80,
                     SystemParameters.WorkArea.Width * 0.9);
    Height = Math.Min(capturedImage.PixelHeight / VisualTreeHelper.GetDpi(this).PixelsPerDip + 120,
                      SystemParameters.WorkArea.Height * 0.9);
}
```

### 3. Tool selection handler
When tool changes: set InkCanvas.EditingMode, update cursor, reset any in-progress shape.

### 4. Pen tool
Set `InkCanvas.EditingMode = InkCanvasEditingMode.Ink`.
Apply `DefaultDrawingAttributes` from current color/width.
Wrap stroke addition in AddStrokeCommand (Phase 4).

### 5. Shape tools (Arrow, Rectangle, Ellipse)
On Canvas MouseDown: create shape, set initial position.
On MouseMove: rubber-band resize (update Width/Height or endpoint).
On MouseUp: finalize shape, push AddShapeCommand.

**Arrow implementation:**
```csharp
public class ArrowLine : Shape
{
    // DependencyProperties: X1, Y1, X2, Y2
    protected override Geometry DefiningGeometry { get { /* StreamGeometry with arrowhead */ } }
}
```

### 6. Text tool
Click on canvas → place TextBox at click point.
Enter/FocusLost → convert TextBox to TextBlock (non-editable), push AddShapeCommand.
Double-click TextBlock → convert back to TextBox for editing.

### 7. Highlight tool
Same as Rectangle but: `Fill = Color.FromArgb(80, 255, 255, 0)`, `IsHitTestVisible = false`.

### 8. Blur tool
Drag rect on canvas → on release:
```csharp
var region = new Int32Rect(physX, physY, physW, physH);
BaseImage.Source = ImageEditor.ApplyBlur((BitmapSource)BaseImage.Source, region, blockSize: 10);
```
Push BlurCommand (stores original image for undo).

### 9. ImageEditor.ApplyBlur
```csharp
public static BitmapSource ApplyBlur(BitmapSource source, Int32Rect region, int blockSize)
{
    var cropped = new CroppedBitmap(source, region);
    var small = new TransformedBitmap(cropped, new ScaleTransform(1.0/blockSize, 1.0/blockSize));
    var pixelated = new TransformedBitmap(small, new ScaleTransform(blockSize, blockSize));
    // Composite back via DrawingVisual
    var dv = new DrawingVisual();
    RenderOptions.SetBitmapScalingMode(dv, BitmapScalingMode.NearestNeighbor);
    using (var dc = dv.RenderOpen())
    {
        dc.DrawImage(source, new Rect(0, 0, source.PixelWidth, source.PixelHeight));
        dc.DrawImage(pixelated, new Rect(region.X, region.Y, region.Width, region.Height));
    }
    var rtb = new RenderTargetBitmap(source.PixelWidth, source.PixelHeight, source.DpiX, source.DpiY, PixelFormats.Pbgra32);
    rtb.Render(dv);
    return rtb;
}
```

### 10. Crop tool
Activate CropAdorner on the Image control.
Adorner has 4 Thumb handles at corners + drag to move crop rect.
Aspect ratio lock: ComboBox options (Free, 1:1, 4:3, 16:9).
Apply: crop BaseImage.Source, remove adorner, resize editor.

### 11. ImageEditor.Flatten
```csharp
public static BitmapSource Flatten(Image baseImage, InkCanvas ink, Canvas shapes)
{
    // Render the containing Grid to RenderTargetBitmap
    var grid = (Grid)baseImage.Parent;
    var rtb = new RenderTargetBitmap(
        (int)(grid.ActualWidth * dpiScale), (int)(grid.ActualHeight * dpiScale),
        96 * dpiScale, 96 * dpiScale, PixelFormats.Pbgra32);
    rtb.Render(grid);
    return rtb;
}
```

### 12. ImageEditor.SaveToFile
```csharp
public static string SaveToFile(BitmapSource image, string folder, string format, string pattern)
{
    BitmapEncoder encoder = format.ToLower() switch
    {
        "jpg" or "jpeg" => new JpegBitmapEncoder { QualityLevel = 95 },
        "bmp" => new BmpBitmapEncoder(),
        _ => new PngBitmapEncoder()
    };
    encoder.Frames.Add(BitmapFrame.Create(image));
    string filename = GenerateFilename(pattern, format);
    string path = Path.Combine(folder, filename);
    using var fs = File.Create(path);
    encoder.Save(fs);
    return path;
}
```

### 13. Save/Copy/Cancel buttons
- Save: Flatten → SaveToFile → ClipboardHelper.CopyPath (Phase 5) → Close
- Copy: Flatten → Clipboard.SetImage → Close
- Cancel: Close without action

### 14. Keyboard shortcuts
- Ctrl+Z → Undo, Ctrl+Y → Redo
- Ctrl+S → Save, Ctrl+C → Copy
- Escape → Cancel

## Todo List
- [ ] EditorWindow.xaml — toolbar + layered canvas
- [ ] Tool selection state machine
- [ ] Pen tool (InkCanvas integration)
- [ ] ArrowLine custom Shape class
- [ ] Rectangle/Ellipse drag-to-draw
- [ ] Text tool (TextBox → TextBlock)
- [ ] Highlight tool
- [ ] Blur tool (drag rect + pixelate)
- [ ] ImageEditor.ApplyBlur
- [ ] Crop adorner with aspect ratio
- [ ] ImageEditor.Flatten
- [ ] ImageEditor.SaveToFile (PNG/JPG/BMP)
- [ ] Save/Copy/Cancel button handlers
- [ ] Keyboard shortcuts
- [ ] Color picker + stroke width controls

## Success Criteria
- All 8 tools functional: pen, arrow, rect, ellipse, text, highlight, blur, crop
- Blur produces visible pixelation effect
- Crop with 1:1 ratio produces square output
- Save produces valid PNG/JPG/BMP at original DPI
- Flatten merges all layers without artifacts

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| InkCanvas z-order conflict with Canvas shapes | Med | Med | Toggle EditingMode=None for shape tools |
| Flatten DPI mismatch | Med | High | Use source image DPI for RenderTargetBitmap |
| Blur on large regions slow | Low | Med | Limit to regions <2000px or use smaller blockSize |
| Crop adorner hit-test overlap | Low | Med | Higher z-order for adorner thumbs |

## Security Considerations
- Saved images may contain sensitive screen content — save to user-specified folder only
- No temp files left behind after cancel

## Next Steps
- Phase 4: Wire AnnotationHistory into all shape/tool operations
- Phase 6: Wire editor open from post-capture flow
