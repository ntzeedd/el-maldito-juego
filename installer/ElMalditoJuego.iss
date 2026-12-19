; EL MALDITO JUEGO - instalador de Windows (Inno Setup 6).
; Toma dist\ElMalditoJuego.exe (PyInstaller: Crear-EXE.bat o .github/workflows/release.yml) y genera
; dist\ElMalditoJuego-Setup.exe con accesos directos en Escritorio y menu Inicio y desinstalador.
;   Local:  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ElMalditoJuego.iss
;   CI:     ISCC.exe /DAppVersion=1.0.18 installer\ElMalditoJuego.iss
; No pide permisos de administrador (se instala para el usuario). La partida (%APPDATA%\ElMalditoJuego) NO se
; borra al desinstalar.

#ifndef AppVersion
  #define AppVersion "1.0.18"
#endif
#define AppName "El Maldito Juego"
#define AppExe "ElMalditoJuego.exe"

[Setup]
AppId={{772D5900-45E8-4E15-B012-D325C09FFB6B}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=ntzeedd
AppPublisherURL=https://github.com/ntzeedd/el-maldito-juego
AppSupportURL=https://github.com/ntzeedd/el-maldito-juego/issues
AppUpdatesURL=https://github.com/ntzeedd/el-maldito-juego/releases/latest
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=ElMalditoJuego-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LEEME-JUGADOR.txt"; DestDir: "{app}"; DestName: "LEEME.txt"; Flags: ignoreversion isreadme

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autoprograms}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
