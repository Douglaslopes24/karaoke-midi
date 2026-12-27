"""Usa a janela como uma pessoa usaria: abrir musica, fechar o programa, abrir de novo, processar outra."""
import io
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QRect, QSettings
from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox

from karaoke_midi import audio
from karaoke_midi.janela import principal
from karaoke_midi.letra import Palavra
from karaoke_midi.notas import Nota
from karaoke_midi.projeto import Faixa, Projeto, nome_de_pasta

LONGO = "Dimash Qudaibergen - SOS d_un terrien en détresse (Live) _ DIMASH DIGITAL SHOW " * 2


def criar(biblioteca, titulo):
    pasta = biblioteca / nome_de_pasta(titulo)
    nomes = ["voz", "backing", "bateria", "baixo", "outros"]
    p = Projeto(titulo, pasta, 20.0, batidas=[i * .5 for i in range(1, 39)], bpm=120.0, tom=(7, "maior"),
                notas={n: [Nota(i, i + .4, 60 + i % 5, 90) for i in range(1, 15)] for n in nomes},
                palavras=[Palavra("canta", i, i + .8, i % 4 == 1) for i in range(1, 15)],
                faixas={n: Faixa(no_midi=n != "voz", volume=float(n != "voz")) for n in nomes})
    (pasta / "faixas").mkdir(parents=True)
    for n in nomes:
        audio.salvar(p.caminho_faixa(n), np.zeros((2, audio.SR * 20), np.float32))
    p.salvar()
    return p


@pytest.fixture
def abrir(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, str(tmp_path / "ajustes"))
    QSettings("KaraokeMIDI", "KaraokeMIDI").setValue("pasta", str(tmp_path / "b"))
    monkeypatch.setattr(principal, "preparar_midi", lambda p, prog: np.zeros((10, 2), np.int16))
    avisos, erros = [], []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[-1]))
    monkeypatch.setattr(sys, "excepthook", lambda *e: erros.append(e[1]))
    abertas = []

    def nova():
        j = principal.Principal()
        j.show()
        j.retomar()
        abertas.append(j)
        return j

    def espera(c, t=20):
        fim = time.time() + t
        while not c() and time.time() < fim:
            app.processEvents()
            time.sleep(.01)
        assert c()
    nova.espera = espera
    yield nova
    for j in abertas:
        j.close()
    assert not avisos and not erros


def inteira(j):
    """A musica aparece completa: todas as faixas no mixer, os versos, a duracao e o som."""
    assert j.paginas.currentWidget() is j.projeto
    assert len(j.mixer.findChildren(QCheckBox)) >= len(j.p.faixas)
    assert j.letra.tabela.rowCount() == 4 and j.resto.text() == "0:20" and "Sol maior" in j.dados.text()


def test_fechar_e_abrir_volta_para_a_musica(tmp_path, abrir):
    a, b = criar(tmp_path / "b", LONGO), criar(tmp_path / "b", "Outra – (Tradução)")
    j = abrir()
    assert j.lista.count() == 2
    for i in range(2):
        j.lista.setCurrentRow(i)
        inteira(j)
        abrir.espera(j.b_tocar.isEnabled)
    j.abrir(a.pasta)
    j.close()
    k = abrir()
    assert k.p.pasta == a.pasta
    inteira(k)


def test_musica_processada_aparece(tmp_path, abrir, monkeypatch):
    monkeypatch.setattr(principal, "analisar", lambda m, d, i, t, prog, placa: criar(d, m.stem))
    j = abrir()
    assert j.paginas.currentWidget() is j.vazio
    j.enfileirar([tmp_path / f"{LONGO}.mp3"], "pt")
    abrir.espera(lambda: j.p and j.t_fila is None)
    assert j.lista.count() == 1
    inteira(j)


def test_sincronizar_e_ouvir_de_novo(tmp_path, abrir, monkeypatch):
    criar(tmp_path / "b", "Uma")
    pedidos = []

    def ia(pasta, texto, ouvir, prog, placa):
        pedidos.append((texto, ouvir))
        prog(.5, "Encaixando a letra na voz")
        return {"ouvidas": [], "palavras": [dict(texto="oi", inicio=3.0, fim=3.5, nova_linha=True)]}
    monkeypatch.setattr(principal, "refazer_letra", ia)
    j = abrir()
    for botao in (j.letra.b_encaixar, j.letra.b_reouvir):
        botao.click()
        assert not j.letra.tabela.isEnabled()
        abrir.espera(lambda: j.t_letra is None)
        assert j.letra.tabela.isEnabled() and j.letra.tabela.rowCount() == 1 and j.letra.tabela.item(0, 0).text() == "0:03.00"
        j.letra.b_volta.click()
        assert j.letra.tabela.rowCount() == 4
    assert pedidos[0][0].count("canta") == 14 and pedidos == [(pedidos[0][0], False), (None, True)]


def test_janela_cabe_na_tela(tmp_path, abrir, monkeypatch):
    livre = QRect(0, 0, 1366, 728)                       # notebook comum, ja sem a barra de tarefas
    monkeypatch.setattr(principal.Principal, "screen", lambda self: type("T", (), {"availableGeometry": lambda _: livre})())
    criar(tmp_path / "b", LONGO)
    j = abrir()
    for i in range(4):
        j.abas.setCurrentIndex(i)
        QApplication.processEvents()
        assert j.width() <= livre.width() and j.y() >= 0 and j.y() + j.height() + 40 <= livre.height(), (i, j.geometry())
    # Tambem com o zoom de 125% do Windows.
    minimo = j.minimumSizeHint()
    assert minimo.width() <= 1092 and minimo.height() + 40 <= 582, minimo


def test_sem_nomes_indefinidos():
    """Pega erros de digitacao em telas que nenhum teste abriu."""
    api = pytest.importorskip("pyflakes.api")
    from pyflakes import reporter
    ditos = io.StringIO()
    api.checkRecursive([str(Path(principal.__file__).parents[1])], reporter.Reporter(ditos, ditos))
    assert "undefined name" not in ditos.getvalue(), ditos.getvalue()


def test_erro_ao_mostrar_avisa_em_vez_de_ficar_pela_metade(tmp_path, abrir, monkeypatch):
    criar(tmp_path / "b", "Uma")
    monkeypatch.setattr(principal.Mixer, "abrir", lambda *a: 1 / 0)
    ditos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: ditos.append(a[-1]))
    j = abrir()
    assert ditos and "ZeroDivisionError" in ditos[0] and j.p is None and j.paginas.currentWidget() is j.vazio
