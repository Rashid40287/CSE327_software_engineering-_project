@echo off
title AccessPath tests
cd /d "%~dp0backend"
set PYTHONIOENCODING=utf-8
if not exist ".venv\Scripts\python.exe" (
    echo Run run.bat once first.
    pause
    exit /b 1
)
echo ===== 98 automated tests =====
".venv\Scripts\python.exe" manage.py test
echo.
echo ===== Performance test: 500 nodes, 1000 paths, 5 users =====
".venv\Scripts\python.exe" manage.py perf_test
pause
