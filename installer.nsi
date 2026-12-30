Unicode true
!include "x64.nsh"
!include "LogicLib.nsh"
Name "STAVA FX"
OutFile "dist\STAVA-FX-Setup.exe"
RequestExecutionLevel admin
Icon "build\tray.ico"
SetCompressor lzma
Page license
LicenseData "LICENSE"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\StavaFX"
!macro init
  ${IfNot} ${RunningX64}
    Abort
  ${EndIf}
  SetRegView 64
  SetShellVarContext all
  StrCpy $INSTDIR "$PROGRAMFILES64\STAVA FX"
  ${DisableX64FSRedirection}
!macroend
Function .onInit
  !insertmacro init
  IfFileExists "$INSTDIR\*.*" 0 +3
  MessageBox MB_OK "Existing STAVA FX files detected. Uninstall the earlier version first." /SD IDOK
  Abort
  MessageBox MB_OKCANCEL "Setup installs a Windows audio effect and service. Audio will restart briefly. Start STAVA FX from Start after setup." /SD IDOK IDOK +2
  Abort
FunctionEnd
Function un.onInit
  !insertmacro init
  IfFileExists "$INSTDIR\managed-install" +2 0
  Abort
FunctionEnd
Section
  SetOutPath "$INSTDIR\app"
  File /r "dist\StavaFX\*.*"
  File "LICENSE" "LICENSE-knobs.txt" "README.md" "DEVELOPMENT.md"
  SetOutPath "$INSTDIR\setup"
  File "package-audio.ps1" "auto-setup.ps1" "profile.ps1"
  SetOutPath "$INSTDIR\setup\build"
  File "build\StavaTone.dll" "build\StavaOutputs.exe"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "${REG}" "DisplayName" "STAVA FX"
  WriteRegStr HKLM "${REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  ExecWait '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\setup\package-audio.ps1"' $0
  StrCmp $0 0 success
  IfFileExists "$INSTDIR\managed-install" failure
  DeleteRegKey HKLM "${REG}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\setup"
  RMDir /r "$INSTDIR\app"
failure:
  MessageBox MB_OK "Audio setup failed. Check Windows Audio and the setup log." /SD IDOK
  SetErrorLevel 1
  Abort
success:
  CreateShortcut "$SMPROGRAMS\STAVA FX.lnk" "$INSTDIR\app\StavaFX.exe"
SectionEnd
Section "Uninstall"
  nsExec::ExecToStack '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "if (Get-Process StavaFX -ErrorAction SilentlyContinue) {exit 1}"'
  Pop $0
  Pop $1
  StrCmp $0 0 +3
  MessageBox MB_OK "Choose Quit tray in STAVA FX before uninstalling." /SD IDOK
  Abort
  ExecWait '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\setup\package-audio.ps1" Remove' $0
  StrCmp $0 0 +3
  MessageBox MB_OK "Could not restore audio. Setup files were retained." /SD IDOK
  Abort
  Delete "$SMPROGRAMS\STAVA FX.lnk"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "STAVA FX"
  DeleteRegKey HKLM "${REG}"
  RMDir /r "$INSTDIR\setup"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
