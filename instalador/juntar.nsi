; Instalador pequeno para baixar pelo ZIP do GitHub: junta os pedacos (< 100 MB cada) e abre o instalador completo.
; makensis -DPARTES=<quantidade> -DTAMANHO=<bytes do instalador completo> -DSAIDA=<arquivo.exe> juntar.nsi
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
ShowInstDetails nevershow
AutoCloseWindow true
SubCaption 3 " "
LoadLanguageFile "${NSISDIR}\Contrib\Language files\PortugueseBR.nlf"
Page instfiles

Section
  InitPluginsDir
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
  HideWindow
  ${If} ${Silent}
    ExecWait '"$PLUGINSDIR\Instalar.exe" /S' $1
  ${Else}
    ExecWait '"$PLUGINSDIR\Instalar.exe"' $1
  ${EndIf}
  SetErrorLevel $1
  SetOutPath "$TEMP"                              ; libera a pasta para ser apagada
SectionEnd
