; Installer of REM Lab Studio for Windows, built by tools/package-win.mjs:
;   makensis -DVERSION=0.3.0 -DAPP=<app folder> -DOUT=<setup.exe> -DICON=<ico> tools/installer.nsi
; For the current user only, without administrator rights, into
; %LOCALAPPDATA%\Programs\REM Lab Studio, with Start menu and desktop
; shortcuts and an entry in Settings > Apps. Settings are kept in
; %APPDATA%\REM Lab Studio; uninstalling asks whether to remove them too.
; The program always sits in a folder called REM Lab Studio: chosen another
; one, it gets that folder inside it.
; Silent: setup.exe /S [/D=folder], uninstall.exe /S (keeps the settings).
Unicode true
!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh

!define NAME "REM Lab Studio"
!define ID "com.remlab.sandrone-desktop"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${ID}"

Name "${NAME}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\${NAME}"
InstallDirRegKey HKCU "Software\${ID}" "Folder"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
ManifestDPIAware true
ManifestSupportedOS all

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=2052 "ProductName" "${NAME}"
VIAddVersionKey /LANG=2052 "FileDescription" "${NAME} 安装程序"
VIAddVersionKey /LANG=2052 "CompanyName" "REM Lab"
VIAddVersionKey /LANG=2052 "LegalCopyright" "REM Lab. Noncommercial use only."
VIAddVersionKey /LANG=2052 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=2052 "ProductVersion" "${VERSION}"

!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "安装 ${NAME} ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "桑多涅或哥伦比娅站在你的桌面上，打开摄像头后跟着你动。识别全部在这台电脑上进行，画面不保存、不上传。$\r$\n$\r$\n仅限非商业使用。代码许可不涵盖角色形象、原画、模型与动作数据等素材，也不涵盖这个安装包整体；未经授权请勿转售、再分发或商用。$\r$\n$\r$\n只装给当前用户，不需要管理员权限。"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${NAME}.exe"
!define MUI_FINISHPAGE_RUN_TEXT "打开 ${NAME}"
!define MUI_FINISHPAGE_TEXT "她会站在屏幕右下角。退出：点她身边工具条最下面的按钮，或任务栏右边的月亮图标（可能收在「^」里）。"
!define MUI_DIRECTORYPAGE_TEXT_TOP "${NAME} 会装到下面的文件夹里。选别的文件夹时，会在里面新建一个「${NAME}」文件夹，不动原来的东西。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

; The program cannot be replaced or removed while it runs: its file is then
; not open for writing.
!macro WaitUntilClosed
  ${DoWhile} ${FileExists} "$INSTDIR\${NAME}.exe"
    ClearErrors
    FileOpen $0 "$INSTDIR\${NAME}.exe" a
    ${IfNot} ${Errors}
      FileClose $0
      ${ExitDo}
    ${EndIf}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${NAME} 正在运行。先退出它（工具条最下面的按钮），再点「重试」。" /SD IDCANCEL IDRETRY +2
    Abort
  ${Loop}
!macroend

; Only the folders and files this installer puts there: a 「REM Lab Studio
; 数据」 folder beside the program, or anything else in it, stays.
!macro RemoveProgram
  RMDir /r "$INSTDIR\resources"
  RMDir /r "$INSTDIR\locales"
  Delete "$INSTDIR\*.dll"
  Delete "$INSTDIR\*.pak"
  Delete "$INSTDIR\*.bin"
  Delete "$INSTDIR\icudtl.dat"
  Delete "$INSTDIR\version"
  Delete "$INSTDIR\vk_swiftshader_icd.json"
  Delete "$INSTDIR\LICENSE.electron.txt"
  Delete "$INSTDIR\LICENSES.chromium.html"
  Delete "$INSTDIR\使用说明.txt"
  Delete "$INSTDIR\${NAME}.exe"
!macroend

Section
  ; RemoveProgram takes whole kinds of files, so the folder must be the
  ; program's own, and only an earlier version is removed.
  ${GetFileName} "$INSTDIR" $0
  ${If} $0 != "${NAME}"
    StrCpy $INSTDIR "$INSTDIR\${NAME}"
  ${EndIf}
  ${If} ${FileExists} "$INSTDIR\${NAME}.exe"
    !insertmacro WaitUntilClosed
    !insertmacro RemoveProgram
  ${EndIf}
  SetOutPath "$INSTDIR"
  File /r /x "._*" /x ".DS_Store" "${APP}/*"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${NAME}.exe"
  CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${NAME}.exe"
  WriteRegStr HKCU "Software\${ID}" "Folder" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\${NAME}.exe"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "REM Lab"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UNKEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" "$0"
SectionEnd

Section "Uninstall"
  !insertmacro WaitUntilClosed
  !insertmacro RemoveProgram
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  Delete "$DESKTOP\${NAME}.lnk"
  DeleteRegKey HKCU "${UNKEY}"
  DeleteRegKey HKCU "Software\${ID}"
  ; The login item the app registers itself (main.js, setAppUserModelId).
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${ID}"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" "${ID}"
  ${If} ${FileExists} "$APPDATA\${NAME}\desktop.json"
    MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "设置（她的位置、大小等）也一起删掉吗？" /SD IDNO IDNO keep
    RMDir /r "$APPDATA\${NAME}"
    keep:
  ${EndIf}
SectionEnd
