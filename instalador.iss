#define AppNome "LembraAi"
#define AppVersao "1.0.0"

[Setup]
AppId={{8F2C1A44-7B31-4E5D-9A20-LEMBRAAI1000}
AppName={#AppNome}
AppVersion={#AppVersao}
DefaultDirName={localappdata}\LembraAi
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist-instalador
OutputBaseFilename=LembraAi-Setup-{#AppVersao}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; Flags: unchecked
Name: "startup"; Description: "Abrir junto com o Windows"; Flags: unchecked

[Files]
Source: "dist\LembraAi\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\LembraAi"; Filename: "{app}\LembraAi.exe"
Name: "{autodesktop}\LembraAi"; Filename: "{app}\LembraAi.exe"; Tasks: desktopicon
Name: "{userstartup}\LembraAi"; Filename: "{app}\LembraAi.exe"; Tasks: startup

[Run]
Filename: "{app}\LembraAi.exe"; Description: "Abrir o LembraAi agora"; Flags: nowait postinstall skipifsilent
