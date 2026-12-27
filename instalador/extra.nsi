; Componentes que chegaram na 2.3: a rede que encaixa a letra na voz e o ONNX Runtime que usa a placa de video.
; makensis -DEXTRA=<pasta com modelos\ e onnxruntime\> -DSAIDA=<arquivo.exe> extra.nsi   (depois, split em pedacos de 95 MB)
; Quem chama e o juntar.nsi, sempre em silencio e com /D=<pasta do programa>.
Target amd64-unicode
!include LogicLib.nsh
Name "Karaokê MIDI"
OutFile "${SAIDA}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
Page instfiles
Section
  ${IfNot} ${FileExists} "$INSTDIR\app\abrir.pyw"
    SetErrorLevel 3
    Quit
  ${EndIf}
  ClearErrors
  SetOutPath "$INSTDIR\app\modelos"
  File "${EXTRA}\modelos\alinhador.onnx"
  File "${EXTRA}\modelos\alinhador.txt"
  ${If} ${Errors}
    SetErrorLevel 4
    Quit
  ${EndIf}
  RMDir /r "$INSTDIR\python\Lib\site-packages\onnxruntime"
  RMDir /r "$INSTDIR\python\Lib\site-packages\onnxruntime-1.32.0.dist-info"
  SetOutPath "$INSTDIR\python\Lib\site-packages"
  File /r "${EXTRA}\onnxruntime\*.*"
  ${If} ${Errors}
    SetErrorLevel 4
    Quit
  ${EndIf}
  FileOpen $0 "$INSTDIR\app\modelos\extra-1.txt" w         ; marca: esta tudo aqui
  FileClose $0
  SetOutPath "$TEMP"
SectionEnd
