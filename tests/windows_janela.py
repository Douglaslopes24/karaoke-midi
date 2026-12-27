"""Roda com o Python instalado: abre uma musica ja processada, fecha o programa e abre de novo.

python.exe -I windows_janela.py <pasta app instalada> <biblioteca com 1+ musica> <imagem.png>
"""
import sys
import time

app_, biblioteca, imagem = sys.argv[1:4]
sys.argv = sys.argv[:1]
sys.path.insert(0, app_)
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QCheckBox, QMessageBox  # noqa: E402

from karaoke_midi.janela import principal  # noqa: E402

QSettings("KaraokeMIDI", "KaraokeMIDI").setValue("pasta", biblioteca)
avisos = []
QMessageBox.warning = lambda *a: avisos.append(a[-1])
app, j = principal.iniciar()
sys.excepthook = lambda *e: avisos.append(repr(e[1]))
for vez in range(2):
    fim = time.time() + 60
    while time.time() < fim and not (j.p and j.b_tocar.isEnabled() and j.tocador.midi is not None):
        app.processEvents()
        time.sleep(.02)
    assert j.p and j.paginas.currentWidget() is j.projeto, f"a musica nao abriu: {avisos}"
    assert j.b_tocar.isEnabled() and j.tocador.total > 0 and j.tocador.midi is not None, "o som nao ficou pronto"
    assert len(j.mixer.findChildren(QCheckBox)) >= len(j.p.faixas), "mixer incompleto"
    livre = j.screen().availableGeometry()
    assert livre.contains(j.frameGeometry()), f"janela {j.frameGeometry()} fora da tela {livre}"
    print("vez", vez + 1, j.p.titulo, "| versos:", j.letra.tabela.rowCount(), "|", j.dados.text(), "|", j.frameGeometry(), flush=True)
    j.abas.setCurrentIndex(1)
    for _ in range(20):
        app.processEvents()
        time.sleep(.02)
    j.grab().save(imagem)
    j.close()
    if vez == 0:
        j = principal.Principal()
        j.show()
        j.retomar()
assert not avisos, avisos
print("ok")
