"""Trabalho em segundo plano, com andamento e cancelamento."""
import logging

from PySide6.QtCore import QThread, Signal

from ..projeto import Cancelado


class Tarefa(QThread):
    andamento = Signal(float, str)
    pronto = Signal(object)
    falhou = Signal(str)
    cancelada = Signal()

    def __init__(self, funcao, pai=None):
        """funcao(progresso) -> resultado"""
        super().__init__(pai)
        self._funcao = funcao

    def _progresso(self, fracao, texto):
        if self.isInterruptionRequested():
            raise Cancelado
        self.andamento.emit(float(fracao), texto)

    def run(self):
        try:
            self.pronto.emit(self._funcao(self._progresso))
        except Cancelado:
            self.cancelada.emit()
        except MemoryError:
            logging.exception("memoria")
            self.falhou.emit("Faltou memória. Feche outros programas e tente de novo.")
        except Exception as e:
            logging.exception("tarefa")
            self.falhou.emit(str(e) or type(e).__name__)
