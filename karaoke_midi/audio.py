"""Leitura, gravacao e transformacao de audio, tudo pelo ffmpeg embutido."""
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np

SR = 44100
# No Windows, evita abrir uma janela preta a cada chamada do ffmpeg.
_FLAGS = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
_CRU = ["-f", "f32le", "-ac", "2", "-ar", str(SR)]


def ffmpeg(args, entrada=None, cwd=None) -> bytes:
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", *map(str, args)]
    extra = {"input": entrada} if entrada is not None else {"stdin": subprocess.DEVNULL}
    r = subprocess.run(cmd, capture_output=True, cwd=cwd, **extra, **_FLAGS)
    if r.returncode:
        raise RuntimeError("Falha no ffmpeg: " + r.stderr.decode("utf-8", "replace").strip()[-400:])
    return r.stdout


def _bytes(audio):
    return np.ascontiguousarray(audio.T, "<f4").tobytes()


def _matriz(dados):
    return np.frombuffer(dados, "<f4").reshape(-1, 2).T.copy()


def carregar(caminho) -> np.ndarray:
    """Devolve o audio como float32 [2, amostras] a 44,1 kHz."""
    try:
        dados = ffmpeg(["-i", Path(caminho).resolve(), "-vn", *_CRU, "-"])
    except RuntimeError:
        dados = b""
    if not dados:
        raise ValueError(f"Não consegui ler o áudio de {Path(caminho).name}. "
                         "O arquivo pode estar corrompido, protegido ou não ter som.")
    return _matriz(dados)


def salvar(caminho, audio: np.ndarray) -> None:
    """O formato vem da extensao: .mp3, .wav, .flac, .m4a."""
    caminho = Path(caminho)
    opcoes = {".mp3": ["-b:a", "320k"], ".wav": ["-c:a", "pcm_s16le"], ".m4a": ["-b:a", "256k"],
              ".flac": ["-c:a", "flac", "-compression_level", "3"]}[caminho.suffix.lower()]
    ffmpeg([*_CRU, "-i", "-", *opcoes, caminho.resolve()], _bytes(sem_estourar(audio)))


def sem_estourar(audio):
    pico = float(np.abs(audio).max(initial=0))
    return audio * (0.99 / pico) if pico > 0.99 else audio


def tom_e_velocidade(audio, semitons=0, velocidade=1.0, bateria=False):
    """Muda o tom e/ou o andamento sem um afetar o outro (Rubber Band).

    O modo padrao do filtro ("crisp") desafina notas longas em ate 1/4 de tom ou mais; "smooth" com
    janela longa e exato. Na bateria vale o contrario: importa o ataque, e o tom nao muda.
    """
    if bateria:
        semitons = 0
    if not semitons and velocidade == 1:
        return audio
    f = f"rubberband=pitch={2 ** (semitons / 12):.6f}:tempo={velocidade:.6f}:channels=together"
    f += "" if bateria else ":pitchq=quality:transients=smooth:window=long"
    saida = _matriz(ffmpeg([*_CRU, "-i", "-", "-af", f, *_CRU, "-"], _bytes(audio)))
    n = round(audio.shape[1] / velocidade)              # todas as faixas com o mesmo comprimento
    return np.pad(saida, ((0, 0), (0, max(0, n - saida.shape[1]))))[:, :n]
