"""Gera os arquivos finais de um projeto."""
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import audio, harmonia, letra, melodia, midi, sintetizar, video
from .projeto import nome_de_pasta
from .separar import NOMES

ITENS = {
    "pontos": "Karaokê que dá nota, com o som original (UltraStar: .txt + .mp3)",
    "mid": "MIDI com letra (.mid)",
    "kar": "Karaokê MIDI (.kar)",
    "mp3": "Playback em MP3, com os backing vocals de verdade",
    "wav": "Playback em WAV (qualidade máxima)",
    "video": "Vídeo de karaokê (.mp4)",
    "midi_mp3": "Som do MIDI em MP3",
    "letra": "Letra (.txt) e letra sincronizada (.lrc)",
    "cifra": "Cifra: letra com acordes (.txt)",
    "faixas": "Faixas separadas (.wav)",
}
PADRAO = ("pontos", "mid", "kar", "mp3", "letra")
PRECISA_DE_LETRA = ("video", "letra", "kar", "pontos")


def misturar(p, faixas):
    """Mistura as faixas com os volumes do mixer, ja no tom e na velocidade do projeto."""
    afinadas, bateria = None, None
    for nome, f in p.faixas.items():
        if f.muda or f.volume <= 0:
            continue
        x = faixas[nome] * f.volume
        if nome == "bateria":
            bateria = x
        else:
            afinadas = x if afinadas is None else afinadas + x
    if afinadas is None and bateria is None:
        return np.zeros((2, round(p.duracao / p.velocidade * audio.SR)), np.float32)
    partes = []
    if afinadas is not None:
        partes.append(audio.tom_e_velocidade(afinadas, p.semitons, p.velocidade))
    if bateria is not None:                              # bateria nao muda de tom
        partes.append(audio.tom_e_velocidade(bateria, 0, p.velocidade, bateria=True))
    return audio.sem_estourar(sum(partes))


def cifra(p):
    """Letra com os acordes em cima da silaba em que entram."""
    linhas = [p.titulo, f"Tom: {harmonia.nome_tom(p.tom, p.semitons)}", ""]
    acordes = [(t, harmonia.nome_acorde(a, b, p.semitons)) for t, a, b in p.acordes]
    vs = letra.versos(p.palavras)
    i, soltos = 0, []

    def despejar():
        for k in range(0, len(soltos), 8):
            linhas.append("[" + "  ".join(soltos[k:k + 8]) + "]")
        if soltos:
            linhas.append("")
        soltos.clear()

    for n, v in enumerate(vs):
        while i < len(acordes) and acordes[i][0] < v[0].inicio - 0.6:
            soltos.append(acordes[i][1])
            i += 1
        despejar()
        limite = min(v[-1].fim + 0.3, vs[n + 1][0].inicio - 0.6 if n + 1 < len(vs) else 1e9)
        limite = max(limite, v[-1].inicio + 0.05)
        cima, baixo, k = "", "", 0
        for j, w in enumerate(v):
            prox = v[j + 1].inicio if j + 1 < len(v) else limite
            coluna = len(baixo)
            while i < len(acordes) and acordes[i][0] < prox - (0.15 if j + 1 < len(v) else 0):
                cima = cima.ljust(coluna if not cima else max(coluna, len(cima) + 1)) + acordes[i][1]
                i += 1
            baixo += w.texto + " "
        if cima.strip():
            linhas.append(cima)
        linhas.append(baixo.rstrip())
    soltos += [a for _, a in acordes[i:]]
    if soltos:
        linhas.append("")
        despejar()
    return "\n".join(linhas).rstrip() + "\n"


def exportar(p, destino, itens, imagem=None, progresso=lambda f, t: None) -> list[Path]:
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    itens = [i for i in ITENS if i in itens and (p.palavras or i not in PRECISA_DE_LETRA)]
    if "pontos" in itens:
        if not melodia.do_projeto(p):
            itens.remove("pontos")
        elif "mp3" not in itens:                         # o .txt aponta para ele
            itens.append("mp3")
    nome = nome_de_pasta(p.titulo)
    ajuste = (f" (tom {p.semitons:+d})" if p.semitons else "") + (f" ({p.velocidade:.0%})" if p.velocidade != 1 else "")
    nome += ajuste
    palavras = [replace(w, inicio=w.inicio / p.velocidade, fim=w.fim / p.velocidade) for w in p.palavras]
    feitos = []

    def arquivo(final):
        feitos.append(destino / (nome + final))
        return feitos[-1]

    faixas = som = None
    if {"mp3", "wav", "video", "faixas"} & set(itens):
        progresso(0.02, "Carregando as faixas")
        faixas = p.carregar_faixas()
    if {"mp3", "wav", "video"} & set(itens):
        progresso(0.08, "Misturando o playback")
        som = misturar(p, faixas)
    for i, item in enumerate(itens):
        progresso(0.15 + 0.85 * i / len(itens), f"Criando: {ITENS[item]}")
        if item == "mid":
            midi.montar(p, p.semitons, p.velocidade).save(arquivo(".mid"))
        elif item == "pontos":
            arquivo(" - playback.txt").write_text(melodia.ultrastar(p, f"{nome} - playback.mp3"), "utf-8")
        elif item == "kar":
            midi.montar(p, p.semitons, p.velocidade, kar=True).save(arquivo(".kar"))
        elif item in ("mp3", "wav"):
            audio.salvar(arquivo(f" - playback.{item}"), som)
        elif item == "video":
            video.criar(arquivo(" - karaoke.mp4"), som, p.titulo, palavras, imagem)
        elif item == "midi_mp3":
            audio.salvar(arquivo(" - som do MIDI.mp3"),
                         sintetizar.renderizar(midi.montar(p, p.semitons, p.velocidade)))
        elif item == "letra":
            arquivo(" - letra.txt").write_text(letra.para_txt(palavras), "utf-8")
            arquivo(" - playback.lrc").write_text(letra.para_lrc(palavras, p.titulo), "utf-8")
        elif item == "cifra":
            arquivo(" - cifra.txt").write_text(cifra(p), "utf-8")
        elif item == "faixas":
            pasta = destino / (nome + " - faixas")
            pasta.mkdir(exist_ok=True)
            for n, x in faixas.items():
                x = audio.tom_e_velocidade(x, p.semitons, p.velocidade, bateria=n == "bateria")
                audio.salvar(pasta / (NOMES[n].replace(" / ", " e ") + ".wav"), x)
            feitos.append(pasta)
    progresso(1, "Arquivos prontos!")
    return feitos
