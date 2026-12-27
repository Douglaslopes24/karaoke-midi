"""Melodia da voz para karaokes que dao nota: junta as notas cantadas com as silabas da letra."""
import re
from dataclasses import dataclass

from .notas import Nota

_CURTA = 0.07                      # notas menores que isso sao so passagem
_DIVIDE = {"pt", "es", "it"}       # linguas em que a divisao por vogais funciona
_VOGAIS = "aeiouáéíóúâêôãõàüAEIOUÁÉÍÓÚÂÊÔÃÕÀÜ"
_JUNTAS = re.compile(r"(?i)([bcdfgptv][lr]|[cln]h|[qg]w)$")


@dataclass
class Silaba:
    texto: str                     # "" prolonga a silaba anterior em outra nota
    inicio: float
    fim: float
    altura: int | None             # None: nao deu para ouvir a nota
    palavra: bool = False          # comeca uma palavra
    nova_linha: bool = False


def silabas(palavra):
    """Divisao simples: consoante antes de vogal vai com ela; 'í' e 'ú' depois de vogal se separam."""
    # O "u" de "que" e "gui" conta como consoante.
    x = re.sub(rf"(?i)(?<=[qg])u(?=[{_VOGAIS}])", "w", palavra)
    nucleos = [m.start() for m in re.finditer(rf"[{_VOGAIS}]", x)
               if m.start() == 0 or x[m.start() - 1] not in _VOGAIS or x[m.start()] in "íúÍÚ"]
    cortes = [0]
    for a, b in zip(nucleos, nucleos[1:]):
        if x[b - 1] in _VOGAIS:
            cortes.append(b)
        else:
            cortes.append(b - 2 if x[b - 2] not in _VOGAIS and _JUNTAS.search(x[:b]) else b - 1)
    return [palavra[a:b] for a, b in zip(cortes, cortes[1:] + [len(palavra)])]


def montar(palavras, notas, idioma="pt"):
    """[Silaba] em ordem, uma nota por vez. A silaba comeca quando a nota comeca de verdade."""
    notas = sorted(notas, key=lambda n: n.inicio)
    saida, k, linha = [], 0, False
    for i, w in enumerate(palavras):
        linha |= w.nova_linha
        ini = max(w.inicio, saida[-1].fim if saida else 0)
        lim = palavras[i + 1].inicio if i + 1 < len(palavras) else w.fim + 0.5
        lim = max(ini, min(lim, w.fim + 1.5))
        while k < len(notas) and notas[k].fim <= ini:
            k += 1
        partes = []
        for n in notas[k:]:
            if n.inicio >= lim:
                break
            a, b = max(n.inicio, ini), min(n.fim, lim)
            if b - a < _CURTA:
                continue
            if partes and partes[-1].altura == n.altura and a - partes[-1].fim < 0.05:
                partes[-1].fim = b
            else:
                partes.append(Nota(a, b, n.altura, n.forca))
        if not partes:
            saida.append(Silaba(w.texto, ini, max(ini + 0.05, min(w.fim, lim)), None, True, linha))
            linha = False
            continue
        pedacos = silabas(w.texto) if (idioma or "pt") in _DIVIDE else [w.texto]
        q = min(len(partes), len(pedacos))
        # Mais silabas que notas: as primeiras notas levam uma cada, a ultima leva o resto.
        textos = pedacos[:q - 1] + ["".join(pedacos[q - 1:])] + [""] * (len(partes) - q)
        for j, (n, t) in enumerate(zip(partes, textos)):
            saida.append(Silaba(t, n.inicio, n.fim, n.altura, j == 0, linha and j == 0))
        linha = False
    return saida


def do_projeto(p):
    """Silabas com melodia do projeto, ou [] se nao ha letra ou notas suficientes para pontuar."""
    s = montar(p.palavras, p.notas.get("voz", []), p.idioma)
    return s if sum(x.altura is not None for x in s) >= 12 else []


def ultrastar(p, arquivo_audio):
    """Texto no formato UltraStar, ja no tom e na velocidade do projeto."""
    grade = 0.02                                          # segundos por passo (BPM 750, contado em quartos)
    sil = do_projeto(p)
    t0 = sil[0].inicio / p.velocidade
    passo = lambda t: round((t / p.velocidade - t0) / grade)
    artista, sep, titulo = p.titulo.partition(" - ")
    linhas = [f"#TITLE:{titulo if sep else p.titulo}", f"#ARTIST:{artista if sep else ''}"]
    if p.idioma in _LINGUAS:
        linhas.append(f"#LANGUAGE:{_LINGUAS[p.idioma]}")
    linhas += [f"#MP3:{arquivo_audio}", "#BPM:750", f"#GAP:{round(t0 * 1000)}"]
    livre = 0
    for i, s in enumerate(sil):
        ini = max(livre, passo(s.inicio))
        fim = max(ini + 1, passo(s.fim))
        if s.nova_linha and i:
            linhas.append(f"- {livre}")
        texto = (s.texto or "~").replace("\n", " ")
        if s.palavra and not s.nova_linha and i:
            texto = " " + texto
        # "F": aparece na tela mas nao vale pontos, porque a nota nao foi ouvida.
        linhas.append(f": {ini} {fim - ini} {s.altura + p.semitons - 60} {texto}" if s.altura is not None
                      else f"F {ini} {fim - ini} 0 {texto}")
        livre = fim
    return "\n".join(linhas + ["E", ""])


_LINGUAS = {"pt": "Portuguese", "en": "English", "es": "Spanish", "fr": "French", "it": "Italian", "de": "German"}
