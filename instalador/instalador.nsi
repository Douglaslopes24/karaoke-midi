; Instalador do Karaoke MIDI: tudo incluido, sem internet e sem senha de administrador.
; makensis -DPACOTE=<pasta montada> -DSAIDA=<arquivo.exe> [-DPARTES] instalador.nsi
; Com PARTES, o modelo da letra vem em dois arquivos .dat ao lado do instalador.
Unicode true
Target amd64-unicode
!define NOME "Karaokê MIDI"
!define VERSAO "2.0"
!define CHAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\KaraokeMIDI"
Name "${NOME}"
OutFile "${SAIDA}"
InstallDir "$LOCALAPPDATA\Programs\Karaoke MIDI"
InstallDirRegKey HKCU "Software\KaraokeMIDI" "Instalado"
RequestExecutionLevel user
SetCompressor lzma
SetCompressorDictSize 32
BrandingText "${NOME} ${VERSAO}"
VIProductVersion "2.0.0.0"
VIAddVersionKey /LANG=1046 "ProductName" "${NOME}"
VIAddVersionKey /LANG=1046 "FileDescription" "Instalador do ${NOME}"
VIAddVersionKey /LANG=1046 "FileVersion" "${VERSAO}"
VIAddVersionKey /LANG=1046 "LegalCopyright" ""

!include MUI2.nsh
!include FileFunc.nsh
!include WinVer.nsh
!define MUI_ICON "..\recursos\icone.ico"
!define MUI_UNICON "..\recursos\icone.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "Este assistente instala o ${NOME} com tudo que ele precisa: não é preciso baixar nem instalar mais nada.$\r$\n$\r$\nO programa ocupa cerca de 1,7 GB."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Karaoke MIDI.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o ${NOME} agora"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

!macro ConfereAberto un
Function ${un}ConfereAberto
  tentar:
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 livre
  ClearErrors
  FileOpen $0 "$INSTDIR\python\pythonw.exe" a
  IfErrors 0 fechar
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "O ${NOME} está aberto. Feche o programa e tente de novo." /SD IDCANCEL IDRETRY tentar
    Abort
  fechar:
  FileClose $0
  livre:
FunctionEnd
!macroend
!insertmacro ConfereAberto ""
!insertmacro ConfereAberto "un."

Function .onInit
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "O ${NOME} precisa do Windows 10 ou 11 de 64 bits." /SD IDOK
    Abort
  ${EndIf}
!ifdef PARTES
  procurar:
  StrCpy $1 ""
  IfFileExists "$EXEDIR\Karaoke-MIDI-parte-2.dat" +2 0
    StrCpy $1 "$\r$\n     Karaoke-MIDI-parte-2.dat"
  IfFileExists "$EXEDIR\Karaoke-MIDI-parte-3.dat" +2 0
    StrCpy $1 "$1$\r$\n     Karaoke-MIDI-parte-3.dat"
  StrCmp $1 "" completo
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Falta baixar:$1$\r$\n$\r$\nDeixe os 3 arquivos na mesma pasta, com esses nomes, e clique em Repetir." /SD IDCANCEL IDRETRY procurar
    SetErrorLevel 3
    Abort
  completo:
!endif
FunctionEnd

Section
  Call ConfereAberto
  ; Atualizacao: tira a versao anterior (os karaokes ficam em Musicas, nao aqui).
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  ClearErrors
  SetOutPath "$INSTDIR"
  File "${PACOTE}\Karaoke MIDI.exe"
  File "${PACOTE}\LICENCAS.txt"
  DetailPrint "Instalando o programa..."
  File /r "${PACOTE}\python"
  File /r /x modelos "${PACOTE}\app"
  DetailPrint "Instalando os modelos de inteligência artificial..."
  SetOutPath "$INSTDIR\app"
!ifndef PARTES
  SetCompress off                          ; o modelo da letra quase nao comprime
!endif
  File /r "${PACOTE}\app\modelos"
  SetCompress auto
  IfErrors 0 +3
    MessageBox MB_ICONSTOP "Não consegui copiar todos os arquivos. Confira se há espaço livre no disco (cerca de 2 GB)." /SD IDOK
    Abort
!ifdef PARTES
  DetailPrint "Preparando o reconhecimento da letra..."
  nsExec::ExecToLog '"$INSTDIR\python\python.exe" -I -X utf8 "$INSTDIR\app\juntar.py" "$EXEDIR" "$INSTDIR\app\modelos\whisper\model.bin"'
  Pop $0
  StrCmp $0 "0" juntou
    StrCpy $1 "Não consegui copiar todos os arquivos. Confira se há espaço livre no disco (cerca de 2 GB)."
    StrCmp $0 "2" 0 +2
      StrCpy $1 "O arquivo Karaoke-MIDI-parte-2.dat está danificado ou incompleto. Baixe de novo e repita a instalação."
    StrCmp $0 "3" 0 +2
      StrCpy $1 "O arquivo Karaoke-MIDI-parte-3.dat está danificado ou incompleto. Baixe de novo e repita a instalação."
    MessageBox MB_ICONSTOP "$1" /SD IDOK
    Abort
  juntou:
!endif
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\${NOME}.lnk" "$INSTDIR\Karaoke MIDI.exe"
  CreateShortcut "$DESKTOP\${NOME}.lnk" "$INSTDIR\Karaoke MIDI.exe"
  WriteRegStr HKCU "Software\KaraokeMIDI" "Instalado" "$INSTDIR"
  WriteRegStr HKCU "${CHAVE}" "DisplayName" "${NOME}"
  WriteRegStr HKCU "${CHAVE}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE}" "DisplayIcon" "$INSTDIR\Karaoke MIDI.exe"
  WriteRegStr HKCU "${CHAVE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CHAVE}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${CHAVE}" "QuietUninstallString" '"$INSTDIR\Desinstalar.exe" /S'
  WriteRegDWORD HKCU "${CHAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${CHAVE}" "EstimatedSize" "$0"
SectionEnd

Section "Uninstall"
  Call un.ConfereAberto
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\Karaoke MIDI.exe"
  Delete "$INSTDIR\LICENCAS.txt"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NOME}.lnk"
  Delete "$DESKTOP\${NOME}.lnk"
  DeleteRegKey HKCU "${CHAVE}"
  DeleteRegKey HKCU "Software\KaraokeMIDI"
SectionEnd
