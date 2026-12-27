"""Encaixa a letra na voz: acha o instante em que cada palavra e cantada.

Uma rede (Omnilingual ASR CTC 300M, Meta, Apache 2.0) diz, a cada 20 ms, qual letra do alfabeto esta soando; o melhor
caminho pelo texto inteiro da o tempo de cada palavra. Entre os versos ha um coringa, que engole o que nao esta
no texto (vocalises, refrao que a letra nao repete).
"""
import logging
import unicodedata

import numpy as np

from . import redes
from .audio import SR
from .caminhos import modelo
from .letra import Palavra

ARQUIVO = "alinhador.onnx"
_SR = 16000
_QUADRO = 320                    # 20 ms
_BLOCO, _MARGEM = 24 * 50, 2 * 50        # em quadros
_BRANCO = 0
CERTEZA = 0.02                   # abaixo disso, a letra e de outra musica (medido: certas > 0,04; erradas < 0,015)
_LETRAS = None


def _vocabulario():
    global _LETRAS
    if _LETRAS is None:
        _LETRAS = {}
        for linha in modelo("alinhador.txt").read_text("utf-8").splitlines():
            s, _, i = linha.rpartition(" ")
            if len(s) == 1:
                _LETRAS.setdefault(s, int(i))
    return _LETRAS


def _simbolos(texto):
    """Letras da palavra que a rede conhece; acento que ela nao tem vira a letra simples."""
    v, saida = _vocabulario(), []
    for c in unicodedata.normalize("NFC", texto.lower()):
        if c.isalnum() or c == "'":
            if c not in v:
                c = unicodedata.normalize("NFD", c)[0]
            if c in v:
                saida.append(v[c])
    return saida


def _probabilidades(mono, colunas, sessao, progresso):
    """log P[quadro, coluna] so das letras usadas, em blocos com sobra nas bordas."""
    n = -(-len(mono) // _QUADRO)
    x = np.pad(mono, (_MARGEM * _QUADRO, (_BLOCO + _MARGEM + 1) * _QUADRO))
    saida = np.empty((n, len(colunas)), np.float32)
    entrada = sessao.get_inputs()[0].name
    for a in range(0, n, _BLOCO):
        b = x[a * _QUADRO:(a + _BLOCO + 2 * _MARGEM) * _QUADRO + 80]
        b = (b - b.mean()) / np.sqrt(b.var() + 1e-5)
        z = sessao.run(None, {entrada: b[None].astype(np.float32)})[0][0]
        z = z - z.max(axis=1, keepdims=True)
        z = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
        fim = min(n, a + _BLOCO)
        saida[a:fim] = z[_MARGEM:_MARGEM + fim - a][:, colunas]
        progresso(fim / n)
    return saida


def _caminho(emissao, repete):
    """Viterbi. emissao [T, S]: estados pares sao pausas (branco/coringa), impares sao letras.

    `repete[s]`: a letra s e igual a anterior e por isso exige a pausa no meio.
    """
    T, S = emissao.shape
    p = np.full(S, -np.inf, np.float32)
    p[:2] = emissao[0, :2]
    volta = np.zeros((T, S), np.int8)
    pula = np.zeros(S, bool)
    pula[3::2] = ~repete[3::2]
    for t in range(1, T):
        um, dois = np.full(S, -np.inf, np.float32), np.full(S, -np.inf, np.float32)
        um[1:], dois[2:] = p[:-1], p[:-2]
        dois[~pula] = -np.inf
        melhor = p.copy()
        k = volta[t]
        m = um > melhor
        melhor[m], k[m] = um[m], 1
        m = dois > melhor
        melhor[m], k[m] = dois[m], 2
        p = melhor + emissao[t]
    s = S - 1 if p[-1] >= p[-2] else S - 2
    estados = np.empty(T, np.int32)
    for t in range(T - 1, -1, -1):
        estados[t] = s
        s -= int(volta[t, s])
    return estados


def tempos(voz, palavras, sessao, coringa=-0.05, progresso=lambda f: None):
    """[(inicio, fim, confianca)] de cada palavra (texto, comeca_verso); None para as que nao tem letras."""
    from scipy.signal import resample_poly
    mono = resample_poly(voz.mean(axis=0), 160, 441).astype(np.float32)
    alvos, dono, verso = [], [], []
    for i, (texto, novo) in enumerate(palavras):
        for k, s in enumerate(_simbolos(texto)):
            alvos.append(s); dono.append(i); verso.append(novo and k == 0)
    if not alvos or len(alvos) * 2 > len(mono) // _QUADRO:
        return [None] * len(palavras)
    colunas = sorted({_BRANCO, *alvos})
    onde = {c: j for j, c in enumerate(colunas)}
    P = _probabilidades(mono, colunas, sessao, progresso)
    S = 2 * len(alvos) + 1
    E = np.empty((len(P), S), np.float32)
    E[:, 1::2] = P[:, [onde[a] for a in alvos]]
    E[:, 0::2] = P[:, [onde[_BRANCO]]]
    livres = [2 * j for j, v in enumerate(verso) if v] + [0, S - 1]
    E[:, livres] = np.maximum(E[:, livres], coringa)
    repete = np.zeros(S, bool)
    repete[3::2] = np.array(alvos[1:]) == np.array(alvos[:-1])
    estados = _caminho(E, repete)
    saida = [None] * len(palavras)
    dono = np.array(dono)
    letra_t = np.flatnonzero(estados % 2)
    for i in np.unique(dono):
        t = letra_t[dono[estados[letra_t] // 2] == i]
        if len(t):
            saida[i] = (t[0] * _QUADRO / _SR, (t[-1] + 1) * _QUADRO / _SR, float(np.exp(E[t, estados[t]].mean())))
    return saida


def _ate_calar(voz, fins, limites):
    """Estica cada palavra enquanto a voz segura a nota, sem invadir a palavra seguinte."""
    n = SR // 50
    mono = voz.mean(axis=0)
    rms = np.sqrt((mono[:len(mono) // n * n].reshape(-1, n) ** 2).mean(axis=1))
    piso = np.percentile(rms, 95) * 0.1 if len(rms) else 0
    saida = []
    for fim, limite in zip(fins, limites):
        q, ultimo = int(fim * 50), min(int(limite * 50), len(rms))
        ref = rms[max(0, q - 10):q + 1].max(initial=0)
        while q < ultimo and rms[q] > max(piso, 0.25 * ref):
            q += 1
        saida.append(max(fim, min(q / 50, limite)))
    return saida


def sincronizar(voz, palavras, progresso=lambda f: None, sessao=None):
    """As mesmas palavras, cada uma no instante em que e cantada; None se a letra nao combina com a voz.

    Se as palavras ja tem tempo (foram ouvidas), ele serve de prova: um verso que fugiu demais volta para onde estava.
    """
    try:
        ts = tempos(voz, [(p.texto, p.nova_linha) for p in palavras], sessao or redes.processador(ARQUIVO), progresso=progresso)
    except RuntimeError as e:                               # programa atualizado sem a rede nova
        logging.warning("sincronia: %s", e)
        return None
    certeza = [t[2] for t in ts if t]
    logging.info("sincronia: certeza %.3f em %d palavras", np.median(certeza) if certeza else 0, len(certeza))
    if not certeza or np.median(certeza) < CERTEZA:
        return None
    novas = [Palavra(p.texto, t[0], t[1], p.nova_linha) if t else None for p, t in zip(palavras, ts)]
    if any(p.fim > 0 for p in palavras):
        inicio = 0
        for i in range(1, len(palavras) + 1):
            if i == len(palavras) or palavras[i].nova_linha:
                fuga = [abs(a.inicio - b.inicio) for a, b in zip(novas[inicio:i], palavras[inicio:i]) if a]
                if fuga and np.median(fuga) > 1:
                    novas[inicio:i] = [Palavra(p.texto, p.inicio, p.fim, p.nova_linha) for p in palavras[inicio:i]]
                inicio = i
    # Palavras sem nenhuma letra ("...", "2x"): entram coladas na anterior.
    antes = next(n.inicio for n in novas if n)
    for i, n in enumerate(novas):
        if n is None:
            novas[i] = Palavra(palavras[i].texto, antes, antes, palavras[i].nova_linha)
        antes = max(antes, novas[i].fim)
    for a, b in zip(novas, novas[1:]):                      # nunca voltar no tempo
        b.inicio = max(b.inicio, a.inicio)
    fins = _ate_calar(voz, [n.fim for n in novas], [n.inicio for n in novas[1:]] + [voz.shape[1] / SR])
    for n, fim in zip(novas, fins):
        n.fim = max(fim, n.inicio + 0.02)
    return novas
