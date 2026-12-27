import mido
import numpy as np
import pytest

from karaoke_midi import audio, exportar, harmonia, letra, melodia, midi, notas, projeto, separar, sintetizar, tela, video
from karaoke_midi.letra import Palavra
from karaoke_midi.notas import Nota
from karaoke_midi.projeto import Faixa, Projeto


def novo(tmp_path=None, **k):
    base = dict(titulo="Canção", pasta=tmp_path, duracao=20.0, batidas=[i * .5 for i in range(1, 39)], bpm=120.0,
                tom=(7, "maior"), faixas={"piano": Faixa(), "bateria": Faixa(instrumento="Bateria")},
                notas={"piano": [Nota(1, 2, 60, 90)], "bateria": [Nota(1, 1.1, 36, 100)]})
    return Projeto(**{**base, **k})


def absoluto(m):
    t = 0
    for e in m:
        t += e.time
        yield t, e


def test_stft_ida_e_volta():
    x = np.random.default_rng(0).normal(size=(2, 1024 * 255)).astype(np.float32)
    y = separar.istft(separar.stft(x, 5120), 5120, x.shape[1])
    assert np.abs(x - y)[:, 5120:-5120].max() < 1e-3


def test_blocos_emendam_sem_falha(monkeypatch):
    """Com uma rede 'identidade', a saida tem de ser igual a entrada em toda a musica."""
    class Falsa:
        def __init__(self, *a, **k): pass
        def get_inputs(self): return [type("E", (), {"name": "x"})]
        def run(self, _, d): return [d["x"]]
    monkeypatch.setattr(separar.ort, "InferenceSession", Falsa)
    monkeypatch.setattr(separar, "arquivo_modelo", lambda *a: "")
    t = np.arange(audio.SR * 14 + 123) / audio.SR
    x = np.stack([np.sin(2 * np.pi * 440 * t), np.sin(2 * np.pi * 1000 * t)]).astype(np.float32)
    for m in (separar.KARAOKE, separar.VOCAIS):
        y = separar.aplicar(m, x) / m.ganho
        assert y.shape == x.shape
        assert np.abs(x - y)[:, 2000:-2000].max() < 0.01


@pytest.mark.parametrize("vel", [1.0, 0.8])
def test_mapa_de_tempo_preserva_segundos(tmp_path, vel):
    rng = np.random.default_rng(1)
    tempos = [0.0, 0.33, 12.345, 80.2, 150.0]
    p = novo(duracao=160, batidas=list(0.7 + np.cumsum(0.5 + rng.normal(0, .02, 300))),
             notas={"piano": [Nota(t, t + .2, 60, 90) for t in tempos]},
             palavras=[Palavra(f"p{i}", t, t + .2, i == 0) for i, t in enumerate(tempos)])
    midi.montar(p, 3, vel).save(tmp_path / "a.mid")
    ev = list(absoluto(mido.MidiFile(tmp_path / "a.mid", charset="latin-1")))
    assert np.allclose([t for t, e in ev if e.type == "note_on"], np.array(tempos) / vel, atol=.002)
    assert np.allclose([t for t, e in ev if e.type == "lyrics"], np.array(tempos) / vel, atol=.002)
    assert {e.note for _, e in ev if e.type == "note_on"} == {63}


def test_transpor_nao_mexe_na_bateria():
    ev = [e for _, e in absoluto(midi.montar(novo(), 2)) if e.type == "note_on"]
    assert {(e.channel, e.note) for e in ev} == {(1, 62), (9, 36)}


def test_kar_com_acentos(tmp_path):
    ps = [Palavra("Coração", 0, 1, True), Palavra("não…", 1, 2), Palavra("“É”", 2, 3, True), Palavra("日", 3, 4)]
    midi.montar(novo(palavras=ps), kar=True).save(tmp_path / "a.kar")
    m = mido.MidiFile(tmp_path / "a.kar", charset="latin-1")
    textos = [e.text for e in m.tracks[1] if e.type == "text"]
    assert textos == ["@LPORT", "@TCanção", "\\Coração ", "não...", '/"É" ', "?"]
    assert m.tracks[0][0].name == "Soft Karaoke" and m.tracks[1][0].name == "Words"


def test_notas_repetidas_nao_se_sobrepoem():
    m = midi.montar(novo(notas={"piano": [Nota(0, 2, 60, 90), Nota(1, 3, 60, 90)]}))
    tipos = [e.type for e in m.tracks[-1] if e.type.startswith("note")]
    assert tipos == ["note_on", "note_off", "note_on", "note_off"]


def test_projeto_ida_e_volta(tmp_path):
    p = novo(tmp_path, palavras=[Palavra("oi", 1, 2, True)], acordes=[(0.0, 7, "m7")], semitons=-2)
    (tmp_path / "faixas").mkdir()
    for n in p.faixas:
        p.caminho_faixa(n).touch()
    p.salvar()
    assert Projeto.abrir(tmp_path) == p
    p.arquivo.write_text("{quebrado")
    with pytest.raises(ValueError):
        Projeto.abrir(tmp_path)


def test_nome_de_pasta():
    assert projeto.nome_de_pasta('AC/DC: "Oi?" ') == "AC_DC_ _Oi__"
    assert projeto.nome_de_pasta("con") == "_con"
    assert projeto.nome_de_pasta("...") == "musica"


def test_exportar_tudo(tmp_path):
    p = novo(tmp_path / "p", duracao=4.0, batidas=[.5 * i for i in range(1, 9)], semitons=1, velocidade=1.25,
             palavras=[Palavra("Olá", 1, 1.5, True), Palavra("amor", 1.5, 2)], acordes=[(0.0, 7, ""), (1.6, 0, "")])
    (p.pasta / "faixas").mkdir(parents=True)
    t = np.arange(4 * audio.SR) / audio.SR
    x = np.stack([np.sin(2 * np.pi * 440 * t)] * 2).astype(np.float32) * .3
    for n in p.faixas:
        audio.salvar(p.caminho_faixa(n), x)
    fs = exportar.exportar(p, tmp_path / "saída ção", list(exportar.ITENS))
    assert len(fs) == 10 and all(f.exists() for f in fs)
    y = audio.carregar(next(f for f in fs if f.suffix == ".wav"))
    assert y.shape[1] == pytest.approx(4 / 1.25 * audio.SR, abs=10)
    piano = audio.carregar(next(f for f in fs if f.is_dir()) / "Piano e Teclado.wav")[0]
    pico = np.argmax(np.abs(np.fft.rfft(piano))) * audio.SR / len(piano)
    assert pico == pytest.approx(440 * 2 ** (1 / 12), rel=.001)
    texto = next(f for f in fs if "cifra" in f.name).read_text("utf-8")
    assert "Tom: Láb maior (Ab)" in texto
    assert texto.splitlines()[-2:] == ["    C#", "Olá amor"]


def test_sem_letra_nao_cria_video(tmp_path):
    fs = exportar.exportar(novo(tmp_path), tmp_path, ["mid", "kar", "video", "letra"])
    assert [f.suffix for f in fs] == [".mid"]


def test_sintetizador_toca():
    y = sintetizar.renderizar(midi.montar(novo()))
    assert y.shape[0] == 2 and np.abs(y[:, :audio.SR // 2]).max() < 1e-3 < np.abs(y[:, int(1.1 * audio.SR):2 * audio.SR]).max()


def test_acordes_e_tom():
    """I-vi-IV-V em sol, dois compassos cada."""
    seq = [(7, (0, 4, 7), ""), (4, (0, 3, 7), "m"), (0, (0, 4, 7), ""), (2, (0, 4, 7), "")]
    harm, baixo = [], []
    for i in range(8):
        r, forma, _ = seq[i % 4]
        harm += [Nota(i * 2, i * 2 + 1.9, 60 + (r + x) % 12, 90) for x in forma]
        baixo.append(Nota(i * 2, i * 2 + 1.9, 36 + r, 100))
    b = [i * .5 for i in range(33)]
    ac = harmonia.detectar_acordes(harm, baixo, b, 16)
    assert [(t, tipo) for _, t, tipo in ac] == [(r, tp) for r, _, tp in seq] * 2
    assert np.allclose([t for t, *_ in ac], np.arange(8) * 2, atol=.51)
    assert harmonia.detectar_tom(harm + baixo) == (7, "maior")
    assert harmonia.nome_tom((7, "maior"), 2) == "Lá maior (A)"


def test_batidas_de_metronomo():
    x = np.zeros(audio.SR * 20, np.float32)
    for k in range(int(20 / .6)):
        i = int((k * .6 + .3) * audio.SR)
        x[i:i + 2000] += np.random.default_rng(k).normal(size=2000)[: len(x) - i] * np.exp(-np.arange(2000) / 300)
    b = harmonia.detectar_batidas(np.stack([x, x]))
    assert np.median(np.diff(b)) == pytest.approx(.6, abs=.01)
    assert np.abs((b[2:-2] - .3 + .3) % .6 - .3).max() < .05


def test_telas_nao_se_sobrepoem():
    ps = [Palavra(f"v{i}", t, t + 1.5, True) for i, t in enumerate([3, 5, 7, 9, 11, 13, 30, 32])]
    ts = tela.montar_telas(ps)
    assert [len(t.linhas) for t in ts] == [4, 2, 2]
    assert all(a.fim <= b.inicio for a, b in zip(ts, ts[1:]))
    assert all(t.inicio <= t.linhas[0][0].inicio and t.fim >= t.linhas[-1][-1].fim - .01 for t in ts)
    assert "\\kf150}v0" in video.legenda("T", ps, 40)


def test_alinhar_corrige_e_preenche():
    ouvidas = [Palavra("meu", 1, 1.4, True), Palavra("curasão", 1.4, 2), Palavra("bate", 2, 2.5), Palavra("feliz", 4, 5)]
    r = letra.alinhar(ouvidas, "[Refrão]\nMeu coração\nbate tão feliz, meu bem")
    assert [p.texto for p in r] == ["Meu", "coração", "bate", "tão", "feliz,", "meu", "bem"]
    assert [p.nova_linha for p in r] == [True, False, True, False, False, False, False]
    assert r[1].inicio == 1.4 and r[2].inicio == 2 and 2.5 <= r[3].inicio < 4 and r[4].inicio == 4
    assert all(a.inicio <= b.inicio for a, b in zip(r, r[1:]))


def test_lrc_ida_e_volta():
    ps = letra.ler_lrc("[ti:x]\n[00:10.50]Olá meu amor\n[01:02.25]Tchau")
    assert [(p.texto, round(p.inicio, 2)) for p in ps if p.nova_linha] == [("Olá", 10.5), ("Tchau", 62.25)]
    assert letra.para_lrc(ps) == "[00:10.50]Olá meu amor\n[01:02.25]Tchau\n"


def test_versos_equilibrados():
    ps = [Palavra("abcde", i * .3, i * .3 + .2, i == 0) for i in range(8)]
    letra.quebrar_versos(ps)
    assert [len(v) for v in letra.versos(ps)] == [4, 4]


def test_bateria_acha_bumbo_e_chimbal():
    x, rng = np.zeros(audio.SR * 8, np.float32), np.random.default_rng(0)
    t = np.arange(8000) / audio.SR
    bumbo = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 25)
    chiado = np.diff(np.diff(np.diff(rng.normal(size=8003)))) * np.exp(-t * 80) * .1
    for k in range(7):
        i = int((k + .5) * audio.SR); x[i:i + 8000] += bumbo
        j = i + audio.SR // 2; x[j:j + 8000] += chiado
    r = notas.transcrever_bateria(np.stack([x, x]))
    for altura, desvio in ((notas.BUMBO, .5), (notas.CHIMBAL, 1.0)):
        assert np.allclose([n.inicio for n in r if n.altura == altura], np.arange(7) + desvio, atol=.02)


def test_transcreve_escala():
    """Precisa do modelo basic-pitch ja baixado (ou internet)."""
    alturas, x = [60, 64, 67, 72, 65, 62, 59, 55], np.zeros(audio.SR * 9)
    t = np.arange(int(.9 * audio.SR)) / audio.SR
    for k, a in enumerate(alturas):
        f = 440 * 2 ** ((a - 69) / 12); i = int((k + .5) * audio.SR)
        x[i:i + len(t)] = sum(np.sin(2 * np.pi * f * h * t) / h ** 1.5 for h in range(1, 6)) * np.exp(-2 * t) * .3
    r = notas.transcrever(np.stack([x, x]).astype(np.float32), mono=True)
    assert [n.altura for n in r] == alturas
    assert np.allclose([n.inicio for n in r], np.arange(8) + .5, atol=.04)


def test_audio_ilegivel(tmp_path):
    (tmp_path / "x.mp3").write_text("nada")
    with pytest.raises(ValueError):
        audio.carregar(tmp_path / "x.mp3")


def test_editar_letra():
    ps = [Palavra("um", 1, 2, True), Palavra("dois", 2, 3), Palavra("tres", 5, 6, True)]
    r = letra.editar_verso(ps, 0, "Um DOIS")
    assert [(w.texto, w.inicio) for w in r] == [("Um", 1), ("DOIS", 2), ("tres", 5)]
    r = letra.editar_verso(ps, 0, "a b c")
    assert len(r) == 4 and r[0].inicio == 1 and r[2].fim == 3 and [w.nova_linha for w in r] == [True, False, False, True]
    assert [w.texto for w in letra.editar_verso(ps, 0, " ")] == ["tres"]
    r = letra.mover_verso(ps, 0, 7)
    assert [(w.texto, w.inicio) for w in r] == [("tres", 5), ("um", 7), ("dois", 8)]
    assert letra.inserir_verso(ps, 4, "novo")[2].texto == "novo"
    assert letra.ler_tempo("1:02,5") == 62.5 and letra.escrever_tempo(62.5) == "1:02.50"
    with pytest.raises(ValueError):
        letra.ler_tempo("abc")


def test_cancelar_nao_deixa_restos(tmp_path):
    audio.salvar(tmp_path / "a.wav", np.random.default_rng(0).normal(size=(2, audio.SR * 4)).astype(np.float32) * .1)

    def progresso(f, t):
        if f > 0.02:
            raise projeto.Cancelado
    with pytest.raises(projeto.Cancelado):
        projeto.analisar(tmp_path / "a.wav", tmp_path / "bib", progresso=progresso)
    assert not list((tmp_path / "bib").iterdir())


def test_silencio_e_curto(tmp_path):
    audio.salvar(tmp_path / "s.wav", np.zeros((2, audio.SR * 5), np.float32))
    audio.salvar(tmp_path / "c.wav", np.ones((2, audio.SR), np.float32) * .1)
    for n in ("s.wav", "c.wav"):
        with pytest.raises(ValueError):
            projeto.analisar(tmp_path / n, tmp_path / "bib")
    assert not (tmp_path / "bib").exists()


@pytest.mark.parametrize("semitons,vel", [(1, 1), (-3, 1), (5, .8), (0, .8), (-7, 1.5)])
def test_mudar_tom_fica_afinado(semitons, vel):
    t = np.arange(8 * audio.SR) / audio.SR
    x = np.stack([sum(np.sin(2 * np.pi * 110 * h * t) / h ** 2 for h in (1, 2, 3))] * 2).astype(np.float32) * .3
    y = audio.tom_e_velocidade(x, semitons, vel)
    assert y.shape[1] == round(8 / vel * audio.SR)
    m = y[0][audio.SR:4 * audio.SR]
    pico = np.argmax(np.abs(np.fft.rfft(m * np.hanning(len(m)), 24 * audio.SR))) / 24
    assert abs(1200 * np.log2(pico / (110 * 2 ** (semitons / 12)))) < 3


@pytest.mark.parametrize("palavra, partes", [
    ("coração", "co-ra-ção"), ("quero", "que-ro"), ("trabalho", "tra-ba-lho"), ("saúde", "sa-ú-de"),
    ("amor,", "a-mor,"), ("cantando", "can-tan-do"), ("é", "é"), ("Brasil", "Bra-sil"), ("guitarra", "gui-tar-ra"),
    ("hmm", "hmm"), ("aquele", "a-que-le"), ("não", "não")])
def test_silabas(palavra, partes):
    assert "-".join(melodia.silabas(palavra)) == partes


def cantada(tmp_path=None, **k):
    ps = [Palavra("canta", i, i + .8, i % 4 == 0) for i in range(1, 15)]
    # Cada palavra: duas notas, a primeira um pouco depois do inicio que o reconhecedor deu.
    voz = [Nota(w.inicio + d, w.inicio + d + .3, 60 + j + i % 5, 90) for i, w in enumerate(ps) for j, d in enumerate((.15, .45))]
    return novo(tmp_path, palavras=ps, faixas={"piano": Faixa(), "voz": Faixa(no_midi=False, instrumento="Flauta")},
                notas={"piano": [Nota(1, 2, 60, 90)], "voz": voz}, **k)


@pytest.mark.parametrize("kar", [False, True])
def test_melodia_comeca_com_as_silabas(kar):
    m = midi.montar(cantada(), 2, 1.25, kar=kar)
    t = next(t for t in m.tracks if t.name == "Melodia (voz)")
    assert next(e.value for e in t if e.type == "control_change" and e.control == 7) == 0       # muda, mas presente
    def tempos(t, tipo):
        s, saida = 0, []
        for e in t:
            s += e.time
            if e.type == tipo and not getattr(e, "text", "").startswith("@"):
                saida.append(s)
        return saida
    letra_ = next(t for t in m.tracks if t.name == ("Words" if kar else "Letra"))
    assert tempos(t, "note_on") == tempos(letra_, "text" if kar else "lyrics") and len(tempos(t, "note_on")) == 28
    assert [e.note for e in t if e.type == "note_on"][:3] == [62, 63, 63]


def test_ultrastar():
    p = cantada(semitons=1)
    p.palavras.append(Palavra("fim", 18, 18.5))          # sem nota: aparece, mas nao vale pontos
    ls = melodia.ultrastar(p, "a.mp3").splitlines()
    assert "#MP3:a.mp3" in ls and "#BPM:750" in ls and "#GAP:1150" in ls
    notas_ = [l for l in ls if l[0] in ":F"]
    assert notas_[:3] == [": 0 15 1 can", ": 15 15 2 ta", ": 50 15 2  can"]
    assert notas_[-1].startswith("F ") and notas_[-1].endswith(" 0  fim")
    fim = 0
    for l in notas_:
        ini, dur = map(int, l.split()[1:3])
        assert ini >= fim and dur > 0
        fim = ini + dur


def test_exportar_pontos_leva_o_mp3(tmp_path):
    p = cantada(tmp_path / "p")
    (p.pasta / "faixas").mkdir(parents=True)
    for n in p.faixas:
        audio.salvar(p.caminho_faixa(n), np.zeros((2, audio.SR * 20), np.float32))
    fs = exportar.exportar(p, tmp_path, ["pontos"])
    assert [f.name for f in fs] == ["Canção - playback.txt", "Canção - playback.mp3"]
    assert f"#MP3:{fs[1].name}" in fs[0].read_text("utf-8")
    assert not exportar.exportar(novo(tmp_path), tmp_path, ["pontos"])
