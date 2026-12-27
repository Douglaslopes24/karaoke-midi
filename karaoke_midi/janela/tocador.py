"""Toca as faixas ao vivo, com volume independente para cada uma."""
import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal

from .. import audio, midi, sintetizar
from ..audio import SR


def _int16(x):
    return (np.clip(x.T, -1, 1) * 32767).astype(np.int16)


def preparar_faixas(p, progresso):
    """Carrega as faixas ja no tom e na velocidade escolhidos (int16, para ocupar pouca memoria)."""
    progresso(0, "Carregando as faixas" if not p.semitons and p.velocidade == 1 else "Ajustando tom e velocidade")
    nomes = list(p.faixas)

    def uma(n):
        x = audio.carregar(p.caminho_faixa(n))
        return _int16(audio.tom_e_velocidade(x, p.semitons, p.velocidade, bateria=n == "bateria"))

    saida = {}
    with ThreadPoolExecutor(3) as ex:
        for i, (n, x) in enumerate(zip(nomes, ex.map(uma, nomes))):
            saida[n] = x
            progresso((i + 1) / len(nomes), "Preparando o som")
    return saida


def preparar_midi(p, progresso):
    progresso(0, "Preparando o som do MIDI")
    m = midi.montar(p, p.semitons, p.velocidade)
    return _int16(sintetizar.renderizar(m, p.duracao / p.velocidade))


class Tocador(QObject):
    posicao = Signal(float)          # segundos de som (ja na velocidade escolhida)
    estado = Signal(bool)
    sem_som = Signal(str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.faixas, self.midi, self.usar_midi = {}, None, False
        self.volumes, self._ganhos = {}, {}
        self.quadro, self.tocando, self._saida, self._fim = 0, False, None, False
        self._relogio = QTimer(self, interval=33)
        self._relogio.timeout.connect(self._avisar)

    @property
    def total(self):
        fontes = [self.midi] if self.usar_midi and self.midi is not None else list(self.faixas.values())
        return max((len(x) for x in fontes), default=0)

    @property
    def tempo(self):
        atraso = self._saida.latency if self.tocando and self._saida else 0
        return max(0.0, self.quadro / SR - atraso)

    def misturar(self, n):
        """Proximo bloco de som. Volumes mudam em rampa para nao estalar."""
        q, y = self.quadro, np.zeros((n, 2), np.float32)
        if self.usar_midi:
            fontes = {"midi": self.midi} if self.midi is not None else {}
        else:
            fontes = self.faixas
        for nome, x in fontes.items():
            alvo = 1.0 if self.usar_midi else self.volumes.get(nome, 1.0)
            antes = self._ganhos.get(nome, alvo)
            self._ganhos[nome] = alvo
            if alvo or antes:
                b = x[q:q + n]
                y[:len(b)] += b * np.linspace(antes, alvo, len(b), dtype=np.float32)[:, None]
        self.quadro = q + n
        return np.tanh(y / 32767 * 0.98) if np.abs(y).max(initial=0) > 32000 else y / 32767

    def _chamada(self, saida, n, tempo, estado):
        saida[:] = self.misturar(n)
        if self.quadro >= self.total:
            self._fim = True

    def tocar(self):
        if self.tocando or not self.total:
            return
        if self.quadro >= self.total - SR // 10:
            self.quadro = 0
        try:
            import sounddevice as sd
            self._saida = sd.OutputStream(samplerate=SR, channels=2, dtype="float32", latency="high",
                                          callback=self._chamada)
            self._saida.start()
        except Exception as e:
            logging.exception("saida de som")
            self._fechar()
            self.sem_som.emit(f"Não consegui usar a saída de som do computador. Confira se há fone ou caixa ligada.\n\n{e}")
            return
        self.tocando, self._fim = True, False
        self._relogio.start()
        self.estado.emit(True)

    def _fechar(self):
        if self._saida:
            try:
                self._saida.abort()
                self._saida.close()
            except Exception:
                logging.exception("fechar som")
            self._saida = None

    def pausar(self):
        if self.tocando:
            t = self.tempo
            self._fechar()
            self.tocando = False
            self.quadro = int(t * SR)
            self._relogio.stop()
            self.estado.emit(False)

    def alternar(self):
        self.pausar() if self.tocando else self.tocar()

    def ir(self, segundos):
        self.quadro = int(min(max(0, segundos) * SR, max(0, self.total - 1)))
        self.posicao.emit(self.quadro / SR)

    def _avisar(self):
        self.posicao.emit(self.tempo)
        if self._fim:
            self.pausar()
            self.ir(0)

    def esvaziar(self):
        self.pausar()
        self.faixas, self.midi, self.quadro, self._ganhos = {}, None, 0, {}
