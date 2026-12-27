"""Processo a parte para o trabalho pesado.

A janela nunca divide o processador com as redes: elas rodam aqui, com prioridade abaixo do normal, para o computador
continuar respondendo. Se uma placa de video derrubar o processo, o trabalho recomeca so no processador.

Conversa por linhas JSON: o pedido entra pelo stdin; pelo stdout saem [fracao, texto] e, no fim, {"ok": ...} ou {"erro": ...}.
"""
import json
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


# ---- lado da janela ----

class Caiu(RuntimeError):
    pass


def pedir(tarefa, progresso, placa=True, registro=None, **dados):
    """Faz `tarefa` no outro processo. `progresso` pode levantar uma excecao para cancelar."""
    try:
        return _pedir(tarefa, progresso, placa, registro, dados)
    except Caiu:
        if not placa:
            raise RuntimeError("O processamento parou de repente. Pode ter faltado memória: feche outros programas e "
                               "tente de novo.") from None
        logging.warning("o processo caiu; tentando sem a placa de video")
        return _pedir(tarefa, progresso, False, registro, dados)


def _pedir(tarefa, progresso, placa, registro, dados):
    amb = {**os.environ, "KARAOKE_MIDI_PLACA": "1" if placa else "0"}
    extra = {"creationflags": 0x08000000 | 0x4000} if sys.platform == "win32" else {}      # sem janela, abaixo do normal
    with open(registro or os.devnull, "a", encoding="utf-8") as erros:
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(Path(__file__).resolve())], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=erros, env=amb, encoding="utf-8", **extra)
    ultimo, fim, mudou = [0, "Começando"], {}, threading.Event()

    def ler():
        for linha in p.stdout:
            x = json.loads(linha)
            if isinstance(x, dict):
                fim.update(x)
            else:
                ultimo[:] = x
            mudou.set()
        mudou.set()

    leitor = threading.Thread(target=ler, daemon=True)
    try:
        try:
            p.stdin.write(json.dumps({"tarefa": tarefa, **dados}))
            p.stdin.close()
        except OSError:
            pass                                        # morreu antes de ler: tratado abaixo
        leitor.start()
        while leitor.is_alive() and not fim:
            mudou.wait(0.2)                             # acorda sempre, para o cancelamento ser imediato
            mudou.clear()
            progresso(*ultimo)
        leitor.join(10)
        p.wait(20)
    except subprocess.TimeoutExpired:
        pass
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    if "ok" in fim:
        return fim["ok"]
    if "erro" in fim:
        raise ValueError(fim["erro"])
    raise Caiu(f"codigo {p.returncode}")


# ---- lado do trabalho ----

def _trabalhar():
    saida = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr                             # nada alem do combinado pode sair pelo stdout
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(message)s")
    if hasattr(os, "nice"):
        os.nice(10)
    dizer = lambda x: saida.write(json.dumps(x, ensure_ascii=False) + "\n")
    try:
        d = json.loads(sys.stdin.read())
        from karaoke_midi import projeto, redes
        feito = projeto.TAREFAS[d.pop("tarefa")](progresso=lambda f, t: dizer([float(f), t]), **d)
        logging.info("placa de video usada: %s", redes.usada)
        dizer({"ok": feito})
    except MemoryError:
        logging.exception("memoria")
        dizer({"erro": "Faltou memória. Feche outros programas e tente de novo."})
    except Exception as e:
        logging.exception("tarefa")
        dizer({"erro": str(e) or type(e).__name__})


if __name__ == "__main__":
    _trabalhar()
