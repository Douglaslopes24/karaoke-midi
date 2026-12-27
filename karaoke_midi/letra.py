"""Letra: reconhecimento da voz, correcao pela letra oficial e quebra em versos."""
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .audio import SR
from .caminhos import modelo
from .redes import nucleos


@dataclass
class Palavra:
    texto: str
    inicio: float
    fim: float
    nova_linha: bool = False


def reconhecer(voz, idioma="pt", progresso=lambda f: None):
    """Ouve a faixa so com as vozes e devolve as palavras com o tempo de cada uma."""
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly

    mono = resample_poly(voz.mean(axis=0), 160, 441).astype(np.float32)
    rede = WhisperModel(str(modelo("whisper").resolve()), device="cpu", compute_type="int8",
                        cpu_threads=nucleos(), local_files_only=True)
    trechos, info = rede.transcribe(mono, language=idioma, word_timestamps=True, beam_size=5,
                                    condition_on_previous_text=False)
    palavras = []
    for t in trechos:
        for i, p in enumerate(t.words or []):
            if p.word.strip():
                palavras.append(Palavra(p.word.strip(), float(p.start), float(p.end), i == 0))
        progresso(min(1.0, t.end / max(info.duration, 0.1)))
    return quebrar_versos(so_com_voz(palavras, voz))


def so_com_voz(palavras, voz):
    """Descarta palavras que o reconhecedor 'inventou' em trechos sem ninguem cantando."""
    mono = voz.mean(axis=0)
    n = SR // 20
    rms = np.sqrt((mono[:len(mono) // n * n].reshape(-1, n) ** 2).mean(axis=1))
    if not len(rms):
        return []
    limite = max(np.percentile(rms, 95) * 0.03, 1e-4)
    saida, linha = [], False
    for p in palavras:
        linha |= p.nova_linha
        a = int(p.inicio * 20)
        if rms[a:max(a + 1, int(p.fim * 20) + 1)].max(initial=0) > limite:
            saida.append(Palavra(p.texto, p.inicio, p.fim, linha))
            linha = False
    return saida


def quebrar_versos(palavras, maximo=38, pausa=0.9):
    """Versos curtos o bastante para a tela do karaoke; frases longas viram partes parecidas."""
    frases, tamanho = [], 0
    for i, p in enumerate(palavras):
        if (i == 0 or p.nova_linha or p.inicio - palavras[i - 1].fim > pausa
                or tamanho >= 15 and palavras[i - 1].texto[-1] in ",.;:!?"):
            frases.append([])
            tamanho = 0
        frases[-1].append(p)
        tamanho += len(p.texto) + 1
    for frase in frases:
        total = sum(len(p.texto) + 1 for p in frase)
        partes = -(-total // maximo)
        lidas, parte = 0, 0
        for i, p in enumerate(frase):
            meio = lidas + (len(p.texto) + 1) / 2
            p.nova_linha = i == 0 or int(meio * partes / total) > parte
            parte = int(meio * partes / total)
            lidas += len(p.texto) + 1
    return palavras


def do_texto(texto):
    """A letra oficial, um verso por linha, ainda sem os tempos. Marcas como [Refrão] ficam de fora."""
    return [Palavra(w, 0, 0, i == 0) for linha in texto.splitlines()
            if linha.strip() and not re.fullmatch(r"\s*\[.*\]\s*", linha)
            for i, w in enumerate(linha.split())]


def _chave(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if c.isalnum())


def alinhar(ouvidas, texto):
    """Usa as palavras do texto oficial com os tempos das palavras ouvidas."""
    alvo = do_texto(texto)
    if not alvo or not ouvidas:
        raise ValueError("A letra está vazia ou não ouvi ninguém cantando para sincronizá-la.")
    a, b = [_chave(p.texto) for p in ouvidas], [_chave(p.texto) for p in alvo]
    fim_antes = max(0.0, ouvidas[0].inicio)
    for op, a1, a2, b1, b2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for i, j in zip(range(a1, a2), range(b1, b2)):
                alvo[j].inicio, alvo[j].fim = ouvidas[i].inicio, ouvidas[i].fim
        elif b2 > b1:
            if a2 > a1:                                      # palavras ouvidas errado
                ini, fim = ouvidas[a1].inicio, ouvidas[a2 - 1].fim
            else:                                            # palavras que nao foram ouvidas
                ini = fim_antes
                fim = ouvidas[a1].inicio if a1 < len(ouvidas) else ini + 0.35 * (b2 - b1)
                ini = max(ini, fim - 0.6 * (b2 - b1))
            _distribuir(alvo[b1:b2], ini, fim)
        if a2 > a1:
            fim_antes = ouvidas[a2 - 1].fim
    return alvo


def _distribuir(palavras, ini, fim):
    pesos = np.cumsum([0] + [len(p.texto) + 1 for p in palavras])
    t = ini + (max(fim, ini) - ini) * pesos / pesos[-1]
    for p, x, y in zip(palavras, t[:-1], t[1:]):
        p.inicio, p.fim = float(x), float(y)


_TEMPO = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")


def ler_lrc(texto):
    """Letra ja sincronizada por verso (.lrc)."""
    linhas = []
    for l in texto.splitlines():
        marcas = _TEMPO.findall(l)
        frase = re.sub(r"<[\d:.]+>", "", _TEMPO.sub("", l)).strip()
        linhas += [(int(m) * 60 + float(s.replace(":", ".")), frase) for m, s in marcas]
    linhas.sort(key=lambda x: x[0])
    saida = []
    for i, (t, frase) in enumerate(linhas):
        ps = [Palavra(w, 0, 0, k == 0) for k, w in enumerate(frase.split())]
        if ps:
            dur = 0.09 * len(frase) + 0.5
            prox = linhas[i + 1][0] if i + 1 < len(linhas) else t + dur
            _distribuir(ps, t, min(prox, t + dur))
            saida += ps
    return saida


def e_lrc(texto):
    return bool(_TEMPO.search(texto))


def ler_texto(caminho):
    dados = Path(caminho).read_bytes()
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", "replace")     # Bloco de Notas antigo


def versos(palavras):
    linhas = []
    for p in palavras:
        if p.nova_linha or not linhas:
            linhas.append([])
        linhas[-1].append(p)
    return linhas


def para_txt(palavras):
    return "\n".join(" ".join(p.texto for p in v) for v in versos(palavras)) + "\n"


def para_lrc(palavras, titulo=""):
    saida = [f"[ti:{titulo}]"] if titulo else []
    for v in versos(palavras):
        c = round(v[0].inicio * 100)
        saida.append(f"[{c // 6000:02d}:{c // 100 % 60:02d}.{c % 100:02d}]" + " ".join(p.texto for p in v))
    return "\n".join(saida) + "\n"


def editar_verso(palavras, n, texto):
    """Troca o texto do verso n mantendo os tempos; texto vazio apaga o verso."""
    vs = versos(palavras)
    v, novas = vs[n], texto.split()
    if len(novas) == len(v):
        vs[n] = [Palavra(t, w.inicio, w.fim, w.nova_linha) for t, w in zip(novas, v)]
    else:
        ps = [Palavra(t, 0, 0, i == 0) for i, t in enumerate(novas)]
        if ps:
            _distribuir(ps, v[0].inicio, v[-1].fim)
        vs[n] = ps
    return [w for v in vs for w in v]


def mover_verso(palavras, n, inicio):
    """Leva o verso n para comecar em `inicio`, sem mudar o ritmo das palavras."""
    vs = versos(palavras)
    d = max(0.0, inicio) - vs[n][0].inicio
    vs[n] = [Palavra(w.texto, w.inicio + d, w.fim + d, w.nova_linha) for w in vs[n]]
    vs.sort(key=lambda v: v[0].inicio)
    return [w for v in vs for w in v]


def deslocar(palavras, segundos):
    return [Palavra(w.texto, max(0.0, w.inicio + segundos), max(0.05, w.fim + segundos), w.nova_linha)
            for w in palavras]


def inserir_verso(palavras, inicio, texto):
    ps = [Palavra(t, 0, 0, i == 0) for i, t in enumerate(texto.split())]
    if not ps:
        return palavras
    _distribuir(ps, inicio, inicio + 0.09 * len(texto) + 0.5)
    vs = versos(palavras) + [ps]
    vs.sort(key=lambda v: v[0].inicio)
    return [w for v in vs for w in v]


def ler_tempo(s):
    """'1:02.5' ou '62.5' -> segundos."""
    partes = s.strip().replace(",", ".").split(":")
    if not 1 <= len(partes) <= 2:
        raise ValueError("Escreva o tempo como 1:02.50")
    valores = [float(x) for x in partes]
    return valores[0] * 60 + valores[1] if len(valores) == 2 else valores[0]


def escrever_tempo(t):
    c = round(max(0, t) * 100)
    return f"{c // 6000}:{c // 100 % 60:02d}.{c % 100:02d}"
