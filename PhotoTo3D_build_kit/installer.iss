; Inno Setup script for Photo to 3D Wallpaper
; Build with build_installer.bat (needs Inno Setup 6: https://jrsoftware.org/isinfo.php)

#define MyAppName "Photo to 3D Wallpaper"
#define MyAppVersion "1.0"
#define MyAppExe "PhotoTo3D.exe"

[Setup]
AppId={{B7C1F6E2-5A4D-4E0B-9C57-3D1E8A6F2A11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\PhotoTo3D
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=installer
OutputBaseFilename=PhotoTo3D_Setup
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExe}
; If the build is bigger than 2 GB compressed, uncomment the next line:
; DiskSpanning=yes

[Types]
Name: "full"; Description: "Full install (download the Small AI model now)"
Name: "compact"; Description: "Compact install (no model download)"
Name: "custom"; Description: "Custom install"; Flags: iscustom

[Components]
Name: "main"; Description: "Photo to 3D Wallpaper program"; Types: full compact custom; Flags: fixed
Name: "model_small"; Description: "Download AI depth model: Small (fast, ~100 MB)"; Types: full
Name: "model_base"; Description: "Download AI depth model: Base (balanced, ~400 MB)"
Name: "model_large"; Description: "Download AI depth model: Large (best quality, ~1.3 GB)"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "contextmenu"; Description: "Add ""Convert to 3D wallpaper"" to the right-click menu of photos (JPG, PNG, WEBP, BMP)"; GroupDescription: "Integration:"

[Files]
Source: "dist\PhotoTo3D\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion; Components: main

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; Right-click menu entries (per user, or all users if installed as admin)
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PhotoTo3D"; ValueType: string; ValueName: ""; ValueData: "Convert to 3D wallpaper"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpg\shell\PhotoTo3D\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PhotoTo3D"; ValueType: string; ValueName: ""; ValueData: "Convert to 3D wallpaper"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.jpeg\shell\PhotoTo3D\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PhotoTo3D"; ValueType: string; ValueName: ""; ValueData: "Convert to 3D wallpaper"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.png\shell\PhotoTo3D\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PhotoTo3D"; ValueType: string; ValueName: ""; ValueData: "Convert to 3D wallpaper"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webp\shell\PhotoTo3D\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PhotoTo3D"; ValueType: string; ValueName: ""; ValueData: "Convert to 3D wallpaper"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.bmp\shell\PhotoTo3D\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu

[Run]
; Optional AI model downloads, run as the normal user so the model lands in their cache
Filename: "{app}\{#MyAppExe}"; Parameters: "--download-model small"; StatusMsg: "Downloading AI model (Small)..."; Components: model_small; Flags: runasoriginaluser
Filename: "{app}\{#MyAppExe}"; Parameters: "--download-model base"; StatusMsg: "Downloading AI model (Base)..."; Components: model_base; Flags: runasoriginaluser
Filename: "{app}\{#MyAppExe}"; Parameters: "--download-model large"; StatusMsg: "Downloading AI model (Large)..."; Components: model_large; Flags: runasoriginaluser
Filename: "{app}\{#MyAppExe}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
