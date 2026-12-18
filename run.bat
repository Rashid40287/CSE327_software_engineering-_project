@echo off
title AccessPath v15 - 3D Building Demo
cd /d "%~dp0backend"
set "APP_PORT=8001"
if defined ACCESSPATH_PORT set "APP_PORT=%ACCESSPATH_PORT%"
set "FRONTEND_URL=http://127.0.0.1:%APP_PORT%"
echo ============================================
echo   AccessPath - starting (first time ~1-2 min)
echo ============================================

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment...
    py -3.14 -m venv .venv 2>nul || py -3.13 -m venv .venv 2>nul || py -3.12 -m venv .venv 2>nul || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo ERROR: Python was not found. Install Python 3.14 and try again.
    pause
    exit /b 1
)

echo Installing packages (needs internet the first time)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: could not install packages. Check your internet connection and run again.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -c "import socket,sys; s=socket.socket(); s.settimeout(0.4); sys.exit(1 if s.connect_ex(('127.0.0.1',int(sys.argv[1])))==0 else 0)" "%APP_PORT%"
if errorlevel 1 (
    echo Port %APP_PORT% is already in use. Close the previous AccessPath terminal or set ACCESSPATH_PORT.
    pause
    exit /b 1
)

echo Preparing database...
".venv\Scripts\python.exe" manage.py migrate -v 0
if errorlevel 1 ( pause & exit /b 1 )
".venv\Scripts\python.exe" manage.py seed_pilot
if errorlevel 1 (
    echo Map import failed. See MAP_GUIDE.md. Keep your old database backed up.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   AccessPath is running:
echo     App:    http://127.0.0.1:%APP_PORT%/
echo     Admin:  http://127.0.0.1:%APP_PORT%/admin/   (admin / admin12345)
echo   Keep this window open. Close it to stop.
echo ============================================
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:%APP_PORT%/"
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:%APP_PORT%
pause
