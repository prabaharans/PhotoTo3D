@echo off
setlocal
cd /d "%~dp0"
REM Run Photo to 3D Wallpaper straight from the Python source (no build needed).
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :nopy
if not exist srcenv\Scripts\python.exe %PY% -m venv srcenv
if errorlevel 1 goto :fail
if exist srcenv\.deps_ok goto :run
srcenv\Scripts\python.exe -m pip install --upgrade pip
srcenv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :fail
echo ok>srcenv\.deps_ok
:run
srcenv\Scripts\python.exe photo_to_3d_gui.py %*
exit /b 0
:nopy
echo Python 3.10 or newer is needed. Run build_all.bat, which installs it automatically.
:fail
pause
exit /b 1
