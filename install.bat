@echo off
setlocal EnableExtensions
title Photo to 3D Wallpaper - Install
cd /d "%~dp0"

REM ===============================================================
REM  Installs PhotoTo3D.exe (made by build_all.bat) onto this PC.
REM
REM  Options:
REM    /allusers      install for every user (needs Run as administrator)
REM    /dir "C:\Apps" parent folder (the app goes in a PhotoTo3D subfolder)
REM    /nodesktop     do not create a desktop shortcut
REM    /nocontext     do not add the right-click menu entry for photos
REM    /model small   also download the AI model now (small, base or large)
REM    /silent        no prompts or pauses
REM ===============================================================

set "EXE=PhotoTo3D.exe"
set "APPNAME=Photo to 3D Wallpaper"
set "UNKEY=Software\Microsoft\Windows\CurrentVersion\Uninstall\PhotoTo3D"
set "PARENT=%LocalAppData%\Programs"
set "DESKTOP=1"
set "CONTEXT=1"
set "MODEL="
set "NOPAUSE="
set "ALLUSERS="
set "CUSTOMDIR="

:args
if "%~1"=="" goto :argsdone
if /i "%~1"=="/silent" set "NOPAUSE=1"
if /i "%~1"=="/nodesktop" set "DESKTOP="
if /i "%~1"=="/nocontext" set "CONTEXT="
if /i "%~1"=="/allusers" set "ALLUSERS=1"
if /i "%~1"=="/model" set "MODEL=%~2"
if /i "%~1"=="/model" shift
if /i "%~1"=="/dir" set "PARENT=%~2"
if /i "%~1"=="/dir" set "CUSTOMDIR=1"
if /i "%~1"=="/dir" shift
shift
goto :args
:argsdone

if not defined MODEL goto :modelok
if /i "%MODEL%"=="small" goto :modelok
if /i "%MODEL%"=="base" goto :modelok
if /i "%MODEL%"=="large" goto :modelok
echo Unknown model "%MODEL%". Use small, base or large.
goto :fail
:modelok

set "HIVE=HKCU"
set "PSDESK=DesktopDirectory"
set "PSMENU=Programs"
if not defined ALLUSERS goto :scopeset
net session >nul 2>nul
if errorlevel 1 goto :needadmin
set "HIVE=HKLM"
set "PSDESK=CommonDesktopDirectory"
set "PSMENU=CommonPrograms"
if not defined CUSTOMDIR set "PARENT=%ProgramFiles%"
:scopeset
if "%PARENT:~-1%"=="\" set "PARENT=%PARENT:~0,-1%"
set "DEST=%PARENT%\PhotoTo3D"

echo ============================================================
echo  %APPNAME% - install
echo  Install folder: %DEST%
echo ============================================================

REM ---- find the files to install ----
set "SRC=%~dp0dist\PhotoTo3D"
if exist "%SRC%\%EXE%" goto :havesrc
set "SRC=%~dp0"
if "%SRC:~-1%"=="\" set "SRC=%SRC:~0,-1%"
if exist "%SRC%\%EXE%" goto :havesrc
goto :nosrc
:havesrc
if /i "%SRC%"=="%DEST%" goto :samefolder

call :step "1/5 Closing the app if it is running"
taskkill /im %EXE% /f >nul 2>nul

call :step "2/5 Copying files - this can take a minute"
robocopy "%SRC%" "%DEST%" /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fail
if exist "%~dp0uninstall.bat" copy /y "%~dp0uninstall.bat" "%DEST%\uninstall.bat" >nul
if not exist "%DEST%\uninstall.bat" echo Warning: uninstall.bat was not found, so Windows Settings cannot remove the app.

call :step "3/5 Creating shortcuts"
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('%PSMENU%')"`) do set "MENUDIR=%%D"
call :mklink "%MENUDIR%\%APPNAME%.lnk"
if not defined DESKTOP goto :nodesk
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('%PSDESK%')"`) do set "DESKDIR=%%D"
call :mklink "%DESKDIR%\%APPNAME%.lnk"
:nodesk

call :step "4/5 Adding right-click menu for photos"
if not defined CONTEXT goto :noctx
for %%E in (.jpg .jpeg .png .webp .bmp) do call :ctxadd %%E
:noctx

call :step "5/5 Registering with Windows Settings, Apps"
reg add "%HIVE%\%UNKEY%" /v DisplayName /d "%APPNAME%" /f >nul
reg add "%HIVE%\%UNKEY%" /v DisplayVersion /d "1.0" /f >nul
reg add "%HIVE%\%UNKEY%" /v InstallLocation /d "%DEST%" /f >nul
reg add "%HIVE%\%UNKEY%" /v DisplayIcon /d "%DEST%\%EXE%" /f >nul
reg add "%HIVE%\%UNKEY%" /v UninstallString /d "\"%DEST%\uninstall.bat\"" /f >nul
reg add "%HIVE%\%UNKEY%" /v QuietUninstallString /d "\"%DEST%\uninstall.bat\" /silent" /f >nul
reg add "%HIVE%\%UNKEY%" /v NoModify /t REG_DWORD /d 1 /f >nul
reg add "%HIVE%\%UNKEY%" /v NoRepair /t REG_DWORD /d 1 /f >nul

if not defined MODEL goto :nomodel
echo.
echo Downloading the AI model %MODEL% - internet needed, may take a few minutes...
start "" /wait "%DEST%\%EXE%" --download-model %MODEL%
:nomodel

echo.
echo ============================================================
echo  INSTALLED
echo  Start it from the Start menu: %APPNAME%
echo  Remove it later with Windows Settings, Apps, or run uninstall.bat
echo ============================================================
if not defined NOPAUSE pause
exit /b 0

REM ---------------- error exits ----------------
:nosrc
echo PhotoTo3D.exe was not found.
echo Run build_all.bat first, so that dist\PhotoTo3D\PhotoTo3D.exe exists.
goto :fail
:needadmin
echo /allusers needs administrator rights.
echo Right-click install.bat and choose Run as administrator.
goto :fail
:samefolder
echo This is already the install folder. Run install.bat from the kit folder instead.
goto :fail
:fail
echo.
echo INSTALL FAILED - read the messages above.
if not defined NOPAUSE pause
exit /b 1

REM ---------------- helpers ----------------
:step
echo.
echo ---- %~1
exit /b 0

:mklink
set "LNK=%~1"
set "LNKQ=%LNK:'=''%"
set "TGTQ=%DEST:'=''%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%LNKQ%'); $s.TargetPath='%TGTQ%\%EXE%'; $s.WorkingDirectory='%TGTQ%'; $s.Description='%APPNAME%'; $s.Save()"
exit /b 0

:ctxadd
reg add "%HIVE%\Software\Classes\SystemFileAssociations\%~1\shell\PhotoTo3D" /ve /d "Convert to 3D wallpaper" /f >nul
reg add "%HIVE%\Software\Classes\SystemFileAssociations\%~1\shell\PhotoTo3D\command" /ve /d "\"%DEST%\%EXE%\" \"%%1\"" /f >nul
exit /b 0
