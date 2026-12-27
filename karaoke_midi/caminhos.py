"""Onde ficam os modelos: junto do programa instalado ou, em desenvolvimento, na pasta do usuario."""
import os
import sys
from pathlib import Path

VERSAO = "2.1"
RAIZ = Path(__file__).resolve().parent.parent


def pasta_modelos() -> Path:
    if fixa := os.environ.get("KARAOKE_MIDI_MODELOS"):
        return Path(fixa)
    return RAIZ / "modelos"


def modelo(nome: str) -> Path:
    p = pasta_modelos() / nome
    if not p.exists():
        raise RuntimeError(f"Falta o arquivo '{nome}' do programa. Instale o Karaokê MIDI novamente.")
    return p


def pasta_padrao() -> Path:
    """Musicas\\Karaoke MIDI, onde os projetos sao guardados."""
    base = Path.home() / "Music"
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                base = Path(os.path.expandvars(winreg.QueryValueEx(k, "My Music")[0]))
        except OSError:
            pass
    return base / "Karaokê MIDI"
