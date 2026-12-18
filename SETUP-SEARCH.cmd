@echo off
setlocal
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
  echo Run START-NEXUS.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" configure_search.py
pause
