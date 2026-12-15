@echo off
cd /d "%~dp0"
if not "%~1"=="" goto cli
start "" powershell.exe -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0PenBridge.ps1"
exit /b
:cli
"runtime\python.exe" -X utf8 "bridge.py" --preview %*
