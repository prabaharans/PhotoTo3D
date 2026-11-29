@echo off
setlocal EnableExtensions

REM ===============================================================
REM  Removes Photo to 3D Wallpaper that was set up by install.bat.
REM
REM  Options:
REM    /purge    also delete saved settings and the downloaded AI models
REM    /silent   no questions or pauses
REM
REM  This script first copies itself to a temp file and runs from
REM  there, so that it can delete its own folder.
REM ===============================================================

if /i "%~1"=="/_tmp" goto :main
copy /y "%~f0" "%TEMP%\photo3d_uninstall.bat" >nul 2>nul
if not exist "%TEMP%\photo3d_uninstall.bat" goto :main
"%TEMP%\photo3d_uninstall.bat" /_tmp %*
exit /b %errorlevel%

:main
title Photo to 3D Wallpaper - Uninstall
set "EXE=PhotoTo3D.exe"
set "APPNAME=Photo to 3D Wallpaper"
set "UNKEY=Software\Microsoft\Windows\CurrentVersion\Uninstall\PhotoTo3D"
set "NOPAUSE="
set "PURGE="
set "RC=0"

:args
if "%~1"=="" goto :argsdone
if /i "%~1"=="/silent" set "NOPAUSE=1"
if /i "%~1"=="/purge" set "PURGE=1"
shift
goto :args
:argsdone

REM ---- find where it was installed ----
set "DEST="
for /f "tokens=2,*" %%A in ('reg query "HKCU\%UNKEY%" /v InstallLocation 2^>nul ^| find "InstallLocation"') do set "DEST=%%B"
if defined DEST goto :found
for /f "tokens=2,*" %%A in ('reg query "HKLM\%UNKEY%" /v InstallLocation 2^>nul ^| find "InstallLocation"') do set "DEST=%%B"
if defined DEST goto :found
if exist "%LocalAppData%\Programs\PhotoTo3D\%EXE%" set "DEST=%LocalAppData%\Programs\PhotoTo3D"
if defined DEST goto :found
if exist "%ProgramFiles%\PhotoTo3D\%EXE%" set "DEST=%ProgramFiles%\PhotoTo3D"
if defined DEST goto :found
echo %APPNAME% does not appear to be installed by install.bat.
echo If you used the PhotoTo3D_Setup installer, remove it in Windows Settings, Apps.
set "RC=1"
goto :finish

:found
REM ---- safety: only ever delete a folder named PhotoTo3D ----
if /i not "%DEST:~-10%"=="\PhotoTo3D" goto :unsafe

echo ============================================================
echo  %APPNAME% - uninstall
echo  Folder: %DEST%
echo ============================================================
if defined NOPAUSE goto :go
choice /m "Remove it now"
if errorlevel 2 goto :cancelled

:go
echo.
echo Closing the app if it is running...
taskkill /im %EXE% /f >nul 2>nul

echo Removing shortcuts...
for %%S in (Programs CommonPrograms DesktopDirectory CommonDesktopDirectory) do call :rmlink %%S

echo Removing right-click menu entries...
for %%H in (HKCU HKLM) do for %%E in (.jpg .jpeg .png .webp .bmp) do reg delete "%%H\Software\Classes\SystemFileAssociations\%%E\shell\PhotoTo3D" /f >nul 2>nul

echo Removing it from Windows Settings, Apps...
reg delete "HKCU\%UNKEY%" /f >nul 2>nul
reg delete "HKLM\%UNKEY%" /f >nul 2>nul

echo Deleting program files...
rmdir /s /q "%DEST%" 2>nul

if not defined PURGE goto :nopurge
echo Deleting saved settings and downloaded AI models...
rmdir /s /q "%APPDATA%\PhotoTo3D" 2>nul
set "HUB=%USERPROFILE%\.cache\huggingface\hub"
if defined HF_HOME set "HUB=%HF_HOME%\hub"
if defined HUGGINGFACE_HUB_CACHE set "HUB=%HUGGINGFACE_HUB_CACHE%"
for %%M in (Small Base Large) do rmdir /s /q "%HUB%\models--depth-anything--Depth-Anything-V2-%%M-hf" 2>nul
:nopurge

if not exist "%DEST%" goto :removed
echo.
echo Some files could not be deleted. Close the app and try again,
echo or run uninstall.bat as administrator if it was installed for all users.
set "RC=1"
goto :finish

:removed
echo.
echo ============================================================
echo  UNINSTALLED
echo  Your converted videos and photos were not touched.
echo ============================================================
goto :finish

:unsafe
echo Refusing to delete an unexpected folder: %DEST%
set "RC=1"
goto :finish

:cancelled
echo Cancelled. Nothing was removed.
goto :finish

:finish
if not defined NOPAUSE pause
if /i not "%~nx0"=="photo3d_uninstall.bat" exit /b %RC%
(goto) 2>nul & del "%~f0"

REM ---------------- helpers ----------------
:rmlink
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('%~1')"`) do if exist "%%D\%APPNAME%.lnk" del /f /q "%%D\%APPNAME%.lnk" 2>nul
exit /b 0
