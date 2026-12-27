; Instalador pequeno para baixar pelo ZIP do GitHub: junta os pedacos (< 100 MB cada) e abre o instalador completo.
; Os pedacos trazem a base (modelos e bibliotecas); o codigo do programa vai aqui, sempre na versao atual.
; makensis -DAPP=<pasta app montada> -DPARTES=<quantidade> -DTAMANHO=<bytes do instalador completo> -DSAIDA=<arquivo.exe> juntar.nsi
; EXTRAS e TAMEXTRA: quantidade de pedacos e tamanho do extra.nsi montado. Se nao estiverem ao lado, sao baixados do GitHub.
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
!define VERSAO "2.3"
ShowInstDetails nevershow
AutoCloseWindow true
SubCaption 3 " "
LoadLanguageFile "${NSISDIR}\Contrib\Language files\PortugueseBR.nlf"
Page instfiles

!define ORIGEM "https://raw.githubusercontent.com/Douglaslopes24/karaoke-midi/main/BAIXAR/dados"

; Junta (baixando, se preciso) e instala os componentes novos na pasta $4.
Function Extras
  StrCpy $R0 ""
  SetOutPath "$PLUGINSDIR"
  ${For} $0 1 ${EXTRAS}
    IntFmt $1 "%02d" $0
    SetDetailsPrint textonly
    ${If} ${FileExists} "$EXEDIR\dados\extra-$1.dat"
      DetailPrint "Preparando a inteligência artificial ($0 de ${EXTRAS})..."
      CopyFiles /SILENT "$EXEDIR\dados\extra-$1.dat" "$PLUGINSDIR\extra-$1.dat"
    ${Else}
      DetailPrint "Baixando a inteligência artificial: parte $0 de ${EXTRAS}. Pode levar alguns minutos..."
      SetDetailsPrint none
      nsExec::Exec '"$SYSDIR\curl.exe" -fsSL --retry 5 --retry-delay 3 --connect-timeout 30 -o "$PLUGINSDIR\extra-$1.dat" "${ORIGEM}/extra-$1.dat"'
      Pop $2
      ${If} $2 != 0
        MessageBox MB_ICONSTOP "Não consegui baixar os arquivos novos. Confira a internet e tente de novo.$\r$\n$\r$\nO Karaokê MIDI que você já tem continua funcionando." /SD IDOK
        SetErrorLevel 5
        Quit
      ${EndIf}
    ${EndIf}
    ${If} $R0 == ""
      StrCpy $R0 "extra-$1.dat"
    ${Else}
      StrCpy $R0 "$R0+extra-$1.dat"
    ${EndIf}
  ${Next}
  SetDetailsPrint textonly
  DetailPrint "Instalando a inteligência artificial..."
  SetDetailsPrint none
  nsExec::Exec '"$SYSDIR\cmd.exe" /d /c copy /b /y $R0 Extra.exe'
  Pop $1
  StrCpy $2 0
  ClearErrors
  FileOpen $3 "$PLUGINSDIR\Extra.exe" r
  ${IfNot} ${Errors}
    FileSeek $3 0 END $2
    FileClose $3
  ${EndIf}
  StrCpy $1 1
  ${If} $2 == ${TAMEXTRA}
    ExecWait '"$PLUGINSDIR\Extra.exe" /S /D=$4' $1
  ${EndIf}
  Delete "$PLUGINSDIR\Extra.exe"
  Delete "$PLUGINSDIR\extra-*.dat"
  ${If} $1 != 0
    MessageBox MB_ICONSTOP "Não consegui instalar os arquivos novos. Confira se há 2 GB livres no disco e tente de novo." /SD IDOK
    SetErrorLevel 4
    Quit
  ${EndIf}
FunctionEnd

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
  ${IfNot} ${FileExists} "$4\app\modelos\extra-1.txt"
    Call Extras
  ${EndIf}
  SetDetailsPrint textonly
  DetailPrint "Atualizando o programa..."
  SetDetailsPrint none
  RMDir /r "$4\app\karaoke_midi"
  ClearErrors
  SetOutPath "$4\app"
  File "${APP}\abrir.pyw"
  File /r "${APP}\karaoke_midi"
  File /r "${APP}\recursos"
  SetOutPath "$4"
  File "LICENCAS.txt"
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
