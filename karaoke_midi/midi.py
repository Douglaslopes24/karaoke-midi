"""Monta os arquivos .mid (letra em eventos Lyric) e .kar (padrao Soft Karaoke)."""
from dataclasses import replace

import mido
import numpy as np
from scipy.ndimage import gaussian_filter1d

from . import harmonia, melodia
from .notas import Nota
from .projeto import INSTRUMENTOS
from .separar import FAIXAS, NOMES

PPQ = 480
_TROCAS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "♪": ""})


def _latin(s):
    """Aparelhos de karaoke leem Latin-1 (acentos do portugues inclusos)."""
    return s.translate(_TROCAS).encode("latin-1", "replace").decode("latin-1")


class MapaTempo:
    """Converte segundos do audio em ticks, com as batidas do MIDI em cima das da musica."""

    def __init__(self, batidas, duracao):
        b = np.asarray(batidas, float)
        if len(b) < 8:
            b = np.arange(0, duracao + 1, 0.5)
        else:
            n = np.arange(len(b))
            reta = np.polyval(np.polyfit(n, b, 1), n)
            b = reta + gaussian_filter1d(b - reta, 2, mode="nearest")   # tira o tremor da deteccao
            b = np.maximum.accumulate(b)
        passo = float(np.median(np.diff(b)))
        antes = max(1, round(b[0] / passo)) if b[0] > 0.05 else 0
        self.seg = np.concatenate([np.linspace(0, b[0], antes + 1)[:-1], b]) if antes else b - b[0]
        while self.seg[-1] < duracao + 1:
            self.seg = np.append(self.seg, self.seg[-1] + passo)
        # O tempo MIDI e inteiro em microssegundos por batida: recalcula para nao acumular erro.
        self.tempos = np.maximum(1, np.round(np.diff(self.seg) * 1e6)).astype(int)
        self.seg = np.concatenate([[0], np.cumsum(self.tempos) / 1e6])
        self.bpm = 60 / passo

    def tick(self, s):
        return int(round(np.interp(max(0, s), self.seg, np.arange(len(self.seg)) * PPQ)))


def _trilha(eventos, nome=None):
    """eventos: (tick, ordem, mensagem) em tempo absoluto."""
    t = mido.MidiTrack()
    if nome:
        t.append(mido.MetaMessage("track_name", name=_latin(nome)))
    agora = 0
    for tick, _, msg in sorted(eventos, key=lambda e: (e[0], e[1])):
        t.append(msg.copy(time=tick - agora))
        agora = tick
    t.append(mido.MetaMessage("end_of_track"))
    return t


def _trilha_notas(nome, notas, canal, programa, volume, posicao, mapa):
    ev = [(0, 0, mido.Message("control_change", channel=canal, control=7, value=volume)),
          (0, 0, mido.Message("control_change", channel=canal, control=10, value=posicao))]
    if programa is not None:
        ev.append((0, 0, mido.Message("program_change", channel=canal, program=programa)))
    por_altura = {}
    for n in sorted(notas, key=lambda n: n.inicio):
        por_altura.setdefault(n.altura, []).append(n)
    for altura, ns in por_altura.items():
        ticks = [mapa.tick(n.inicio) for n in ns]
        for i, n in enumerate(ns):
            ini, fim = ticks[i], max(ticks[i] + 1, mapa.tick(n.fim))
            if i + 1 < len(ns):
                if ticks[i + 1] <= ini:
                    continue
                fim = min(fim, ticks[i + 1])       # nunca duas vezes a mesma nota ao mesmo tempo
            ev.append((ini, 2, mido.Message("note_on", channel=canal, note=altura, velocity=n.forca)))
            ev.append((fim, 1, mido.Message("note_off", channel=canal, note=altura, velocity=0)))
    return _trilha(ev, nome)


_CANAIS = {"violao": 0, "piano": 1, "outros": 2, "baixo": 3, "backing": 4, "voz": 5, "bateria": 9}
_POSICAO = {"violao": 44, "piano": 84, "outros": 74, "backing": 54}         # estereo (64 = centro)


def montar(p, semitons=0, velocidade=1.0, kar=False, com_letra=True):
    """Monta o MIDI de um Projeto. kar=True usa o padrao Soft Karaoke."""
    v = 1 / velocidade
    mapa = MapaTempo(np.asarray(p.batidas) * v, p.duracao * v)
    m = mido.MidiFile(type=1, ticks_per_beat=PPQ, charset="latin-1")
    ritmo = [(0, 0, mido.MetaMessage("time_signature", numerator=4, denominator=4))]
    if p.tom:
        ritmo.append((0, 0, mido.MetaMessage("key_signature", key=_armadura(p.tom, semitons))))
    ant = None
    for i, t in enumerate(mapa.tempos):
        if t != ant:
            ritmo.append((i * PPQ, 0, mido.MetaMessage("set_tempo", tempo=int(t))))
        ant = t
    if kar:
        ritmo.append((0, 1, mido.MetaMessage("text", text="@KMIDI KARAOKE FILE")))
    else:
        ritmo += [(mapa.tick(t * v), 1, mido.MetaMessage("marker", text=harmonia.nome_acorde(a, b, semitons)))
                  for t, a, b in p.acordes]
    m.tracks.append(_trilha(ritmo, "Soft Karaoke" if kar else p.titulo))
    sil = melodia.do_projeto(p) if com_letra else []
    if com_letra and p.palavras:
        m.tracks.append(_trilha_letra(p, sil or _sem_melodia(p.palavras), mapa, v, kar))
    for nome in FAIXAS:
        f = p.faixas.get(nome)
        # A melodia da voz vai sempre, nem que seja muda: e por ela que os karaokes dao nota.
        if not f or not p.notas.get(nome) or not (f.no_midi or nome == "voz"):
            continue
        ns = [replace(n, inicio=n.inicio * v, fim=n.fim * v,
                      altura=n.altura if nome == "bateria" else min(127, max(0, n.altura + semitons)))
              for n in (_notas_da_melodia(sil) if nome == "voz" and sil else p.notas[nome])]
        programa = None if nome == "bateria" else INSTRUMENTOS[f.instrumento]
        m.tracks.append(_trilha_notas(_NO_MIDI.get(nome, NOMES[nome]), ns, _CANAIS[nome], programa,
                                      f.volume_midi if f.no_midi else 0,
                                      _POSICAO.get(nome, 64), mapa))
    return m


# Os karaokes acham a melodia pelo nome da trilha; "vocals" no backing os confundiria.
_NO_MIDI = {"voz": "Melodia (voz)", "backing": "Coro"}


def _notas_da_melodia(sil):
    return [Nota(s.inicio, s.fim, s.altura, 100) for s in sil if s.altura is not None]


def _sem_melodia(palavras):
    return [melodia.Silaba(w.texto, w.inicio, w.fim, None, True, w.nova_linha) for w in palavras]


def _armadura(tom, semitons):
    nomes = (("Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm") if tom[1] == "menor"
             else ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"))
    return nomes[(tom[0] + semitons) % 12]


def _trilha_letra(p, sil, mapa, v, kar):
    ev = [(0, -1, mido.MetaMessage("text", text=t))
          for t in ("@L" + _LINGUAS.get(p.idioma, "PORT"), "@T" + _latin(p.titulo))] if kar else []
    sil = [s for s in sil if s.texto]
    ultimo, linha = 0, -1
    for i, s in enumerate(sil):
        linha += s.nova_linha
        texto = _latin(s.texto)
        prox = sil[i + 1] if i + 1 < len(sil) else None
        fim_linha = prox is None or prox.nova_linha
        espaco = "" if fim_linha or not prox.palavra else " "
        ultimo = max(ultimo, mapa.tick(s.inicio * v))       # a ordem da letra nunca se inverte
        if kar:
            # "\\" limpa a tela, "/" pula linha; por isso saem do texto.
            texto = texto.replace("\\", "").replace("/", "-").lstrip("@")
            prefixo = ("\\" if linha % 4 == 0 else "/") if s.nova_linha else ""
            ev.append((ultimo, i, mido.MetaMessage("text", text=prefixo + texto + espaco)))
        else:
            ev.append((ultimo, i, mido.MetaMessage("lyrics", text=texto + ("\r" if fim_linha else espaco))))
    return _trilha(ev, "Words" if kar else "Letra")


_LINGUAS = {"pt": "PORT", "en": "ENGL", "es": "SPAN", "fr": "FREN", "it": "ITAL", "de": "GERM"}
