Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "WinVer.nsh"

!define APP_NAME "Valls Simplify Video AI"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\VallsSimplifyVideoAI"
!define MUI_ICON "..\assets\valls.ico"
!define MUI_UNICON "..\assets\valls.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\VallsSimplifyVideoAI.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED

Name "${APP_NAME}"
OutFile "${VALLS_INSTALL_DIR}\VallsSimplifyVideoAI-${VALLS_VERSION}-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
InstallDirRegKey HKCU "${UNINSTALL_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID zlib
VIProductVersion "${VALLS_VERSION}.0"
VIAddVersionKey /LANG=1034 "ProductName" "${APP_NAME}"
VIAddVersionKey /LANG=1034 "FileDescription" "Instalador de ${APP_NAME}"
VIAddVersionKey /LANG=1034 "FileVersion" "${VALLS_VERSION}"
VIAddVersionKey /LANG=1034 "CompanyName" "Valls Solutions"
VIAddVersionKey /LANG=1034 "LegalCopyright" "Valls Solutions"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

Var TestMode

Function .onInit
    ${GetParameters} $0
    ${GetOptions} $0 "/TEST" $TestMode
    ${If} ${Errors}
        StrCpy $TestMode 0
    ${Else}
        StrCpy $TestMode 1
    ${EndIf}
    ${IfNot} ${AtLeastWin10}
        MessageBox MB_ICONSTOP "Se requiere Windows 10 u 11."
        Abort
    ${EndIf}
    ${IfNot} ${RunningX64}
        MessageBox MB_ICONSTOP "Esta edición requiere Windows de 64 bits."
        Abort
    ${EndIf}
FunctionEnd

Section "Aplicación"
    SetOutPath "$INSTDIR"
    File /r "${VALLS_APP_DIR}\*"
    ExecWait '"$INSTDIR\VallsSimplifyVideoAI.exe" --check-install' $0
    ${If} $0 != 0
        SetErrorLevel 1
        Abort "No se pudo comprobar la instalación."
    ${EndIf}
    ${If} $TestMode == 1
        Goto done
    ${EndIf}
    WriteUninstaller "$INSTDIR\Desinstalar.exe"
    CreateShortcut "$SMPROGRAMS\${APP_NAME}.lnk" "$INSTDIR\VallsSimplifyVideoAI.exe"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "Valls Solutions"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VALLS_VERSION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\VallsSimplifyVideoAI.exe"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
    done:
SectionEnd

Section "Uninstall"
    SetOutPath "$TEMP"
    !include "${VALLS_UNINSTALL}"
    Delete "$INSTDIR\Desinstalar.exe"
    RMDir "$INSTDIR"
    Delete "$SMPROGRAMS\${APP_NAME}.lnk"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
