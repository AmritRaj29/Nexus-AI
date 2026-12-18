@echo off
setlocal
cd /d "%~dp0"
title NEXUS AI - Local workspace
echo NEXUS AI   /   Keep this window open while chatting.
if exist "backend\.venv\Scripts\python.exe" goto run
py -3.12 -V >nul 2>&1
if not errorlevel 1 goto pylauncher
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto direct
where winget >nul 2>&1
if errorlevel 1 goto manual
echo Installing Python 3.12 via Windows Package Manager...
winget install --id Python.Python.3.12 -e --source winget --scope user
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto direct
py -3.12 -V >nul 2>&1
if errorlevel 1 goto manual
:pylauncher
py -3.12 -m venv backend\.venv
if errorlevel 1 goto fail
goto run
:direct
"%LocalAppData%\Programs\Python\Python312\python.exe" -m venv backend\.venv
if errorlevel 1 goto fail
:run
"backend\.venv\Scripts\python.exe" launch.py
if errorlevel 1 goto fail
exit /b 0
:manual
echo Install Python 3.12 from python.org with the Python launcher, then reopen this file.
:fail
echo Setup stopped. Check the error above and README.md.
pause
exit /b 1
