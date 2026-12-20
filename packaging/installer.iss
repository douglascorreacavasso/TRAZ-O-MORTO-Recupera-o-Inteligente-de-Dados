#define MyAppName "TRAZ DE VOLTA"
#define MyAppVersion "0.1.0-alpha.6"
#define MyAppNumeric "0.1.0.6"
#define MyAppPublisher "Douglas Corrêa Cavasso"
#define MyAppExeName "TRAZ-DE-VOLTA.exe"
[Setup]
AppId={{68C1A544-52E6-4B24-BF04-0939CA8324A7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppNumeric}
DefaultDirName={localappdata}\Programs\TRAZ DE VOLTA
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UsePreviousAppDir=yes
UsePreviousTasks=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=tom.ico
OutputDir=..\dist\installer
OutputBaseFilename=TRAZ-DE-VOLTA-Alpha6-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; Flags: unchecked
[Files]
Source: "..\dist\TRAZ-DE-VOLTA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\TRAZ DE VOLTA"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\TRAZ DE VOLTA"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir TRAZ DE VOLTA (não execute na mídia original)"; Flags: nowait postinstall skipifsilent
