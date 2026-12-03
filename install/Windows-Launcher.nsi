Unicode true
RequestExecutionLevel user
Name "StickLoom Studio"
OutFile "${OUTPUT}"
Icon "stickloom.ico"
SilentInstall silent
AutoCloseWindow true
VIProductVersion "0.1.0.6"
VIAddVersionKey "ProductName" "StickLoom Studio"
VIAddVersionKey "ProductVersion" "0.1.0.6"
VIAddVersionKey "CompanyName" "StickLoom Studios"
VIAddVersionKey "LegalCopyright" "StickLoom Studios"
VIAddVersionKey "FileDescription" "StickLoom Studio launcher"
VIAddVersionKey "FileVersion" "0.1.0 RC6"

!include "FileFunc.nsh"
!include "LogicLib.nsh"

Section
    StrCpy $0 "$EXEDIR"
    IfFileExists "$EXEDIR\runtime\python\pythonw.exe" 0 +2
        GetFullPathName $0 "$EXEDIR\.."
    StrCpy $1 "studio"
    ${GetParameters} $2
    ClearErrors
    ${GetOptions} $2 "/COMPONENTS" $3
    ${IfNot} ${Errors}
        StrCpy $1 "components"
    ${EndIf}
    SetOutPath "$0"
    Exec '"$0\app\runtime\python\pythonw.exe" -I -B -m stickloom.windows_app $1 "$0"'
    IfErrors 0 +2
        MessageBox MB_ICONSTOP "StickLoom could not start. Run setup again to repair the managed runtime."
SectionEnd
