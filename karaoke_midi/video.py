"""Video de karaoke (MP4): letra que se pinta conforme e cantada."""
import tempfile
from pathlib import Path

from . import audio
from .tela import montar_telas

_CABECALHO = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Letra,Arial,{tamanho},&H0027B6FF,&H00F7F1F2,&H00140E12,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1
Style: Titulo,Arial,104,&H00F7F1F2,&H00F7F1F2,&H00140E12,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,5,120,120,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _hms(t):
    c = max(0, round(t * 100))
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


def _limpo(s):
    return s.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def legenda(titulo, palavras, duracao):
    """Texto .ass com o preenchimento (karaoke) palavra por palavra."""
    telas = montar_telas(palavras)
    maior = max((sum(len(w.texto) + 1 for w in l) for t in telas for l in t.linhas), default=20)
    tamanho = min(92, int(1750 / (0.56 * maior)))
    saida = [_CABECALHO.format(tamanho=tamanho)]
    primeira = telas[0].inicio if telas else duracao
    if primeira > 1.5:
        saida.append(f"Dialogue: 0,{_hms(0.3)},{_hms(min(primeira - 0.2, 8))},Titulo,,0,0,0,,"
                     f"{{\\q0\\fad(400,400)}}{_limpo(titulo)}\n")
    for t in telas:
        passo = tamanho * 1.75
        topo = 540 - passo * (len(t.linhas) - 1) / 2
        for i, linha in enumerate(t.linhas):
            cs, texto = 0, ""
            for w in linha:
                ini, fim = round((w.inicio - t.inicio) * 100), round((w.fim - t.inicio) * 100)
                if ini > cs:
                    texto += f"{{\\k{ini - cs}}}"
                    cs = ini
                dur = max(1, fim - cs)
                texto += f"{{\\kf{dur}}}{_limpo(w.texto)} "
                cs += dur
            saida.append(f"Dialogue: 0,{_hms(t.inicio)},{_hms(t.fim)},Letra,,0,0,0,,"
                         f"{{\\pos(960,{topo + i * passo:.0f})\\fad(150,150)}}{texto.rstrip()}\n")
    return "".join(saida)


def criar(destino, som, titulo, palavras, imagem=None):
    duracao = som.shape[1] / audio.SR
    destino = Path(destino).resolve()
    with tempfile.TemporaryDirectory(prefix="karaoke_") as tmp:
        # Caminhos relativos: o filtro "ass" nao lida bem com "C:\\" e acentos.
        Path(tmp, "letra.ass").write_text(legenda(titulo, palavras, duracao), "utf-8")
        audio.salvar(Path(tmp, "som.m4a"), som)
        if imagem:
            fundo = ["-loop", "1", "-framerate", "25", "-i", Path(imagem).resolve()]
            filtro = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,eq=brightness=-0.22,"
        else:
            fundo = ["-f", "lavfi", "-i", "gradients=s=1920x1080:r=25:c0=0x1d1424:c1=0x3a1d33:x0=0:y0=0:x1=1920:y1=1080:speed=0.00001"]
            filtro = ""
        parcial = destino.with_name("." + destino.stem + ".parcial.mp4")
        try:
            audio.ffmpeg([*fundo, "-i", "som.m4a", "-vf", filtro + "ass=letra.ass,format=yuv420p",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-tune", "stillimage",
                          "-c:a", "copy", "-t", f"{duracao:.3f}", "-movflags", "+faststart", parcial], cwd=tmp)
            parcial.replace(destino)
        finally:
            parcial.unlink(missing_ok=True)
