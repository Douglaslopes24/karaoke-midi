"""Audio -> notas musicais.

Instrumentos afinados: rede basic-pitch (Spotify, Apache 2.0) em ONNX.
Bateria: deteccao de ataques em faixas de frequencia (bumbo, caixa, chimbal).
"""
from dataclasses import dataclass

import numpy as np
import onnxruntime as ort
from scipy.signal import find_peaks, resample_poly

from .audio import SR
from .caminhos import modelo

_SR = 22050
_JANELA = 43844          # amostras de entrada da rede
_HOP = 256
_SOBRA = 15              # quadros descartados em cada borda
_PASSO = _JANELA - 2 * _SOBRA * _HOP
_GRAVE = 21              # nota MIDI da primeira coluna

BUMBO, CAIXA, CHIMBAL = 36, 38, 42


@dataclass
class Nota:
    inicio: float
    fim: float
    altura: int
    forca: int


def _ativacoes(audio):
    """Probabilidade de nota e de ataque por quadro, com o tempo exato de cada quadro."""
    mono = resample_poly(audio.mean(axis=0), 1, 2).astype(np.float32)
    ini = _SOBRA * _HOP
    x = np.pad(mono, (ini, _JANELA))
    s = ort.InferenceSession(str(modelo("nmp.onnx")), providers=["CPUExecutionProvider"])
    notas, ataques, tempos = [], [], []
    for p in range(0, len(mono), _PASSO):
        n, a = s.run(["StatefulPartitionedCall:1", "StatefulPartitionedCall:2"],
                     {s.get_inputs()[0].name: x[None, p:p + _JANELA, None]})
        q = np.arange(_SOBRA, n.shape[1] - _SOBRA)
        t = (p - ini + q * _HOP) / _SR
        # As janelas se sobrepoem por uma fracao de quadro: fica so o trecho proprio de cada uma.
        ok = t < (p + _PASSO) / _SR - 1e-6
        notas.append(n[0, q[ok]]); ataques.append(a[0, q[ok]]); tempos.append(t[ok])
    return np.concatenate(notas), np.concatenate(ataques), np.concatenate(tempos)


def transcrever(audio, grave=21, agudo=108, lim_ataque=0.5, lim_nota=0.3,
                min_quadros=9, mono=False):
    prob, ataque, tempo = _ativacoes(audio)
    prob, ataque = prob.copy(), ataque.copy()
    for m in (prob, ataque):
        m[:, :max(0, grave - _GRAVE)] = 0
        m[:, agudo - _GRAVE + 1:] = 0
    # Ataque tambem e inferido de subidas bruscas da nota.
    dif = np.minimum(prob - np.roll(prob, 1, 0), prob - np.roll(prob, 2, 0))
    dif[:2] = 0
    dif = np.maximum(dif, 0)
    if dif.max() > 0:
        ataque = np.maximum(ataque, dif * ataque.max() / dif.max())

    candidatos = []
    for k in range(prob.shape[1]):
        picos, _ = find_peaks(np.pad(ataque[:, k], 1), height=lim_ataque)
        candidatos += [(q - 1, k) for q in picos]
    livre = prob.copy()
    notas = []
    for q, k in sorted(candidatos, reverse=True):
        i, fraco = q + 1, 0
        while i < len(livre) and fraco < 11:
            fraco = fraco + 1 if livre[i, k] < lim_nota else 0
            i += 1
        i -= fraco
        if i - q < min_quadros:
            continue
        amp = float(prob[q:i, k].mean())
        livre[q:i, max(0, k - 1):k + 2] = 0
        notas.append(Nota(float(tempo[q]), float(tempo[min(i, len(tempo) - 1)]),
                          k + _GRAVE, int(np.clip(30 + 110 * amp, 1, 120))))
    notas.sort(key=lambda n: (n.inicio, n.altura))
    return _monofonico(notas) if mono else notas


def _monofonico(notas):
    """Uma nota por vez: ataques simultaneos ficam com a mais forte; as demais se encurtam."""
    saida = []
    for n in notas:
        if saida and n.inicio - saida[-1].inicio < 0.06:
            if n.forca > saida[-1].forca:
                saida[-1] = n
            continue
        if saida and saida[-1].fim > n.inicio:
            saida[-1].fim = n.inicio
        saida.append(n)
    return saida


def transcrever_bateria(audio):
    mono = audio.mean(axis=0)
    n_fft, hop = 1024, 256
    x = np.pad(mono, (n_fft // 2, n_fft))
    q = np.lib.stride_tricks.sliding_window_view(x, n_fft)[::hop]
    freq = np.fft.rfftfreq(n_fft, 1 / SR)
    bandas = {BUMBO: (30, 120), CAIXA: (1200, 5000), CHIMBAL: (7500, 16000)}
    energia = {k: [] for k in bandas}
    for i in range(0, len(q), 4096):
        S = np.abs(np.fft.rfft(q[i:i + 4096] * np.hanning(n_fft), axis=1))
        for k, (a, b) in bandas.items():
            energia[k].append(S[:, (freq >= a) & (freq < b)].mean(axis=1))

    energia = {k: np.concatenate(partes) for k, partes in energia.items()}
    salto = lambda k, i: float(energia[k][i:i + 6].max() - energia[k][max(0, i - 6):i + 1].min())
    picos = {}
    for k, e in energia.items():
        fluxo = np.maximum(e - np.concatenate([np.zeros(3), e[:-3]]), 0)
        ref = np.percentile(fluxo[fluxo > 0], 99) if (fluxo > 0).any() else 0
        if ref <= 0:
            picos[k] = {}
            continue
        fluxo /= ref
        p, _ = find_peaks(fluxo, height=0.22, distance=int(0.07 * SR / hop), prominence=0.15)
        picos[k] = {int(i): float(min(1, fluxo[i])) for i in p}

    # O estalo do bumbo e o chimbal vazam para a faixa da caixa. O que distingue cada um
    # e a proporcao entre as faixas (limiares medidos em gravacoes reais).
    def e_caixa(i):
        medio = salto(CAIXA, i)
        return medio > 0.7 * salto(CHIMBAL, i) and medio > 0.012 * salto(BUMBO, i)

    perto = lambda i, d: any(abs(i - j) <= 4 for j in d)
    picos[CAIXA] = {i: f for i, f in picos[CAIXA].items() if e_caixa(i)}
    picos[CHIMBAL] = {i: f for i, f in picos[CHIMBAL].items()
                      if not perto(i, picos[CAIXA]) and salto(CHIMBAL, i) > 0.002 * salto(BUMBO, i)}
    notas = [Nota(i * hop / SR, i * hop / SR + 0.1, k, int(45 + 75 * f))
             for k, d in picos.items() for i, f in d.items()]
    return sorted(notas, key=lambda n: (n.inicio, n.altura))
