; Instalador pequeno para baixar pelo ZIP do GitHub: junta os pedacos (< 100 MB cada) e abre o instalador completo.
; Os pedacos trazem a base (modelos e bibliotecas); o codigo do programa vai aqui, sempre na versao atual.
; makensis -DAPP=<pasta app montada> -DPARTES=<quantidade> -DTAMANHO=<bytes do instalador completo> -DSAIDA=<arquivo.exe> juntar.nsi
; Sem PARTES, vira o atualizador: so troca o codigo de quem ja tem o programa instalado.
Target amd64-unicode
!include LogicLib.nsh
Name "Karaokê MIDI"
Caption "Karaokê MIDI"
OutFile "${SAIDA}"
RequestExecutionLevel user
SetCompressor lzma
Icon "..\recursos\icone.ico"
XPStyle on
ManifestDPIAware true
!define VERSAO "2.1"
ShowInstDetails nevershow
AutoCloseWindow true
SubCaption 3 " "
LoadLanguageFile "${NSISDIR}\Contrib\Language files\PortugueseBR.nlf"
Page instfiles

Section
  InitPluginsDir
!ifdef PARTES
  SetDetailsPrint textonly
  DetailPrint "Preparando a instalação. Pode levar alguns minutos..."
  StrCpy $R0 ""                                   ; lista para o copy /b
  ${For} $0 1 ${PARTES}
    IntFmt $1 "%02d" $0
    ${IfNot} ${FileExists} "$EXEDIR\dados\parte-$1.dat"
      MessageBox MB_ICONEXCLAMATION "Não achei o arquivo dados\parte-$1.dat.$\r$\n$\r$\nSe você abriu direto de dentro do ZIP, feche, clique no ZIP com o botão direito, escolha $\"Extrair tudo$\" e abra de novo na pasta extraída." /SD IDOK
      SetErrorLevel 3
      Quit
    ${EndIf}
    ${If} $R0 == ""
      StrCpy $R0 "parte-$1.dat"
    ${Else}
      StrCpy $R0 "$R0+parte-$1.dat"
    ${EndIf}
  ${Next}
  SetOutPath "$EXEDIR\dados"                      ; pasta de trabalho do copy
  nsExec::Exec '"$SYSDIR\cmd.exe" /d /c copy /b /y $R0 "$PLUGINSDIR\Instalar.exe"'
  Pop $1
  SetOutPath "$PLUGINSDIR"
  StrCpy $2 0
  ClearErrors
  FileOpen $3 "$PLUGINSDIR\Instalar.exe" r
  ${IfNot} ${Errors}
    FileSeek $3 0 END $2
    FileClose $3
  ${EndIf}
  ${If} $2 != ${TAMANHO}
    MessageBox MB_ICONSTOP "Não consegui juntar os arquivos. Confira se há 4 GB livres no disco. Se houver, o download veio incompleto: baixe o ZIP de novo." /SD IDOK
    SetErrorLevel 4
    Quit
  ${EndIf}
  DetailPrint "Instalando. Pode levar alguns minutos..."
  ExecWait '"$PLUGINSDIR\Instalar.exe" /S' $1
  Delete "$PLUGINSDIR\Instalar.exe"
  ${If} $1 != 0
    MessageBox MB_ICONSTOP "A instalação não terminou. Se o Karaokê MIDI estiver aberto, feche-o. Confira também se há 4 GB livres no disco, e tente de novo." /SD IDOK
    SetErrorLevel $1
    Quit
  ${EndIf}
!endif
  ReadRegStr $4 HKCU "Software\KaraokeMIDI" "Instalado"
  ${IfNot} ${FileExists} "$4\app\abrir.pyw"
    MessageBox MB_ICONEXCLAMATION "O Karaokê MIDI não está instalado neste computador. Use o instalador completo." /SD IDOK
    SetErrorLevel 3
    Quit
  ${EndIf}
  ; Troca a pasta inteira: um .pyc antigo valeria mais que o .py novo.
  tentar:
  ClearErrors
  FileOpen $3 "$4\python\pythonw.exe" a                         ; falha se o programa estiver aberto
  ${If} ${Errors}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "O Karaokê MIDI está aberto. Feche o programa e tente de novo." /SD IDCANCEL IDRETRY tentar
    SetErrorLevel 2
    Quit
  ${EndIf}
  FileClose $3
  RMDir /r "$4\app\karaoke_midi"
  ClearErrors
  SetOutPath "$4\app"
  File "${APP}\abrir.pyw"
  File /r "${APP}\karaoke_midi"
  File /r "${APP}\recursos"
  ${If} ${Errors}
    MessageBox MB_ICONSTOP "Não consegui copiar os arquivos. Confira o espaço livre no disco e tente de novo." /SD IDOK
    SetErrorLevel 4
    Quit
  ${EndIf}
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KaraokeMIDI" "DisplayVersion" "${VERSAO}"
  HideWindow
  MessageBox MB_YESNO|MB_ICONINFORMATION "Pronto! Karaokê MIDI ${VERSAO} instalado.$\r$\n$\r$\nQuer abrir agora?" /SD IDNO IDNO fim
    Exec '"$4\Karaoke MIDI.exe"'
  fim:
  SetOutPath "$TEMP"                              ; libera a pasta para ser apagada
SectionEnd
