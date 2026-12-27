"""Usado pelo instalador em partes: junta e confere o modelo da letra.

Sai com 0 se deu certo, com o numero da parte se ela estiver faltando ou danificada, ou 9 se nao conseguir gravar.
"""
import hashlib
import json
import sys
from pathlib import Path

origem, destino = Path(sys.argv[1]), Path(sys.argv[2])
partes = json.loads(Path(__file__).with_name("partes.json").read_text("utf-8"))
try:
    saida = open(destino, "wb")
except OSError:
    sys.exit(9)
with saida:
    for numero, (nome, sha) in enumerate(partes, 2):
        h = hashlib.sha256()
        try:
            entrada = open(origem / nome, "rb")
        except OSError:
            sys.exit(numero)
        with entrada:
            while bloco := entrada.read(1 << 22):
                h.update(bloco)
                try:
                    saida.write(bloco)
                except OSError:
                    sys.exit(9)
        if h.hexdigest() != sha:
            sys.exit(numero)
