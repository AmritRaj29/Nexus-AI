@echo off
setlocal
cd /d "%~dp0backend"
title NEXUS AI - Direct search diagnostics
if not exist ".venv\Scripts\python.exe" (
  echo Run START-NEXUS.cmd first to install the updated dependencies.
  pause
  exit /b 1
)
echo This checks DuckDuckGo and Brave directly using a public Python query.
echo If you configured a Brave API key, one API request may count toward your plan.
choice /M "Run checks"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" check_provider.py both
pause
