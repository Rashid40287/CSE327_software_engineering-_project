@echo off
title AccessPath - show one account in the database
cd /d "%~dp0backend"
set PYTHONIOENCODING=utf-8
if not exist ".venv\Scripts\python.exe" (
    echo Run run.bat once first.
    pause
    exit /b 1
)
echo.
set /p EMAIL=Type the email you registered with, then press Enter: 
".venv\Scripts\python.exe" manage.py show_database --user %EMAIL%
echo.
pause
