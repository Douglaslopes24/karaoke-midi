"""Roda com o Python que vem no instalador: processa uma musica de teste e confere os arquivos.

python.exe -I windows_instalado.py <pasta app instalada> <voz.wav> <pasta de saida>
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import numpy as np  # noqa: E402

from karaoke_midi import audio, exportar, projeto  # noqa: E402

voz = audio.carregar(sys.argv[2])
saida = Path(sys.argv[3])
saida.mkdir(parents=True, exist_ok=True)
t = np.arange(voz.shape[1]) / 44100
acordes = [(110, 220, 277.2, 329.6), (146.8, 293.7, 370, 440), (164.8, 329.6, 415.3, 493.9), (110, 220, 277.2, 329.6)]
base = np.zeros_like(t)
for i, notas in enumerate(acordes * (int(t[-1] / 8) + 1)):
    x = t - i * 2
    base += sum(np.sin(2 * np.pi * f * x) * np.exp(-1.5 * np.clip(x, 0, None)) for f in notas) * ((x >= 0) & (x < 2)) * .05
musica = saida / "Canção de teste.wav"
audio.salvar(musica, voz * .6 + base)

ini = time.time()
p = projeto.analisar(str(musica), str(saida), "en", None, lambda f, e: None)
print("duracao", round(t[-1]), "s; analise", round(time.time() - ini), "s; faixas", list(p.faixas))
print(projeto.letra.para_txt(p.palavras))
arquivos = exportar.exportar(p, p.pasta, list(exportar.ITENS))
for a in arquivos:
    print(a.name, a.stat().st_size)
assert len(p.palavras) >= 5, "a letra nao foi reconhecida"
assert all(a.is_dir() or a.stat().st_size > 50 for a in arquivos)
