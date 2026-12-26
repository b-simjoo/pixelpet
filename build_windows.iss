; The installer for Windows, made by build_windows.py --installer. For one user, so it needs no administrator.
#define Name "PixelPet"
#define Url "https://github.com/b-simjoo/pixelpet"

[Setup]
AppId={{7E1B4B1E-3C0B-4B52-9E55-2F1C6F0D9A37}
AppName={#Name}
AppVersion={#Version}
AppVerName={#Name} {#Version}
AppPublisher=Behnam Simjoo
AppPublisherURL={#Url}
AppSupportURL={#Url}/issues
VersionInfoVersion={#Version}
DefaultDirName={autopf}\{#Name}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=dist
OutputBaseFilename={#Name}-{#Version}-setup
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\{#Name}.exe
UninstallDisplayName={#Name}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no

[Tasks]
Name: desktop; Description: "Put an icon on the desktop"; Flags: unchecked

[InstallDelete]
; what an older version brought and this one does not
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\{#Name}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\{#Name}.exe"; Comment: "Starts the cat, or opens its settings"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\{#Name}.exe"; Tasks: desktop

[Registry]
Root: HKCU; Subkey: "Software\Mozilla\NativeMessagingHosts\io.github.pixelpet"; ValueType: string; ValueData: "{app}\firefox.json"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\io.github.pixelpet"; ValueType: string; ValueData: "{app}\chrome.json"; Flags: uninsdeletekey
; "Start after login" is a switch in the settings of the cat; here it is only taken away again
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "{#Name}"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#Name}.exe"; Description: "Start {#Name}"; Flags: nowait postinstall skipifsilent

[Code]
{ A running cat is asked to go, because its files cannot be replaced or deleted before. }
procedure SendAway;
var
  Code, N: Integer;
  Cat: String;
begin
  Cat := ExpandConstant('{app}\{#Name}.exe');
  if not FileExists(Cat) then
    Exit;
  if Exec(Cat, '--tell quit', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) then
    for N := 1 to 20 do
    begin
      Sleep(500);
      if not Exec(Cat, '--tell status', '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
        Break;
    end;
  Sleep(1000);
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if Step = ssInstall then
    SendAway;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usUninstall then
    SendAway;
end;
