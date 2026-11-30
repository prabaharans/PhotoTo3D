@echo off
setlocal EnableExtensions
title Photo to 3D - Automatic build
cd /d "%~dp0"

set "REBUILD="
set "NOPAUSE="
set "SKIPTESTS="
set "DOINSTALL="
for %%A in (%*) do (
    if /i "%%A"=="/rebuild" set "REBUILD=1"
    if /i "%%A"=="/silent" set "NOPAUSE=1"
    if /i "%%A"=="/skiptests" set "SKIPTESTS=1"
    if /i "%%A"=="/install" set "DOINSTALL=1"
)

echo ============================================================
echo  Photo to 3D Wallpaper - fully automatic build
echo  Installs anything missing, builds the app and the installer.
echo  Options:  /rebuild  fresh build   /silent  no prompts
echo            /skiptests  skip tests   /install  install the app when done
echo ============================================================

REM ---------------------------------------------------------------
call :step "1/7 Checking files"
if not exist "photo_to_3d_gui.py" goto :missing
if not exist "installer.iss" goto :missing
if not defined SKIPTESTS if not exist "tests\test_photo_to_3d.py" goto :missing

REM ---------------------------------------------------------------
call :step "2/7 Looking for Python 3.10 to 3.13"
call :findpy
if defined PYEXE goto :havepy
echo Python not found. Installing Python 3.12 with winget...
where winget >nul 2>nul || goto :nowinget
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
call :findpy
if not defined PYEXE goto :nopython
:havepy
echo Using: %PYEXE%

REM ---------------------------------------------------------------
call :step "3/7 Preparing build environment (first time takes several minutes)"
if not exist "buildenv\Scripts\python.exe" "%PYEXE%" -m venv buildenv
if not exist "buildenv\Scripts\python.exe" goto :fail
if exist "buildenv\.deps_ok" goto :depsdone
"buildenv\Scripts\python.exe" -m pip install --upgrade pip
"buildenv\Scripts\python.exe" -m pip install torch transformers pillow numpy opencv-python-headless imageio imageio-ffmpeg pyinstaller
if errorlevel 1 goto :fail
echo ok>"buildenv\.deps_ok"
:depsdone

REM ---------------------------------------------------------------
call :step "4/7 Running automated tests"
if defined SKIPTESTS echo Skipped because of /skiptests.
if defined SKIPTESTS goto :testsdone
"buildenv\Scripts\python.exe" -m unittest discover -s tests
if errorlevel 1 goto :testsfailed
echo All tests passed.
:testsdone

REM ---------------------------------------------------------------
call :step "5/7 Building PhotoTo3D.exe (can take 10+ minutes)"
if defined REBUILD goto :dobuild
if exist "dist\PhotoTo3D\PhotoTo3D.exe" echo Already built, skipping. Use /rebuild to force a fresh build.
if exist "dist\PhotoTo3D\PhotoTo3D.exe" goto :built
:dobuild
"buildenv\Scripts\pyinstaller.exe" --noconfirm --clean --onedir --windowed --name PhotoTo3D ^
  --collect-all transformers --collect-all imageio_ffmpeg --collect-all imageio ^
  --collect-all torch --collect-all tokenizers --collect-all safetensors ^
  photo_to_3d_gui.py
if errorlevel 1 goto :fail
if not exist "dist\PhotoTo3D\PhotoTo3D.exe" goto :fail
:built

REM ---------------------------------------------------------------
call :step "6/7 Looking for Inno Setup (installer maker)"
call :findiscc
if defined ISCC goto :haveiscc
echo Inno Setup not found. Installing it with winget (may show an admin prompt)...
where winget >nul 2>nul || goto :nowinget
winget install -e --id JRSoftware.InnoSetup --silent --accept-package-agreements --accept-source-agreements
call :findiscc
if not defined ISCC goto :noinno
:haveiscc
echo Using: %ISCC%

REM ---------------------------------------------------------------
call :step "7/7 Building the installer"
"%ISCC%" installer.iss
if errorlevel 1 goto :fail
if not exist "installer\PhotoTo3D_Setup.exe" goto :fail

echo.
echo ============================================================
echo  SUCCESS
echo  Installer: %~dp0installer\PhotoTo3D_Setup.exe
echo ============================================================
if defined DOINSTALL call "%~dp0install.bat" /silent
if not defined NOPAUSE explorer "%~dp0installer"
if not defined NOPAUSE pause
exit /b 0

REM ---------------- error exits ----------------
:missing
echo Keep photo_to_3d_gui.py, installer.iss and the tests folder next to this file.
goto :fail
:testsfailed
echo.
echo Tests failed, so the build was stopped. Fix the problem, or run with /skiptests.
goto :fail
:nowinget
echo winget is not available on this PC. Install the missing tool manually:
echo   Python 3.12:  https://www.python.org/downloads/   (tick Add Python to PATH)
echo   Inno Setup 6: https://jrsoftware.org/isdl.php
echo Then run this file again.
goto :fail
:nopython
echo Python was installed but could not be found yet.
echo Close this window and run build_all.bat again.
goto :fail
:noinno
echo Inno Setup was installed but could not be found yet.
echo Close this window and run build_all.bat again.
goto :fail
:fail
echo.
echo BUILD FAILED - read the messages above.
if not defined NOPAUSE pause
exit /b 1

REM ---------------- helpers ----------------
:step
echo.
echo ---- %~1
exit /b 0

:findpy
set "PYEXE="
call :trypy py -3.12
call :trypy py -3.11
call :trypy py -3.13
call :trypy py -3.10
call :trypy python
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" call :trypy "%LocalAppData%\Programs\Python\Python312\python.exe"
exit /b 0

:trypy
if defined PYEXE exit /b 0
%1 %2 -c "import sys;sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
%1 %2 -c "import sys;print(sys.executable)" >"%TEMP%\pyexe_photo3d.txt" 2>nul
set /p PYEXE=<"%TEMP%\pyexe_photo3d.txt"
exit /b 0

:findiscc
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
exit /b 0
