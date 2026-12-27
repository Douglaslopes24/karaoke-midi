"""Confere o caminho da placa de video com o Python instalado. Sem placa, usa o adaptador por software do Windows.

python.exe -I windows_placa.py <pasta app instalada>
"""
import logging
import os
import sys
import time

os.environ["KARAOKE_MIDI_PLACA"] = sys.argv[2] if len(sys.argv) > 2 else "teste"
sys.path.insert(0, sys.argv[1])
logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
import numpy as np  # noqa: E402
import onnxruntime as ort  # noqa: E402

from karaoke_midi import redes, separar  # noqa: E402

print("onnxruntime", ort.__version__, ort.get_available_providers(), "nucleos", os.cpu_count(), "->", redes.nucleos())
sorte = np.random.default_rng(0)
t = np.arange(44100 * 12) / 44100
x = np.stack([np.sin(2 * np.pi * f * t) * (.3 + .3 * np.sin(5 * t)) for f in (220, 331)]) + sorte.normal(size=(2, len(t))) * .02
x = x.astype(np.float32)
for nome, faz in (("karaoke", lambda: separar.aplicar(separar.KARAOKE, x)), ("vocais", lambda: separar.aplicar(separar.VOCAIS, x)),
                  ("seis", lambda: separar.separar_instrumentos(x)["outros"])):
    saida = {}
    for liga in (True, False):
        redes.usar_placa, redes.usada, ini = liga, False, time.time()
        saida[liga] = faz()
        print(f"{nome}: placa {'pedida' if liga else 'nao'}, usada {redes.usada}, {time.time() - ini:.1f} s", flush=True)
    erro = float(np.sqrt(np.mean((saida[True] - saida[False]) ** 2)) / np.sqrt(np.mean(saida[False] ** 2)))
    print(f"   diferenca {erro:.5f}")
    assert erro < .02, "a placa deu um resultado diferente"
print("ok")
