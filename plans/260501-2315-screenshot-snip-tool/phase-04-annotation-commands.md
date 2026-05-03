# Phase 4 — Annotation Commands (Undo/Redo)

## Context Links
- [Research: Annotation & Settings](research/researcher-02-annotation-settings.md) — Command pattern, AnnotationHistory
- [Phase 3](phase-03-editor-window.md) — EditorWindow consumes these commands

## Overview
- **Priority:** P2
- **Status:** Complete
- **Effort:** 3h
- **Description:** Implement IAnnotationCommand interface, concrete command types for all editor actions, and AnnotationHistory stack manager. Wire into EditorWindow.

## Key Insights
- Stack-based undo/redo (not ICommand/WPF commanding — simpler for non-UI mutations)
- Each command stores enough state to fully reverse itself
- Redo stack clears on any new action (standard behavior)
- Blur command must store pre-blur image snapshot (heavy but necessary for undo)
- InkCanvas strokes: wrap StrokeCollected/StrokeErasing events
- Crop is destructive to base image — store pre-crop snapshot for undo

## Requirements
### Functional
- Undo reverses last annotation action
- Redo re-applies last undone action
- All editor tools produce commands: pen stroke, add shape, move shape, delete shape, blur region, crop, add text
- Undo/redo buttons + Ctrl+Z / Ctrl+Y
- Undo button disabled when stack empty (same for redo)

### Non-Functional
- Max undo depth: 50 actions (prevent memory bloat from blur/crop snapshots)
- Command execute/undo < 16ms (no UI jank)

## Architecture

### Interface
```csharp
public interface IAnnotationCommand
{
    void Execute();
    void Undo();
    string Description { get; } // for tooltip/debug
}
```

### AnnotationHistory
```csharp
public class AnnotationHistory
{
    private readonly Stack<IAnnotationCommand> _undoStack = new();
    private readonly Stack<IAnnotationCommand> _redoStack = new();
    private const int MaxDepth = 50;

    public event Action? Changed; // notify UI to update button states

    public bool CanUndo => _undoStack.Count > 0;
    public bool CanRedo => _redoStack.Count > 0;

    public void Do(IAnnotationCommand cmd)
    {
        cmd.Execute();
        _undoStack.Push(cmd);
        _redoStack.Clear();
        if (_undoStack.Count > MaxDepth) TrimBottom(_undoStack);
        Changed?.Invoke();
    }

    public void Undo() { if (_undoStack.TryPop(out var c)) { c.Undo(); _redoStack.Push(c); Changed?.Invoke(); } }
    public void Redo() { if (_redoStack.TryPop(out var c)) { c.Execute(); _undoStack.Push(c); Changed?.Invoke(); } }
}
```

### Command types

| Command | Execute | Undo | Stored State |
|---------|---------|------|-------------|
| AddShapeCommand | Canvas.Children.Add(shape) | Canvas.Children.Remove(shape) | canvas ref, shape ref |
| RemoveShapeCommand | Canvas.Children.Remove(shape) | Canvas.Children.Insert(index, shape) | canvas, shape, index |
| MoveShapeCommand | SetLeft/Top to new pos | SetLeft/Top to old pos | shape, oldPos, newPos |
| AddStrokeCommand | InkCanvas.Strokes.Add(stroke) | Strokes.Remove(stroke) | inkCanvas, stroke |
| BlurRegionCommand | Apply blur to BaseImage | Restore pre-blur snapshot | image ref, old BitmapSource, region |
| CropCommand | Replace BaseImage with cropped | Restore pre-crop snapshot + resize | image ref, old BitmapSource, old size |
| AddTextCommand | Add TextBlock to Canvas | Remove TextBlock | canvas, textblock |

## Related Code Files
- **Create:** `AnnotationCommand.cs`
- **Modify:** `EditorWindow.xaml.cs` (wire commands into tool handlers)

## Implementation Steps

### 1. Create AnnotationCommand.cs
Single file containing: IAnnotationCommand, AnnotationHistory, all concrete commands.
Keep in one file since commands are small (5-15 lines each).

### 2. AddShapeCommand
```csharp
public class AddShapeCommand(Canvas canvas, UIElement shape) : IAnnotationCommand
{
    public string Description => "Add shape";
    public void Execute() => canvas.Children.Add(shape);
    public void Undo() => canvas.Children.Remove(shape);
}
```

### 3. RemoveShapeCommand
Store child index for correct re-insertion position on undo.

### 4. MoveShapeCommand
```csharp
public class MoveShapeCommand(UIElement shape, Point oldPos, Point newPos) : IAnnotationCommand
{
    public string Description => "Move shape";
    public void Execute() { Canvas.SetLeft(shape, newPos.X); Canvas.SetTop(shape, newPos.Y); }
    public void Undo() { Canvas.SetLeft(shape, oldPos.X); Canvas.SetTop(shape, oldPos.Y); }
}
```

### 5. AddStrokeCommand
```csharp
public class AddStrokeCommand(InkCanvas ink, Stroke stroke) : IAnnotationCommand
{
    public string Description => "Draw stroke";
    public void Execute() => ink.Strokes.Add(stroke);
    public void Undo() => ink.Strokes.Remove(stroke);
}
```
Wire into InkCanvas.StrokeCollected event (add command WITHOUT calling Execute since stroke already added by InkCanvas).
Use a flag `_suppressStrokeEvent` to avoid double-add on redo.

### 6. BlurRegionCommand
```csharp
public class BlurRegionCommand(Image image, BitmapSource blurredImage, BitmapSource originalImage) : IAnnotationCommand
{
    public string Description => "Blur region";
    public void Execute() => image.Source = blurredImage;
    public void Undo() => image.Source = originalImage;
}
```
Caller computes blurred image BEFORE creating command, passes both versions.

### 7. CropCommand
Similar to blur — stores pre-crop full image. On undo, restores image + editor dimensions.

### 8. Wire into EditorWindow
- Create `AnnotationHistory _history` field
- Each tool handler: create command → `_history.Do(cmd)`
- InkCanvas.StrokeCollected → `_history.Push(new AddStrokeCommand(...))` (no Execute)
- Undo/Redo buttons bound to `_history.CanUndo` / `_history.CanRedo`
- `_history.Changed += UpdateUndoRedoButtons`
- Shape drag: on MouseDown record old pos, on MouseUp create MoveShapeCommand

### 9. Special handling: StrokeCollected
InkCanvas adds strokes automatically. To integrate with undo:
```csharp
inkCanvas.StrokeCollected += (s, e) =>
{
    if (_suppressStroke) return;
    // Push without Execute (stroke already on canvas)
    _history.PushWithoutExecute(new AddStrokeCommand(inkCanvas, e.Stroke));
};
```
Add `PushWithoutExecute` method to AnnotationHistory that skips Execute call.

## Todo List
- [ ] IAnnotationCommand interface
- [ ] AnnotationHistory (Do/Undo/Redo/PushWithoutExecute, Changed event, max depth)
- [ ] AddShapeCommand
- [ ] RemoveShapeCommand (with index preservation)
- [ ] MoveShapeCommand
- [ ] AddStrokeCommand
- [ ] BlurRegionCommand
- [ ] CropCommand
- [ ] AddTextCommand
- [ ] Wire into EditorWindow tool handlers
- [ ] Wire InkCanvas.StrokeCollected
- [ ] Update undo/redo button enabled state
- [ ] Ctrl+Z / Ctrl+Y keyboard bindings

## Success Criteria
- Draw 3 shapes → undo 3 times → canvas empty → redo 3 times → shapes restored
- Blur → undo → original image restored pixel-perfect
- Crop → undo → full image restored with correct dimensions
- Pen strokes undo/redo correctly
- Redo stack clears after any new action
- Max 50 items in undo stack

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Blur/crop undo memory usage | Med | Med | Max depth 50; GC old snapshots when trimmed |
| InkCanvas stroke double-add | Med | Med | PushWithoutExecute + suppress flag |
| Move command lost on fast drag | Low | Low | Record position on MouseDown, commit on MouseUp |

## Security Considerations
- No external data; all in-memory operations
- BitmapSource snapshots pinned in memory — max depth limits exposure

## Next Steps
- Phase 3 integration: all tool handlers call through AnnotationHistory
- Phase 6: no direct dependency
