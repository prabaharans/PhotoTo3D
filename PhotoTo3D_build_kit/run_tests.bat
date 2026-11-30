@echo off
setlocal EnableExtensions
title Photo to 3D - Run tests
cd /d "%~dp0"

set "REAL="
set "NOPAUSE="
for %%A in (%*) do (
    if /i "%%A"=="/real" set "REAL=1"
    if /i "%%A"=="/silent" set "NOPAUSE=1"
)

echo ============================================================
echo  Photo to 3D Wallpaper - automated tests
echo  Options:  /real  also test with the real AI model (downloads it)
echo            /silent  no pause at the end
echo ============================================================

REM Use the build environment if build_all.bat already made one
set "PYEXE=%~dp0buildenv\Scripts\python.exe"
if exist "%PYEXE%" goto :run

if defined REAL goto :needbuild

REM Otherwise use (or create) a small test-only environment
set "PYEXE=%~dp0testenv\Scripts\python.exe"
if exist "%PYEXE%" goto :run
set "BASEPY="
where py >nul 2>nul && set "BASEPY=py -3"
if not defined BASEPY where python >nul 2>nul && set "BASEPY=python"
if not defined BASEPY goto :nopy
echo Creating a small test environment (one time, about a minute)...
%BASEPY% -m venv testenv
if errorlevel 1 goto :fail
"%PYEXE%" -m pip install pillow numpy opencv-python-headless imageio imageio-ffmpeg
if errorlevel 1 goto :fail

:run
set "PHOTO3D_REAL_MODEL="
if defined REAL set "PHOTO3D_REAL_MODEL=1"
echo.
"%PYEXE%" -m unittest discover -s tests -v
if errorlevel 1 goto :failed

echo.
echo ============================================================
echo  ALL TESTS PASSED
echo ============================================================
if not defined NOPAUSE pause
exit /b 0

:failed
echo.
echo ============================================================
echo  SOME TESTS FAILED - read the messages above
echo ============================================================
if not defined NOPAUSE pause
exit /b 1

:needbuild
echo The real-model test needs the full build environment.
echo Run build_all.bat once first, then run:  run_tests.bat /real
goto :fail

:nopy
echo Python 3.10 or newer is needed. Run build_all.bat, which installs it automatically.
goto :fail

:fail
if not defined NOPAUSE pause
exit /b 1
