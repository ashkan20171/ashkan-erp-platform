#define MyAppName "AshkanERP"
#define MyAppVersion "1.21.0"
#define MyAppPublisher "Ashkan"
#define MyAppExeName "AshkanERP.exe"

[Setup]
AppId={{B1A2C3D4-E5F6-4711-8210-A1B2C3D4E5F6}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\AshkanERP
DefaultGroupName=AshkanERP
OutputDir=..\release
OutputBaseFilename=AshkanERP-Setup-v{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin

[Files]
Source: "..\dist\AshkanERP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{commonappdata}\AshkanERP\data"
Name: "{commonappdata}\AshkanERP\data\backups"

[Icons]
Name: "{group}\AshkanERP"; Filename: "{app}\{#MyAppExeName}"
Name: "{commondesktop}\AshkanERP"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch AshkanERP"; Flags: nowait postinstall skipifsilent
