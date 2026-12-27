"""Monta o pacote Windows e o instalador, a partir de Linux.

montar.py --python <python-build-standalone 3.12 win64> --rodas <pasta com os .whl win_amd64>
          --modelos <pasta> --trabalho <pasta vazia> --saida Instalar.exe

As rodas vem de: pip download --platform win_amd64 --python-version 312 --only-binary :all: -r requirements.txt
Precisa de: nsis, gcc-mingw-w64-x86-64, python3.12
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
FORA_DO_PYTHON = ["include", "libs", "tcl", "Scripts", "BUILD", "Lib/idlelib", "Lib/tkinter", "Lib/ensurepip",
                  "Lib/turtledemo", "Lib/lib2to3", "Lib/test", "Lib/site-packages/pip"]
RODAS_FORA = re.compile(r"(?i)hf_xet|pyaudio|msvc_runtime")
QT = re.compile(r"(?i)^(Qt6?(Core|Gui|Widgets|Svg)\.(dll|pyd)|pyside6\.abi3\.dll|msvcp.*|vcruntime.*|concrt.*|__init__\.py|_config\.py|_git.*\.py)$")
QT_PASTAS = {"plugins", "translations", "support"}
QT_PLUGINS = {"platforms": {"qwindows.dll"}, "styles": None, "iconengines": None,
              "imageformats": {"qico.dll", "qjpeg.dll", "qsvg.dll", "qwebp.dll"}}


def main():
    a = argparse.ArgumentParser()
    for x in ("python", "rodas", "modelos", "trabalho", "saida"):
        a.add_argument("--" + x, type=Path, required=True)
    a.add_argument("--partes", action="store_true", help="modelo da letra em 2 arquivos separados (cada arquivo < 400 MB)")
    a = a.parse_args()
    a.trabalho = a.trabalho.resolve()
    pac = a.trabalho / "pacote"
    assert not pac.exists(), f"{pac} ja existe"
    py, app = pac / "python", pac / "app"
    shutil.copytree(a.python, py, ignore_dangling_symlinks=True)
    for f in FORA_DO_PYTHON:
        shutil.rmtree(py / f, ignore_errors=True)
    for f in list(py.rglob("*.pdb")) + list(py.glob("DLLs/_tkinter*")) + list(py.glob("DLLs/t*8*.dll")) + list(py.glob("DLLs/_test*")):
        f.unlink()
    shutil.rmtree(py / "python", ignore_errors=True)
    sp = py / "Lib" / "site-packages"
    sp.mkdir(exist_ok=True)
    for f in sp.glob("pip-*"):
        shutil.rmtree(f)
    for r in sorted(a.rodas.glob("*.whl")):
        with zipfile.ZipFile(r) as z:
            if r.name.startswith("msvc_runtime"):          # Visual C++: ao lado do python.exe
                for n in z.namelist():
                    if re.search(r"/Scripts/(msvcp140|concrt140|vcomp140|vcruntime140).*\.dll$", n):
                        (py / Path(n).name).write_bytes(z.read(n))
            elif not RODAS_FORA.search(r.name):
                z.extractall(sp)
    qt = sp / "PySide6"
    for f in list(qt.iterdir()):
        if f.is_dir() and f.name not in QT_PASTAS:
            shutil.rmtree(f)
        elif f.is_file() and not QT.match(f.name):
            f.unlink()
    for d in list((qt / "plugins").iterdir()):
        if d.name not in QT_PLUGINS:
            shutil.rmtree(d)
        elif QT_PLUGINS[d.name]:
            for f in list(d.iterdir()):
                if f.name not in QT_PLUGINS[d.name]:
                    f.unlink()
    for f in list((qt / "translations").iterdir()):
        if f.name != "qtbase_pt_BR.qm":
            shutil.rmtree(f) if f.is_dir() else f.unlink()
    for d in list(sp.rglob("tests")):
        if d.is_dir() and d.parent.name != "numpy":
            shutil.rmtree(d, ignore_errors=True)
    for f in list(sp.rglob("*.pyi")) + list(sp.rglob("*.lib")) + list(sp.rglob("*.h")):
        f.unlink()

    app.mkdir()
    for d in ("karaoke_midi", "recursos"):
        shutil.copytree(RAIZ / d, app / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(RAIZ / "abrir.pyw", app)
    shutil.copy(AQUI / "LICENCAS.txt", pac)
    shutil.copytree(a.modelos, app / "modelos", copy_function=lambda o, d: Path(d).hardlink_to(o))
    subprocess.run(["python3.12", "-m", "compileall", "-q", "-j0", "--invalidation-mode", "unchecked-hash",
                    "-s", str(pac), str(py / "Lib"), str(app)], stdout=subprocess.DEVNULL)

    obj = a.trabalho / "lancador.o"
    subprocess.run(["x86_64-w64-mingw32-windres", "lancador.rc", str(obj)], cwd=AQUI, check=True)
    subprocess.run(["x86_64-w64-mingw32-gcc", "-O2", "-municode", "-mwindows", "-static", "-s", "lancador.c", str(obj),
                    "-o", str(pac / "Karaoke MIDI.exe")], cwd=AQUI, check=True)
    if a.partes:
        modelo = app / "modelos" / "whisper" / "model.bin"
        dados = modelo.read_bytes()
        modelo.unlink()
        meio, partes = len(dados) // 2, []
        for n, pedaco in ((2, dados[:meio]), (3, dados[meio:])):
            nome = f"Karaoke-MIDI-parte-{n}.dat"
            (a.saida.parent / nome).write_bytes(pedaco)
            partes.append([nome, hashlib.sha256(pedaco).hexdigest()])
        (app / "partes.json").write_text(json.dumps(partes), "utf-8")
        shutil.copy(AQUI / "juntar.py", app)
    subprocess.run(["makensis", "-V2", *(["-DPARTES"] if a.partes else []), f"-DPACOTE={pac}", f"-DSAIDA={a.saida.resolve()}", "instalador.nsi"], cwd=AQUI, check=True)
    print(a.saida, a.saida.stat().st_size >> 20, "MB")


if __name__ == "__main__":
    main()
