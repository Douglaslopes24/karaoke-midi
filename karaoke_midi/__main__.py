"""Uso por linha de comando: python -m karaoke_midi musica.mp3"""
import argparse
import sys
from pathlib import Path

from .caminhos import pasta_padrao
from .exportar import ITENS, PADRAO, exportar
from .letra import ler_texto
from .projeto import analisar


def main():
    p = argparse.ArgumentParser(prog="karaoke_midi", description=__doc__)
    p.add_argument("musicas", nargs="+")
    p.add_argument("--saida", default=pasta_padrao(), help="pasta de destino")
    p.add_argument("--letra", help="arquivo .txt ou .lrc com a letra certa")
    p.add_argument("--idioma", default="pt", help="pt, en, es... ou auto")
    p.add_argument("--exportar", nargs="+", default=PADRAO, choices=list(ITENS), metavar="ITEM",
                   help=", ".join(ITENS))
    a = p.parse_args()
    if a.letra and len(a.musicas) > 1:
        p.error("--letra serve para uma música por vez")
    falhas = 0
    andamento = lambda f, t: print(f"\r{f:4.0%} {t:<70}", end="", flush=True)
    for m in a.musicas:
        print(m)
        try:
            projeto = analisar(m, a.saida, None if a.idioma == "auto" else a.idioma,
                               ler_texto(a.letra) if a.letra else None, andamento)
            print()
            exportar(projeto, projeto.pasta, a.exportar, progresso=andamento)
            print(f"\n-> {projeto.pasta}")
        except (ValueError, RuntimeError, OSError) as e:
            falhas += 1
            print(f"\nERRO: {e}", file=sys.stderr)
    return bool(falhas)


if __name__ == "__main__":
    sys.exit(main())
