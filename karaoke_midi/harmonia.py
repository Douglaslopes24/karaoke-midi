"""Andamento, tom e acordes (cifra)."""
import numpy as np
from scipy.signal import resample_poly

from .audio import SR

NOTAS = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_NOMES_PT = ("Dó", "Dó#", "Ré", "Mib", "Mi", "Fá", "Fá#", "Sol", "Láb", "Lá", "Sib", "Si")
_MAIOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MENOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_TIPOS = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "7M": (0, 4, 7, 11)}


def detectar_batidas(audio):
    """Tempo (em segundos) de cada batida, por programacao dinamica (metodo de Ellis, 2007)."""
    mono = resample_poly(audio.mean(axis=0), 1, 2).astype(np.float32)
    if len(mono) < 22050 * 4 or np.abs(mono).max() < 1e-3:
        return np.array([])
    hop, n_fft, fps = 256, 2048, 22050 / 256
    x = np.pad(mono, n_fft // 2)
    q = np.lib.stride_tricks.sliding_window_view(x, n_fft)[::hop]
    f = np.fft.rfftfreq(n_fft, 1 / 22050)
    bordas = np.searchsorted(f, np.geomspace(40, 10000, 41))
    bordas = np.maximum.accumulate(np.maximum(bordas, np.arange(41) + bordas[0]))
    jan, bandas = np.hanning(n_fft), []
    for i in range(0, len(q), 2048):
        S = np.abs(np.fft.rfft(q[i:i + 2048] * jan, axis=1)) ** 2
        bandas.append(np.add.reduceat(S, bordas[:-1], axis=1) / np.diff(bordas))
    L = 10 * np.log10(np.maximum(np.concatenate(bandas), 1e-10))
    L = np.maximum(L, L.max() - 80)
    ataque = np.concatenate([np.zeros(1), np.maximum(np.diff(L, axis=0), 0).mean(axis=1)])
    if ataque.std() < 1e-6:
        return np.array([])
    ataque /= ataque.std()

    # Andamento: autocorrelacao com preferencia suave por valores perto de 120 bpm.
    a = ataque - ataque.mean()
    ac = np.fft.irfft(np.abs(np.fft.rfft(a, 2 * len(a))) ** 2)[:len(a)]
    atrasos = np.arange(int(fps * 60 / 220), int(fps * 60 / 45))
    bpm = 60 * fps / atrasos
    # Uma batida de verdade tambem se repete a cada 2 e 4 batidas (tolerando 1 quadro de folga).
    ac = np.append(ac, np.zeros(max(0, 4 * atrasos[-1] + 6 - len(ac))))
    pico = lambda k: np.max([ac[k * atrasos + d] for d in range(-(k // 2), k // 2 + 1)], axis=0)
    notas_ = (ac[atrasos] + 0.5 * pico(2) + 0.5 * pico(4)) * np.exp(-0.5 * (np.log2(bpm / 115) / 0.7) ** 2)
    k = int(np.argmax(notas_))
    if 0 < k < len(atrasos) - 1:                         # refina entre quadros (parabola)
        e, c, d = notas_[k - 1:k + 2]
        k = k + 0.5 * (e - d) / min(e - 2 * c + d, -1e-9)
    periodo = atrasos[0] + float(k)

    n = np.arange(-round(periodo), round(periodo) + 1)
    local = np.convolve(ataque, np.exp(-0.5 * (n * 32 / periodo) ** 2), "same")
    jan = np.arange(-round(2 * periodo), -round(periodo / 2) + 1)
    custo = -100 * np.log(-jan / periodo) ** 2
    soma, volta = local.copy(), np.full(len(local), -1)
    for i in range(-jan[0], len(local)):
        c = soma[i + jan] + custo
        m = int(np.argmax(c))
        soma[i], volta[i] = local[i] + c[m], i + jan[m]
    i = len(soma) - round(periodo) + int(np.argmax(soma[-round(periodo):]))
    b = []
    while i >= 0:
        b.append(i)
        i = volta[i]
    return np.array(b[::-1]) / fps


def _croma(notas, inicios, fins):
    """Quanto cada nota (do a si) soa em cada trecho."""
    c = np.zeros((len(inicios), 12))
    for n in notas:
        i = max(0, np.searchsorted(fins, n.inicio, "right"))
        while i < len(inicios) and inicios[i] < n.fim:
            c[i, n.altura % 12] += (min(n.fim, fins[i]) - max(n.inicio, inicios[i])) * n.forca / 100
            i += 1
    return c


def detectar_tom(notas):
    """(tonica 0-11, 'maior' | 'menor') pelo perfil de Krumhansl; None sem notas."""
    if not notas:
        return None
    c = _croma(notas, np.array([0.0]), np.array([1e9]))[0]
    if c.std() == 0:
        return None
    pontos = [(np.corrcoef(np.roll(p, t), c)[0, 1], t, m)
              for t in range(12) for p, m in ((_MAIOR, "maior"), (_MENOR, "menor"))]
    _, t, m = max(pontos)
    return t, m


def nome_tom(tom, semitons=0):
    if not tom:
        return "?"
    t = (tom[0] + semitons) % 12
    return f"{_NOMES_PT[t]} {tom[1]} ({NOTAS[t]}{'m' if tom[1] == 'menor' else ''})"


def detectar_acordes(harmonia, baixo, batidas, duracao):
    """Lista de (tempo, tonica, tipo), so onde o acorde muda."""
    if len(batidas) < 4 or not harmonia:
        return []
    b = np.concatenate([[0.0], [t for t in batidas if 0.05 < t < duracao]])
    fins = np.append(b[1:], duracao)
    c = _croma(harmonia, b, fins)
    g = _croma(baixo, b, fins)
    volume = c.sum(axis=1) + g.sum(axis=1)
    norma = lambda m: m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    acordes = [(t, tipo) for tipo in _TIPOS for t in range(12)]
    molde = np.zeros((len(acordes), 12))
    for i, (t, tipo) in enumerate(acordes):
        molde[i, [(t + x) % 12 for x in _TIPOS[tipo]]] = 1
    afinidade = norma(np.sqrt(c + 0.5 * g)) @ norma(molde).T
    afinidade += 0.25 * norma(np.sqrt(g))[:, [t for t, _ in acordes]]          # o baixo indica a tonica
    afinidade -= np.array([0.0 if len(_TIPOS[tipo]) == 3 else 0.06 for _, tipo in acordes])
    afinidade[volume < 0.02] = 0
    # Viterbi: so troca de acorde quando compensa.
    troca, melhor, volta = 0.28, afinidade[0], []
    for linha in afinidade[1:]:
        m = int(np.argmax(melhor))
        fica = melhor >= melhor[m] - troca
        volta.append(np.where(fica, np.arange(len(acordes)), m))
        melhor = np.where(fica, melhor, melhor[m] - troca) + linha
    k, seq = int(np.argmax(melhor)), []
    for v in reversed(volta):
        seq.append(k)
        k = int(v[k])
    seq = [k, *reversed(seq)]
    saida = []
    for i, k in enumerate(seq):
        if volume[i] >= 0.02 and (not saida or saida[-1][1:] != acordes[k]):
            saida.append((float(b[i]), *acordes[k]))
    return saida


def nome_acorde(tonica, tipo, semitons=0):
    return NOTAS[(tonica + semitons) % 12] + tipo
