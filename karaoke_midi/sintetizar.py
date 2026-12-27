"""Toca o MIDI com o banco de sons incluido no programa (GeneralUser GS)."""
import mido
import numpy as np

from .audio import SR
from .caminhos import modelo


def renderizar(m: mido.MidiFile, duracao=None) -> np.ndarray:
    """MidiFile -> audio float32 [2, amostras]."""
    import tinysoundfont

    s = tinysoundfont.Synth(gain=-6, samplerate=SR)
    banco = s.sfload(str(modelo("GeneralUser-GS.sf2").resolve()))
    for canal in range(16):
        s.program_select(canal, banco, 128 if canal == 9 else 0, 0, canal == 9)
    partes, feito, agora = [], 0, 0.0

    def ate(tempo):
        nonlocal feito
        n = round(tempo * SR) - feito
        if n > 0:
            partes.append(np.frombuffer(bytes(s.generate(n)), np.float32).reshape(-1, 2))
            feito += n

    for msg in m:
        agora += msg.time
        if msg.is_meta:
            continue
        ate(agora)
        if msg.type == "note_on" and msg.velocity:
            s.noteon(msg.channel, msg.note, msg.velocity)
        elif msg.type in ("note_on", "note_off"):
            s.noteoff(msg.channel, msg.note)
        elif msg.type == "program_change":
            s.program_change(msg.channel, msg.program, msg.channel == 9)
        elif msg.type == "control_change":
            s.control_change(msg.channel, msg.control, msg.value)
    ate(max(agora + 2, duracao or 0))
    y = np.concatenate(partes).T
    pico = float(np.abs(y).max(initial=0))
    return y * (0.85 / pico) if pico > 0.85 else y
