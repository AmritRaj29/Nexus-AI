@echo off
setlocal
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
  echo Run START-NEXUS.cmd first.
  pause
  exit /b 1
)
echo Downloading the Chromium headless shell for local website checks.
".venv\Scripts\python.exe" -m playwright install chromium --only-shell
if errorlevel 1 (
  echo Installation failed. Check the download message above.
  pause
  exit /b 1
)
echo Ready. In Build website select Open website ZIP or Recheck locally.
pause
