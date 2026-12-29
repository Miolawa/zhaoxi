; 朝夕 — Inno Setup 安装脚本（v1.0.0 正式版）
; 编译：.build-tools\InnoSetup\ISCC.exe installer.iss
; 安装向导允许选择安装目录，默认勾选创建桌面快捷方式；无需管理员权限。

#define MyAppName "朝夕"
#define MyAppVersion "1.0.0"
#define MyAppExeName "朝夕.exe"
#define MyAppPublisher "朝夕"

[Setup]
AppId={{C6B8C7D0-3F5E-4B8F-A2E1-9D7B6F1A0C42}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion} 正式版
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\朝夕
DefaultGroupName=朝夕
DisableProgramGroupPage=yes
DisableDirPage=no
DirExistsWarning=no
PrivilegesRequired=lowest
OutputDir=release
OutputBaseFilename=朝夕-v1.0.0-win64-安装程序
SetupIconFile=frontend\static\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
VersionInfoVersion=1.0.0.0
VersionInfoProductVersion=1.0.0.0
VersionInfoDescription=朝夕 1.0.0 正式版 安装程序
VersionInfoProductName=朝夕
VersionInfoCompany=朝夕
ShowLanguageDialog=no
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "chinesesimplified"; MessagesFile: "installer\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "dist\朝夕\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\朝夕"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "朝夕 · 日历、日记与便签"
Name: "{autodesktop}\朝夕"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "朝夕 · 日历、日记与便签"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,朝夕}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { 卸载时顺手清理“开机自启动”注册表值；不会触碰用户的日记数据。 }
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Zhaoxi');
  end;
end;
