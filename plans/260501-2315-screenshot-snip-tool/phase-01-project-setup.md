# Phase 1 — Project Setup

## Context Links
- [Research: Capture & Overlay](research/researcher-01-capture-overlay.md) — DPI manifest, BitBlt imports
- [Research: Annotation & Settings](research/researcher-02-annotation-settings.md) — H.NotifyIcon, settings patterns

## Overview
- **Priority:** P1 (blocker for all phases)
- **Status:** Complete
- **Effort:** 2h
- **Description:** Create .NET 8 WPF project, configure DPI manifest, add NuGet packages, scaffold App.xaml with single-instance mutex and shutdown mode.

## Key Insights
- PerMonitorV2 requires BOTH app.manifest AND csproj `<ApplicationManifest>` property
- Single instance via named Mutex — check `createdNew` flag on startup
- `ShutdownMode="OnExplicitShutdown"` since app lives in tray (no main window)
- H.NotifyIcon.Wpf is the correct NuGet package for .NET 8 WPF tray

## Requirements
### Functional
- Project compiles and runs as empty WPF app
- Single instance enforced — second launch exits silently
- DPI awareness set to PerMonitorV2

### Non-Functional
- Self-contained publish produces single exe
- Target .NET 8 LTS

## Architecture
```
ScreenshotSNIP.csproj  →  references H.NotifyIcon.Wpf
app.manifest           →  PerMonitorV2 DPI declaration
App.xaml               →  ShutdownMode="OnExplicitShutdown", StartupUri removed
App.xaml.cs            →  Mutex check in OnStartup, base tray placeholder
```

## Related Code Files
- **Create:** `ScreenshotSNIP.csproj`, `app.manifest`, `App.xaml`, `App.xaml.cs`
- **Create:** `assets/icon.ico` (placeholder 32x32)

## Implementation Steps

### 1. Create ScreenshotSNIP.csproj
```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>WinExe</OutputType>
    <TargetFramework>net8.0-windows</TargetFramework>
    <UseWPF>true</UseWPF>
    <ApplicationManifest>app.manifest</ApplicationManifest>
    <ApplicationIcon>assets\icon.ico</ApplicationIcon>
    <PublishSingleFile>true</PublishSingleFile>
    <SelfContained>true</SelfContained>
    <RuntimeIdentifier>win-x64</RuntimeIdentifier>
    <AssemblyName>ScreenshotSNIP</AssemblyName>
    <RootNamespace>ScreenshotSNIP</RootNamespace>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="H.NotifyIcon.Wpf" Version="2.*" />
  </ItemGroup>
</Project>
```

### 2. Create app.manifest
```xml
<?xml version="1.0" encoding="utf-8"?>
<assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1">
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
</assembly>
```

### 3. Create App.xaml
- Remove `StartupUri`
- Set `ShutdownMode="OnExplicitShutdown"`
- Add `Startup="App_OnStartup"`

### 4. Create App.xaml.cs
```csharp
private static Mutex? _mutex;

private void App_OnStartup(object sender, StartupEventArgs e)
{
    _mutex = new Mutex(true, "ScreenshotSNIP_SingleInstance", out bool createdNew);
    if (!createdNew)
    {
        MessageBox.Show("ScreenshotSNIP is already running.", "ScreenshotSNIP");
        Shutdown();
        return;
    }
    // Phase 6 will add tray icon init here
}
```

### 5. Create placeholder icon
- Generate or copy a 32x32 .ico file to `assets/icon.ico`

### 6. Verify
- `dotnet build` succeeds
- `dotnet run` launches, second instance shows message and exits
- Check DPI manifest applied via Process Explorer or `dpiAwareness` API

## Todo List
- [ ] Create .csproj with all properties
- [ ] Create app.manifest (PerMonitorV2)
- [ ] Create App.xaml (no StartupUri, explicit shutdown)
- [ ] Create App.xaml.cs (mutex single-instance)
- [ ] Add assets/icon.ico placeholder
- [ ] NuGet restore H.NotifyIcon.Wpf
- [ ] Verify build + single-instance behavior

## Success Criteria
- `dotnet build` = 0 errors
- Running twice: second instance exits with message
- Published exe is self-contained single file

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| H.NotifyIcon version incompatibility | Low | Med | Pin major version, test on build |
| Manifest not applied | Low | High | Verify via GetProcessDpiAwareness P/Invoke |

## Security Considerations
- Mutex name is app-specific, no privilege escalation risk
- No network access in this phase

## Next Steps
- Phase 2: ScreenCapture.cs + CaptureOverlay (depends on this phase)
- Phase 5: AppSettings.cs (can start in parallel after this phase)
