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
echo Configured API calls may count against your plan. This checks both engines.
echo Without API keys, Edge or Chrome will open. Complete verification if asked.
choice /M "Run checks"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" check_provider.py both --browser
set "result=%errorlevel%"
pause
exit /b %result%
