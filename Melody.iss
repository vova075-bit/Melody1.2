; Melody Windows installer script (Inno Setup)
#define MyAppName "Melody"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Melody"
#define MyAppExeName "Melody.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-47A8-9012-3456789ABCDE}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Melody
DefaultGroupName=Melody
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=Output
OutputBaseFilename=Melody-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
DisableProgramGroupPage=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные задачи:"; Flags: unchecked

[Files]
Source: "dist\Melody.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Melody"; Filename: "{app}\Melody.exe"
Name: "{autodesktop}\Melody"; Filename: "{app}\Melody.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Melody.exe"; Description: "Запустить Melody"; Flags: postinstall nowait skipifsilent
