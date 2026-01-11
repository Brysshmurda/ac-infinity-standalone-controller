Set objShell = CreateObject("WScript.Shell")
Set objFSO = CreateObject("Scripting.FileSystemObject")

' Get the directory where this script is located
strScriptPath = objFSO.GetParentFolderName(WScript.ScriptFullName)

' Set working directory and run the app
objShell.CurrentDirectory = strScriptPath
objShell.Run """" & strScriptPath & "\.venv\Scripts\pythonw.exe"" """ & strScriptPath & "\simple_gui_enhanced.py""", 0, False

Set objShell = Nothing
Set objFSO = Nothing
