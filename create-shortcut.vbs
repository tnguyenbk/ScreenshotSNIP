Set Shell = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")

strDir = FSO.GetParentFolderName(WScript.ScriptFullName)
strShortcut = strDir & "\ScreenshotSNIP.lnk"

Set sc = Shell.CreateShortcut(strShortcut)
sc.TargetPath = "pythonw.exe"
sc.Arguments = """" & strDir & "\main.pyw"""
sc.WorkingDirectory = strDir
sc.IconLocation = strDir & "\assets\icon.ico"
sc.WindowStyle = 7
sc.Save

WScript.Echo "Shortcut created: " & strShortcut
