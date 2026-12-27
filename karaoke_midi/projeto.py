"""Projeto: tudo que foi descoberto de uma musica, salvo na pasta dela para reabrir na hora."""
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from . import audio, harmonia, letra, notas, separar
from .letra import Palavra
from .notas import Nota

INSTRUMENTOS = {
    "Piano": 0, "Piano elétrico": 4, "Órgão": 16, "Sanfona": 21, "Gaita": 22, "Violão nylon": 24,
    "Violão aço": 25, "Guitarra limpa": 27, "Guitarra com distorção": 30, "Baixo elétrico": 33,
    "Baixo acústico": 32, "Baixo sintetizado": 38, "Violino": 40, "Cordas": 48, "Coro (aah)": 52,
    "Coro (ooh)": 53, "Trompete": 56, "Metais": 61, "Sax": 65, "Flauta": 73, "Sintetizador": 81, "Pad": 89}
_PADRAO = {"violao": "Violão aço", "piano": "Piano", "outros": "Cordas", "baixo": "Baixo elétrico",
           "backing": "Coro (aah)", "voz": "Flauta", "bateria": "Bateria"}


class Cancelado(Exception):
    pass


@dataclass
class Faixa:
    volume: float = 1.0           # no audio
    muda: bool = False
    no_midi: bool = True
    instrumento: str = "Piano"
    volume_midi: int = 95


@dataclass
class Projeto:
    titulo: str
    pasta: Path
    duracao: float = 0
    idioma: str | None = "pt"
    batidas: list = field(default_factory=list)
    bpm: float = 0
    tom: tuple | None = None
    notas: dict = field(default_factory=dict)            # faixa -> [Nota]
    acordes: list = field(default_factory=list)
    ouvidas: list = field(default_factory=list)          # o que o reconhecedor entendeu
    palavras: list = field(default_factory=list)         # a letra em uso
    faixas: dict = field(default_factory=dict)           # faixa -> Faixa
    semitons: int = 0
    velocidade: float = 1.0

    @property
    def arquivo(self):
        return self.pasta / "projeto.json"

    def salvar(self):
        d = asdict(self)
        del d["pasta"]
        d["formato"] = 2
        temporario = self.arquivo.with_suffix(".novo")
        temporario.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
        temporario.replace(self.arquivo)

    @classmethod
    def abrir(cls, pasta):
        pasta = Path(pasta)
        try:
            d = json.loads((pasta / "projeto.json").read_text("utf-8"))
            d.pop("formato")
            d["notas"] = {k: [Nota(**n) for n in v] for k, v in d["notas"].items()}
            d["faixas"] = {k: Faixa(**v) for k, v in d["faixas"].items()}
            for k in ("ouvidas", "palavras"):
                d[k] = [Palavra(**p) for p in d[k]]
            d["acordes"] = [tuple(a) for a in d["acordes"]]
            d["tom"] = tuple(d["tom"]) if d["tom"] else None
            p = cls(pasta=pasta, **d)
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise ValueError(f"Não consegui abrir o projeto em {pasta}.") from e
        if not all(p.caminho_faixa(n).exists() for n in p.faixas):
            raise ValueError(f"Faltam as faixas de áudio do projeto em {pasta}.")
        return p

    def caminho_faixa(self, nome):
        return self.pasta / "faixas" / f"{nome}.flac"

    def carregar_faixas(self):
        with ThreadPoolExecutor(4) as ex:
            return dict(zip(self.faixas, ex.map(lambda n: audio.carregar(self.caminho_faixa(n)), self.faixas)))

    def usar_letra(self, texto):
        """Troca a letra pela oficial (.txt ou .lrc), encaixada nos tempos do que foi cantado."""
        if letra.e_lrc(texto):
            self.palavras = letra.ler_lrc(texto)
        else:
            self.palavras = letra.alinhar(self.ouvidas, texto)


def nome_de_pasta(titulo):
    """Nome aceito pelo Windows, curto para o caminho inteiro nao passar de 260 letras."""
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", titulo).strip(" .")[:80].strip(" .") or "musica"
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", t.split(".")[0]):
        t = "_" + t
    return t


def _tem_som(faixa, mix):
    """Ignora faixas que so tem vazamento (ex.: bateria numa musica so de violao)."""
    def nivel(x):
        n = audio.SR
        b = x.mean(axis=0)[:x.shape[1] // n * n].reshape(-1, n)
        return float(np.percentile(np.sqrt((b ** 2).mean(axis=1)), 90))     # vale para quem toca so um trecho
    return nivel(faixa) > max(1e-4, 0.05 * nivel(mix))


def analisar(musica, destino, idioma="pt", texto_letra=None, progresso=lambda f, t: None) -> Projeto:
    """Faz todo o trabalho pesado e devolve o projeto salvo em destino/<titulo>.

    `progresso(fracao, texto)` pode levantar Cancelado para interromper.
    """
    musica = Path(musica)
    progresso(0, "Abrindo a música")
    mix = audio.carregar(musica)
    if mix.shape[1] < 3 * audio.SR:
        raise ValueError("O áudio tem menos de 3 segundos.")
    if np.abs(mix).max() < 1e-3:
        raise ValueError("Esse arquivo está em silêncio.")
    destino = Path(destino)
    # Trabalha numa pasta provisoria: se o computador desligar no meio, nao sobra projeto pela metade.
    provisoria = destino / ".em andamento"
    shutil.rmtree(provisoria, ignore_errors=True)
    (provisoria / "faixas").mkdir(parents=True)
    try:
        p = _analisar(Projeto(musica.stem, provisoria, mix.shape[1] / audio.SR, idioma), mix, texto_letra, progresso)
        p.salvar()
        nome, i = nome_de_pasta(musica.stem), 1
        while (pasta := destino / (nome if i == 1 else f"{nome} ({i})")).exists():
            i += 1
        provisoria.rename(pasta)
        p.pasta = pasta
    except BaseException:
        shutil.rmtree(provisoria, ignore_errors=True)
        raise
    progresso(1, "Pronto!")
    return p


def _analisar(p, mix, texto_letra, progresso):
    f = separar.separar(mix, lambda x, t: progresso(0.02 + 0.62 * x, t))
    presentes = [n for n in separar.FAIXAS if _tem_som(f[n], mix)] or ["outros"]
    if "outros" not in presentes:                        # para a soma continuar igual a musica
        presentes.append("outros")
    sobra = sum(f[n] for n in separar.FAIXAS if n not in presentes)
    f["outros"] = f["outros"] + sobra
    del sobra
    p.faixas = {n: Faixa(instrumento=_PADRAO[n], volume=0.0 if n == "voz" else 1.0, no_midi=n != "voz",
                         volume_midi={"baixo": 105, "bateria": 100, "backing": 80, "outros": 80}.get(n, 95))
                for n in presentes}
    progresso(0.65, "Guardando as faixas")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda n: audio.salvar(p.caminho_faixa(n), f[n]), presentes))

    progresso(0.67, "Escrevendo as notas dos instrumentos")
    regioes = {"violao": (38, 90), "piano": (28, 100), "outros": (36, 98), "backing": (43, 86)}
    for i, n in enumerate(presentes):
        progresso(0.67 + 0.08 * i / len(presentes), f"Escrevendo as notas: {separar.NOMES[n]}")
        if n == "bateria":
            p.notas[n] = notas.transcrever_bateria(f[n])
        elif n == "baixo":
            p.notas[n] = notas.transcrever(f[n], 26, 62, mono=True)
        elif n == "voz":
            p.notas[n] = notas.transcrever(f[n], 38, 86, mono=True)
        else:
            p.notas[n] = notas.transcrever(f[n], *regioes[n])

    progresso(0.75, "Descobrindo andamento, tom e acordes")
    p.batidas = [float(b) for b in harmonia.detectar_batidas(mix - f["voz"])]
    f = {"voz": f["voz"]}                                # o reconhecedor precisa de memoria
    p.bpm = round(60 / float(np.median(np.diff(p.batidas))), 1) if len(p.batidas) > 2 else 0
    acompanhamento = [n for k in ("violao", "piano", "outros", "backing") for n in p.notas.get(k, [])]
    p.tom = harmonia.detectar_tom(acompanhamento + p.notas.get("baixo", []))
    p.acordes = harmonia.detectar_acordes(acompanhamento, p.notas.get("baixo", []), p.batidas, p.duracao)

    if "voz" in presentes:
        progresso(0.77, "Ouvindo a letra")
        p.ouvidas = letra.reconhecer(f["voz"], p.idioma, lambda x: progresso(0.77 + 0.22 * x, "Ouvindo a letra"))
        p.palavras = p.ouvidas
    if texto_letra and texto_letra.strip() and (p.ouvidas or letra.e_lrc(texto_letra)):
        p.usar_letra(texto_letra)
    return p
