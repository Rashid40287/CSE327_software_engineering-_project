@echo off
title AccessPath design patterns
cd /d "%~dp0backend"
set PYTHONIOENCODING=utf-8
if not exist ".venv\Scripts\python.exe" (
    echo Run run.bat once first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" manage.py migrate -v 0
".venv\Scripts\python.exe" manage.py seed_pilot >nul
".venv\Scripts\python.exe" manage.py show_patterns
pause
