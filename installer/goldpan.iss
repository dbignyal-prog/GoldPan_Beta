; Inno Setup script (free tool: https://jrsoftware.org/isinfo.php)
; Built by the GitHub Actions workflow; to build by hand:
;   iscc installer\goldpan.iss /DAppName=Goldpan_03_Beta /DAppVersion=0.3.0-beta
#ifndef AppName
  #define AppName "Goldpan_03_Beta"
#endif
#ifndef AppVersion
  #define AppVersion "0.3.0-beta"
#endif

[Setup]
AppId={{8EEB8E9C-B83D-4D87-9A98-6BCFCBDEAD83}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Applied AI Mates
AppPublisherURL=https://appliedaimates.au
AppSupportURL=https://appliedaimates.au
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir=..\installer_out
OutputBaseFilename={#AppName}-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; per-user install by default (no admin prompt); user can choose "all users" in the dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\NOTICE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
