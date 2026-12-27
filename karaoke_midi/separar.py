"""Separacao das faixas.

musica -> voz do cantor + playback          (UVR MDX-Net Karaoke)
playback -> backing vocals + instrumental   (UVR MDX-Net Voc FT)
instrumental -> bateria, baixo, violao/guitarra, piano, outros   (HTDemucs 6s, Meta)

A soma das faixas e sempre igual a musica original.
"""
import os
from dataclasses import dataclass

import numpy as np
import onnxruntime as ort
from scipy.fft import irfft, rfft

from .caminhos import modelo as arquivo_modelo

HOP = 1024
NOMES = {"voz": "Voz do cantor", "backing": "Backing vocals", "bateria": "Bateria", "baixo": "Baixo",
         "violao": "Violão / Guitarra", "piano": "Piano / Teclado", "outros": "Outros instrumentos"}
FAIXAS = tuple(NOMES)


@dataclass(frozen=True)
class Modelo:
    arquivo: str
    n_fft: int
    dim_f: int
    dim_t: int
    ganho: float


# Parametros publicados em TRvlvr/application_data (mdx_model_data).
KARAOKE = Modelo("UVR_MDXNET_KARA_2.onnx", 5120, 2048, 256, 1.065)   # saida: playback com backing
VOCAIS = Modelo("UVR-MDX-NET-Voc_FT.onnx", 7680, 3072, 256, 1.021)   # saida: todas as vozes
SEIS = "htdemucs_6s.onnx"
_ORDEM_SEIS = ("bateria", "baixo", "outros", "vocais", "violao", "piano")
_BLOCO_SEIS = 343980


def _sessao(nome):
    op = ort.SessionOptions()
    op.intra_op_num_threads = max(1, (os.cpu_count() or 2) - (1 if (os.cpu_count() or 2) > 4 else 0))
    op.enable_cpu_mem_arena = False         # ligada, o pico passa de 5 GB para ganhar 10% de tempo
    return ort.InferenceSession(str(arquivo_modelo(nome)), op, providers=["CPUExecutionProvider"])


def _janela(n):
    return (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n)).astype(np.float32)


def stft(x, n_fft):
    """x [canais, n] -> complexo [canais, freq, quadros], centralizado."""
    x = np.pad(x, ((0, 0), (n_fft // 2, n_fft // 2)), mode="reflect")
    q = np.lib.stride_tricks.sliding_window_view(x, n_fft, axis=1)[:, ::HOP]
    return rfft(q * _janela(n_fft), axis=-1).transpose(0, 2, 1)


def istft(X, n_fft, n):
    jan = _janela(n_fft)
    quadros = irfft(X.transpose(0, 2, 1), n_fft, axis=-1) * jan
    total = n_fft + HOP * (quadros.shape[1] - 1)
    y, peso = np.zeros((X.shape[0], total), np.float32), np.zeros(total, np.float32)
    for i in range(quadros.shape[1]):
        y[:, i * HOP:i * HOP + n_fft] += quadros[:, i]
        peso[i * HOP:i * HOP + n_fft] += jan ** 2
    ini = n_fft // 2
    return (y / np.maximum(peso, 1e-8))[:, ini:ini + n]


def _em_blocos(audio, bloco, margem, rede, saidas, progresso):
    """Aplica `rede` (bloco -> [saidas, bloco]) em blocos sobrepostos, emendados com crossfade."""
    util = bloco - 2 * margem               # as bordas do bloco sao pouco confiaveis
    passo = util * 3 // 4
    fade = util - passo
    rampa = np.linspace(0, 1, fade + 2, dtype=np.float32)[1:-1]
    peso = np.ones(util, np.float32)
    peso[:fade], peso[-fade:] = rampa, rampa[::-1]
    n = audio.shape[1]
    inicios = range(0, n + fade, passo)
    x = np.pad(audio, ((0, 0), (margem + fade, bloco + util)))
    y, soma = np.zeros((saidas, n + fade + 2 * util), np.float32), np.zeros(n + fade + 2 * util, np.float32)
    for k, p in enumerate(inicios):
        y[:, p:p + util] += rede(x[:, p:p + bloco])[:, margem:margem + util] * peso
        soma[p:p + util] += peso
        progresso((k + 1) / len(inicios))
    y /= np.maximum(soma, 1e-6)             # sem copias: sao centenas de MB
    return y[:, fade:fade + n]


def aplicar(m: Modelo, audio, progresso=lambda f: None):
    sessao = _sessao(m.arquivo)
    entrada = sessao.get_inputs()[0].name

    def rede(x):
        X = stft(x, m.n_fft)
        ent = np.stack([X[0].real, X[0].imag, X[1].real, X[1].imag])[None, :, :m.dim_f].astype(np.float32)
        ent[:, :, :3] = 0
        s = sessao.run(None, {entrada: ent})[0][0]
        Y = np.zeros_like(X)
        Y[0, :m.dim_f] = s[0] + 1j * s[1]
        Y[1, :m.dim_f] = s[2] + 1j * s[3]
        return istft(Y, m.n_fft, x.shape[1])

    y = _em_blocos(audio, HOP * (m.dim_t - 1), m.n_fft // 2, rede, 2, progresso)
    y *= np.float32(m.ganho)
    return y


def separar_instrumentos(audio, progresso=lambda f: None):
    """HTDemucs de 6 faixas; a rede recebe a onda e o espectro prontos (a FFT fica fora do ONNX)."""
    sessao = _sessao(SEIS)
    n, n_fft, borda = _BLOCO_SEIS, 4096, HOP // 2 * 3
    quadros = -(-n // HOP)
    escala = np.float32(np.sqrt(n_fft))
    media, desvio = float(audio.mean()), float(audio.mean(axis=0).std()) + 1e-8

    def rede(x):
        z = np.pad(x, ((0, 0), (borda, borda + quadros * HOP - n)), mode="reflect")
        z = stft(z, n_fft)[:, :-1, 2:2 + quadros] / escala
        mag = np.stack([z[0].real, z[0].imag, z[1].real, z[1].imag])[None].astype(np.float32)
        esp, onda = sessao.run(None, {"mix": x[None].astype(np.float32), "mag": mag})
        e = esp[0].reshape(12, 2, *esp.shape[-2:])
        e = np.pad((e[:, 0] + 1j * e[:, 1]) * escala, ((0, 0), (0, 1), (2, 2)))
        return istft(e, n_fft, borda + n)[:, borda:] + onda[0].reshape(12, n)

    y = _em_blocos((audio - media) / desvio, n, 0, rede, 12, progresso)
    y *= np.float32(desvio)
    return {nome: y[2 * i:2 * i + 2] for i, nome in enumerate(_ORDEM_SEIS)}


def separar(mix, progresso=lambda f, t: None):
    """Devolve um dicionario com as FAIXAS, todas [2, amostras]."""
    playback = aplicar(KARAOKE, mix, lambda f: progresso(0.3 * f, "Tirando a voz do cantor"))
    backing = aplicar(VOCAIS, playback, lambda f: progresso(0.3 + 0.4 * f, "Isolando os backing vocals"))
    instrumental = playback - backing
    s = separar_instrumentos(instrumental, lambda f: progresso(0.7 + 0.3 * f, "Separando os instrumentos"))
    s = {n: s[n] for n in ("bateria", "baixo", "violao", "piano")}
    return {"voz": mix - playback, "backing": backing, **s, "outros": instrumental - sum(s.values())}
