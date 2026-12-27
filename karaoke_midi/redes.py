"""Onde as redes rodam: na placa de video (DirectX 12: NVIDIA, AMD ou Intel) ou no processador.

A placa so e usada depois de provar, no primeiro bloco de cada musica, que da o mesmo resultado que o processador e
que nao e muito mais lenta. Qualquer falha no caminho volta para o processador sem perder o trabalho feito.
"""
import logging
import os
import time

import numpy as np
import onnxruntime as ort

from .caminhos import modelo

PLACA = "DmlExecutionProvider"
usar_placa = os.environ.get("KARAOKE_MIDI_PLACA", "1") != "0"
usada = False                               # em algum momento
agora = False                               # a rede em uso esta na placa: a tela mostra isso


def nucleos():
    """Deixa folga para o resto do computador; alem disso, nucleos virtuais quase nao ajudam estas redes."""
    n = os.cpu_count() or 2
    return max(1, n - 1 if n <= 4 else round(n * 0.6))


def processador(nome):
    op = ort.SessionOptions()
    op.intra_op_num_threads = nucleos()
    op.enable_cpu_mem_arena = False         # ligada, o pico passa de 5 GB para ganhar 10% de tempo
    op.add_session_config_entry("session.intra_op.allow_spinning", "0")     # nao gasta nucleo so esperando
    return ort.InferenceSession(str(modelo(nome)), op, providers=["CPUExecutionProvider"])


def _na_placa(nome):
    op = ort.SessionOptions()
    op.enable_mem_pattern = False           # exigencia do DirectML
    op.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    # "teste": aceita o adaptador por software, para conferir o caminho em maquinas sem placa.
    qual = ({"device_id": "0"} if os.environ.get("KARAOKE_MIDI_PLACA") == "teste"
            else {"performance_preference": "high_performance", "device_filter": "gpu"})
    s = ort.InferenceSession(str(modelo(nome)), op, providers=[(PLACA, qual), "CPUExecutionProvider"])
    if PLACA not in s.get_providers():
        raise RuntimeError("placa indisponivel")
    return s


class Rede:
    """Como uma InferenceSession, so com o `run`."""

    def __init__(self, nome):
        global agora
        agora = False
        self.nome, self._cpu, self._gpu, self._provada = nome, None, None, False
        if usar_placa and PLACA in ort.get_available_providers():
            try:
                self._gpu = _na_placa(nome)
            except Exception as e:
                logging.warning("%s: sem placa de video (%s)", nome, str(e).splitlines()[0][:200])

    def _processador(self):
        self._cpu = self._cpu or processador(self.nome)
        return self._cpu

    def entradas(self):
        return (self._gpu or self._processador()).get_inputs()

    def _provar(self, dados):
        global usada, agora
        self._provada = True
        self._gpu.run(None, dados)                      # a primeira vez inclui a compilacao
        t0 = time.perf_counter()
        a = self._gpu.run(None, dados)
        t1 = time.perf_counter()
        b = self._processador().run(None, dados)
        t2 = time.perf_counter()
        self._cpu = None                                # libera a memoria
        erro = max(float(np.sqrt(np.mean((x - y) ** 2)) / (np.sqrt(np.mean(y ** 2)) + 1e-5)) for x, y in zip(a, b))
        logging.info("%s: placa %.2f s, processador %.2f s, diferenca %.4f", self.nome, t1 - t0, t2 - t1, erro)
        if not erro < 0.02 or t1 - t0 > 2 * (t2 - t1):
            self._gpu = None
        else:
            usada = agora = True
        return b

    def run(self, saidas, dados):
        global agora
        if self._gpu:
            try:
                return self._gpu.run(saidas, dados) if self._provada else self._provar(dados)
            except Exception as e:                      # falta de memoria na placa, driver reiniciado...
                logging.warning("%s: a placa falhou, seguindo no processador (%s)", self.nome, str(e)[:300])
                self._gpu, agora = None, False
        return self._processador().run(saidas, dados)
