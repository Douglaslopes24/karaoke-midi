"""O processo a parte e o encaixe da letra."""
import numpy as np
import pytest

from karaoke_midi import oficina, redes, sincronia
from karaoke_midi.letra import Palavra


def test_cancelar_e_imediato(tmp_path):
    class Chega(Exception):
        pass

    def prog(f, t):
        raise Chega
    with pytest.raises(Chega):
        oficina.pedir("letra", prog, pasta=str(tmp_path), texto=None, ouvir=True)


def test_erro_do_outro_processo_chega(tmp_path):
    with pytest.raises(ValueError, match="Não consegui abrir"):
        oficina.pedir("letra", lambda f, t: None, pasta=str(tmp_path), texto=None, ouvir=True)


def test_se_cair_com_a_placa_repete_sem_ela(monkeypatch, tmp_path):
    falso = tmp_path / "falso.py"
    falso.write_text("import os,json,sys\nif os.environ['KARAOKE_MIDI_PLACA']=='1': os.abort()\nprint(json.dumps({'ok': 'sem placa'}))")
    monkeypatch.setattr(oficina, "__file__", str(falso))
    assert oficina.pedir("x", lambda f, t: None) == "sem placa"


class Falsa:
    def __init__(self, fator, quebra_na=99):
        self.n, self.fator, self.quebra_na = 0, fator, quebra_na

    def run(self, saidas, dados):
        self.n += 1
        if self.n >= self.quebra_na:
            raise RuntimeError("device removed")
        return [dados["x"] * self.fator]


@pytest.mark.parametrize("placa,fica", [(Falsa(2), True), (Falsa(2.5), False), (Falsa(2, 1), False), (Falsa(2, 4), False)])
def test_placa_so_se_o_resultado_for_igual(monkeypatch, placa, fica):
    monkeypatch.setattr(redes, "processador", lambda nome: Falsa(2))
    monkeypatch.setattr(redes.time, "perf_counter", iter(range(100)).__next__)
    r = redes.Rede("x")
    r._gpu = placa
    for i in range(4):
        assert np.allclose(r.run(None, {"x": np.ones(3) * i + 1})[0], 2 * i + 2)
    assert (r._gpu is not None) == fica == redes.agora


def test_encaixe(monkeypatch):
    """Rede de mentira que 'ouve' uma letra por vez em instantes conhecidos."""
    v = {c: i + 5 for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
    monkeypatch.setattr(sincronia, "_vocabulario", lambda: v)
    canta = [("ola", 1.0), ("mamma", 2.0), ("mia", 6.0)]
    marcas = {int((t + k * .1) * 50): v[c] for p, t in canta for k, c in enumerate(p)}

    def prob(mono, colunas, sessao, progresso):
        P = np.full((500, len(colunas)), -9.0, np.float32)
        P[:, 0] = -.01
        for q, c in marcas.items():
            P[q, colunas.index(c)], P[q, 0] = -.01, -9
        return P
    monkeypatch.setattr(sincronia, "_probabilidades", prob)
    voz = np.zeros((2, 441000), np.float32)
    voz[:, 6 * 44100:8 * 44100] = .5                              # segura a ultima nota ate 8 s
    ps = [Palavra(w, 0, 0, n) for w, n in (("Olá,", True), ("mamma", False), ("(2x)", False), ("mia!", True))]
    r = sincronia.sincronizar(voz, ps, sessao=1)
    assert [p.texto for p in r] == ["Olá,", "mamma", "(2x)", "mia!"]
    assert [round(r[i].inicio, 1) for i in (0, 1, 3)] == [1, 2, 6] and r[3].fim == pytest.approx(8, abs=.1)
    marcas.clear()
    assert sincronia.sincronizar(voz, ps, sessao=1) is None       # letra de outra musica
