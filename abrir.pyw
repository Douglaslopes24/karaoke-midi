import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from karaoke_midi.janela.principal import iniciar  # noqa: E402

app, janela = iniciar()
sys.exit(app.exec())
