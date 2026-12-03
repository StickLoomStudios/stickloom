Unicode true
RequestExecutionLevel user
Name "StickLoom Studio RC6"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\StickLoom Studios\Studio RC6"
Icon "stickloom.ico"
UninstallIcon "stickloom.ico"
SetCompressor zlib
ShowInstDetails show
ShowUninstDetails show
VIProductVersion "0.1.0.6"
VIAddVersionKey "ProductName" "StickLoom Studio"
VIAddVersionKey "ProductVersion" "0.1.0.6"
VIAddVersionKey "CompanyName" "StickLoom Studios"
VIAddVersionKey "LegalCopyright" "StickLoom Studios"
VIAddVersionKey "FileDescription" "StickLoom Studio x64 setup"
VIAddVersionKey "FileVersion" "0.1.0 RC6"

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"

!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\StickLoomStudioRC6"
!define MUI_ICON "stickloom.ico"
!define MUI_UNICON "stickloom.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "setup-welcome.bmp"
!define MUI_WELCOMEPAGE_TITLE "Install StickLoom Studio RC6"
!ifdef OFFLINE_MEDIA
    !define MEDIA_SETUP_TEXT "Setup includes the video tools needed for 2D."
!else
    !define MEDIA_SETUP_TEXT "On first install, Setup downloads and verifies the video tools (about 92 MB)."
!endif
!define MUI_WELCOMEPAGE_TEXT "Create animations locally. ${MEDIA_SETUP_TEXT} You can add narration and Blender now or later in Studio Settings.$\r$\n$\r$\nChoose the same installation folder to repair it. Projects stay in the Data folder. Completed films are saved in Downloads."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Open StickLoom Studio"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchStudio
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Isolated
Var IsolationRoot
Var Narration
Var Blender
Var LaunchSilent
Var Args
Var PayloadPath

!macro ExtendedFilePath input output scratch
    StrCpy ${scratch} ${input} 4
    ${If} ${scratch} == "\\?\"
        StrCpy ${output} ${input}
    ${Else}
        StrCpy ${scratch} ${input} 2
        ${If} ${scratch} == "\\"
            StrCpy ${scratch} ${input} "" 2
            StrCpy ${output} "\\?\UNC\${scratch}"
        ${Else}
            StrCpy ${output} "\\?\${input}"
        ${EndIf}
    ${EndIf}
!macroend

Section "StickLoom Studio and 2D tools" Core
    SectionIn RO
SectionEnd

Section /o "Local voice narration" Speak
    StrCpy $Narration "--narration"
SectionEnd

Section /o "Blender for 3D animation" ThreeD
    StrCpy $Blender "--blender"
SectionEnd

Section "Desktop shortcut" Shortcut
SectionEnd

Section "-Install"
    SetShellVarContext current
    ${If} $Isolated == 1
    ${AndIf} $INSTDIR != $IsolationRoot
        SetErrorLevel 1
        Abort "Choose the explicitly authorized RC6 isolation folder."
    ${EndIf}
    InitPluginsDir
    ; The embedded Python packages contain paths longer than the legacy Win32 limit
    ; under some user or temporary folders. Keep the prefix confined to file access.
    !insertmacro ExtendedFilePath $PLUGINSDIR $PayloadPath $1
    StrCpy $PayloadPath "$PayloadPath\payload"
    SetOutPath "$PayloadPath"
    File /r "${PAYLOAD}\*.*"
    SetOutPath "$PLUGINSDIR"
    DetailPrint "Installing StickLoom Studio."
    StrCpy $1 ""
    ${If} $Isolated != 1
        StrCpy $1 "--user-downloads"
    ${EndIf}
    nsExec::ExecToLog '"$PLUGINSDIR\payload\runtime\python\python.exe" -I -B -m stickloom.windows_app install "$INSTDIR" --source "$PayloadPath" $Narration $Blender $1'
    Pop $0
    RMDir /r "$PayloadPath"
    ${If} $0 == "10"
        DetailPrint "Studio is ready for 2D. See the details above for optional component repair."
        IfSilent +2
            MessageBox MB_ICONEXCLAMATION "An optional component needs attention. Studio can open for 2D. Use Settings to retry the selected component."
    ${ElseIf} $0 == "error"
        SetErrorLevel 1
        Abort "Setup could not start the bundled python.exe. Check Windows Security for a blocked file and share the warning and file name with support."
    ${ElseIf} $0 != "0"
        SetErrorLevel 1
        Abort "Setup could not finish. Check the setup details for the failed step. If Windows blocked a file, share the warning and file name with support."
    ${EndIf}
    SetOutPath "$INSTDIR"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    ${If} $Isolated != 1
        WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "StickLoom Studio RC6"
        WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "0.1.0rc6"
        WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "StickLoom Studios"
        WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
        WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
        WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\app\StickLoom Studio.exe"
        WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
        WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
        CreateShortCut "$SMPROGRAMS\StickLoom Studio RC6.lnk" "$INSTDIR\app\StickLoom Studio.exe"
        ${If} ${SectionIsSelected} ${Shortcut}
            CreateShortCut "$DESKTOP\StickLoom Studio RC6.lnk" "$INSTDIR\app\StickLoom Studio.exe"
        ${EndIf}
    ${EndIf}
    ${If} $LaunchSilent == 1
        Call LaunchStudio
    ${EndIf}
SectionEnd

Function .onInit
    ${IfNot} ${RunningX64}
        MessageBox MB_ICONSTOP "StickLoom RC6 requires x64 Windows."
        Abort
    ${EndIf}
    ${GetParameters} $Args
    ClearErrors
    ${GetOptions} $Args "/ISOLATED=" $0
    ${IfNot} ${Errors}
        StrCpy $1 $0 2 1
        ${If} $1 != ":\"
            SetErrorLevel 1
            Abort "Isolation requires an absolute installation folder."
        ${EndIf}
        StrCpy $Isolated 1
        StrCpy $IsolationRoot $0
        StrCpy $INSTDIR $IsolationRoot
    ${Else}
        ClearErrors
        ${GetOptions} $Args "/ISOLATED" $0
        ${IfNot} ${Errors}
            SetErrorLevel 1
            Abort "Isolation requires /ISOLATED= followed by its installation folder."
        ${EndIf}
        ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
        ${If} $0 != ""
            StrCpy $INSTDIR $0
        ${EndIf}
    ${EndIf}
    ClearErrors
    ${GetOptions} $Args "/NARRATION" $0
    ${IfNot} ${Errors}
        !insertmacro SelectSection ${Speak}
    ${EndIf}
    ClearErrors
    ${GetOptions} $Args "/BLENDER" $0
    ${IfNot} ${Errors}
        !insertmacro SelectSection ${ThreeD}
    ${EndIf}
    ClearErrors
    ${GetOptions} $Args "/LAUNCH" $0
    ${IfNot} ${Errors}
        IfSilent 0 +2
            StrCpy $LaunchSilent 1
    ${EndIf}
FunctionEnd

Function LaunchStudio
    Exec '"$INSTDIR\app\StickLoom Studio.exe"'
FunctionEnd

Section "Uninstall"
    SetShellVarContext current
    nsExec::ExecToLog '"$INSTDIR\app\runtime\python\python.exe" -I -B -m stickloom.windows_app check-remove "$INSTDIR"'
    Pop $0
    ${If} $0 != "0"
        SetErrorLevel 1
        Abort "Close Studio and any active renders, then try again."
    ${EndIf}
    ReadRegStr $0 HKCU "${UNINSTALL_KEY}" "InstallLocation"
    ${If} $0 == $INSTDIR
        Delete "$SMPROGRAMS\StickLoom Studio RC6.lnk"
        Delete "$DESKTOP\StickLoom Studio RC6.lnk"
        DeleteRegKey HKCU "${UNINSTALL_KEY}"
    ${EndIf}
    !insertmacro ExtendedFilePath $INSTDIR $1 $2
    RMDir /r "$1\app"
    Delete "$INSTDIR\Uninstall.exe"
    DetailPrint "Projects, preferences and optional component files remain in $INSTDIR\Data. Saved films are kept."
SectionEnd
