@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Execute iniciar-windows.bat primeiro.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" backup_local.py
pause
