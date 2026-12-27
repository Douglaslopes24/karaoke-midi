"""Organiza a letra em telas de karaoke. Usado pelo player e pelo video."""
from dataclasses import dataclass

from .letra import versos

LINHAS = 4


@dataclass
class Tela:
    inicio: float
    fim: float
    linhas: list            # lista de listas de Palavra


def montar_telas(palavras, antes=2.5, depois=1.2):
    """Agrupa os versos de 4 em 4, abrindo tela nova tambem depois de uma parte instrumental."""
    grupos = []
    for v in versos(palavras):
        if not grupos or len(grupos[-1]) == LINHAS or v[0].inicio - grupos[-1][-1][-1].fim > 6:
            grupos.append([])
        grupos[-1].append(v)
    telas = []
    for g in grupos:
        ini = max(0.0, g[0][0].inicio - antes)
        fim = max(w.fim for w in g[-1]) + depois
        if telas:
            # Troca no meio do silencio entre as telas, sem sobrepor.
            canto = max(w.fim for w in telas[-1].linhas[-1])
            if ini < telas[-1].fim:
                corte = max(canto, min(g[0][0].inicio, canto + (g[0][0].inicio - canto) * 0.35))
                telas[-1].fim = ini = corte
        telas.append(Tela(ini, max(fim, ini), g))
    return telas
