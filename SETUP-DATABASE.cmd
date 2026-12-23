@echo off
setlocal
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
 echo Run START-NEXUS first, then stop it.
 pause
 exit /b 1
)
echo This sets up a separate local PostgreSQL directory using Docker Desktop.
echo Existing SQLite profiles and chats stay in nexus.db. No automatic copy.
choice /M "Continue"
if errorlevel 2 exit /b
.venv\Scripts\python.exe -m pip install -r requirements-postgres.txt && .venv\Scripts\python.exe configure_database.py
pause
