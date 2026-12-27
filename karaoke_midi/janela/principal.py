"""Janela principal."""
import logging
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import (QLibraryInfo, QPointF, QRectF, QSettings, QSize, Qt, QTimer, QTranslator, QUrl)
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPainter, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSlider, QSpinBox, QStackedWidget, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import caminhos, oficina
from ..exportar import exportar
from ..harmonia import nome_tom
from ..letra import Palavra
from ..projeto import PROVISORIA, Projeto
from . import estilo
from .paginas import Exportar, Letra, Mixer, RotuloCurto, rotulo
from .tarefa import Tarefa
from .tela_letra import TelaLetra
from .tocador import Tocador, preparar_faixas, preparar_midi

EXTENSOES = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".wma", ".aac", ".aiff", ".aif", ".mp4", ".mkv", ".webm",
             ".avi", ".mov"}
IDIOMAS = {"Português": "pt", "Espanhol": "es", "Inglês": "en", "Italiano": "it", "Francês": "fr", "Alemão": "de",
           "Descobrir sozinho": None}


@dataclass
class Pedido:
    """Musica na fila."""
    musica: Path
    idioma: str | None
    texto: str
    fracao: float = 0
    etapa: str = "Na fila"
    erro: str = ""
    item: object = field(default=None, repr=False)


def analisar(musica, biblioteca, idioma, texto, progresso, placa=True):
    try:
        return Projeto.abrir(oficina.pedir("analisar", progresso, placa, pasta_dados() / "registro.txt", musica=str(musica),
                                           destino=str(biblioteca), idioma=idioma, texto=texto))
    except BaseException:                       # cancelado ou caiu: o outro processo nao teve como limpar
        shutil.rmtree(Path(biblioteca) / PROVISORIA, ignore_errors=True)
        raise


def refazer_letra(pasta, texto, ouvir, progresso, placa=True):
    return oficina.pedir("letra", progresso, placa, pasta_dados() / "registro.txt", pasta=str(pasta), texto=texto, ouvir=ouvir)


def minutos(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def desenho(tipo, cor=estilo.SOBRE_DESTAQUE):
    """Icones de tocar e pausar."""
    p = QPixmap(48, 48)
    p.fill(Qt.transparent)
    g = QPainter(p)
    g.setRenderHint(QPainter.Antialiasing)
    g.setPen(Qt.NoPen)
    g.setBrush(QColor(cor))
    if tipo == "tocar":
        g.drawPolygon(QPolygonF([QPointF(15, 9), QPointF(40, 24), QPointF(15, 39)]))
    else:
        g.drawRoundedRect(QRectF(12, 10, 8, 28), 2, 2)
        g.drawRoundedRect(QRectF(28, 10, 8, 28), 2, 2)
    g.end()
    return QIcon(p)


class NovaMusica(QDialog):
    def __init__(self, pai, musicas, idioma, placa=True):
        super().__init__(pai)
        self.setWindowTitle("Nova música" if len(musicas) == 1 else f"{len(musicas)} músicas")
        self.setMinimumWidth(480)
        v = QVBoxLayout(self)
        v.setSpacing(12)
        v.addWidget(rotulo(musicas[0].stem if len(musicas) == 1 else ", ".join(m.stem for m in musicas[:4])
                           + ("…" if len(musicas) > 4 else ""), "titulo", True))
        f = QFormLayout()
        self.idioma = QComboBox()
        self.idioma.addItems(IDIOMAS)
        self.idioma.setCurrentText(idioma)
        f.addRow("Idioma da letra", self.idioma)
        v.addLayout(f)
        self.texto = QPlainTextEdit(placeholderText="Se tiver a letra, cole aqui: o resultado fica sem erros de escrita.\n"
                                                    "Se deixar vazio, o programa ouve a música e escreve a letra.")
        self.texto.setVisible(len(musicas) == 1)
        v.addWidget(self.texto)
        self.placa = QCheckBox("Usar a placa de vídeo para aliviar o processador", checked=placa)
        self.placa.setToolTip("Serve qualquer placa com DirectX 12 (NVIDIA, AMD ou Intel). Se ela não der conta, o programa\n"
                              "continua sozinho pelo processador. Desmarque se a imagem travar durante o processamento.")
        v.addWidget(self.placa)
        b = QDialogButtonBox()
        b.addButton("Cancelar", QDialogButtonBox.RejectRole)
        b.addButton("Criar karaokê", QDialogButtonBox.AcceptRole).setObjectName("principal")
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        v.addWidget(b)


class Principal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Karaokê MIDI")
        self.setMinimumSize(860, 480)
        self._caber_na_tela()
        self.setAcceptDrops(True)
        self.ajustes = QSettings("KaraokeMIDI", "KaraokeMIDI")
        self.biblioteca = Path(self.ajustes.value("pasta") or caminhos.pasta_padrao())
        self.p, self.pedidos, self.t_fila, self.t_som, self.t_midi, self.t_exp = None, [], None, None, None, None
        self.t_letra = None
        self._velhas = set()                     # tarefas trocadas por outras, ate terminarem
        self.tocador = Tocador(self)
        self._montar()
        self._ligar()
        self._listar()
        self._pagina("vazio")

    def _caber_na_tela(self):
        """Centralizada e inteira na tela, sem passar por baixo da barra de tarefas."""
        livre = self.screen().availableGeometry()
        moldura = 40                                    # barra de titulo, que fica fora do tamanho da janela
        larg, alt = min(1180, livre.width() - 16), min(740, livre.height() - moldura - 8)
        self.resize(larg, alt)
        self.move(livre.x() + (livre.width() - self.width()) // 2,
                  livre.y() + max(0, (livre.height() - self.height() - moldura) // 2))

    # ---- montagem ----

    def _montar(self):
        lateral = QWidget(objectName="lateral")
        lateral.setFixedWidth(270)
        v = QVBoxLayout(lateral)
        v.setContentsMargins(14, 16, 14, 14)
        v.addWidget(rotulo("Karaokê MIDI", "marca"))
        self.b_novo = QPushButton("Adicionar músicas", objectName="principal")
        v.addSpacing(6)
        v.addWidget(self.b_novo)
        v.addSpacing(6)
        self.lista = QListWidget()
        self.lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lista.setTextElideMode(Qt.ElideRight)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.lista)
        self.b_pasta = QPushButton("Pasta dos karaokês…")
        v.addWidget(self.b_pasta)

        self.paginas = QStackedWidget()
        self.vazio = self._pagina_vazia()
        self.andando = self._pagina_andamento()
        self.projeto = self._pagina_projeto()
        for w in (self.vazio, self.andando, self.projeto):
            self.paginas.addWidget(w)
        meio = QWidget()
        h = QHBoxLayout(meio)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(lateral)
        h.addWidget(self.paginas, 1)
        self.setCentralWidget(meio)

    def _pagina_vazia(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setAlignment(Qt.AlignCenter)
        v.setSpacing(12)
        t = rotulo("Arraste uma música para cá", "grande")
        s = rotulo("O programa tira a voz do cantor, mantém os instrumentos e os backing vocals\n"
                   "e cria o MIDI com a letra sincronizada.", "apagado")
        s.setAlignment(Qt.AlignCenter)
        b = QPushButton("Escolher no computador")
        b.clicked.connect(self._escolher)
        v.addWidget(t, 0, Qt.AlignCenter)
        v.addWidget(s, 0, Qt.AlignCenter)
        v.addWidget(b, 0, Qt.AlignCenter)
        return w

    def _pagina_andamento(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setAlignment(Qt.AlignVCenter)
        v.setContentsMargins(80, 40, 80, 40)
        v.setSpacing(12)
        self.a_titulo = rotulo("", "grande", True)
        self.a_etapa = rotulo("", quebra=True)
        self.a_barra = QProgressBar(maximum=1000, textVisible=False)
        self.a_dica = rotulo("Leva de duas a três vezes a duração da música num computador comum. Você pode continuar usando o "
                             "programa enquanto espera.", "apagado", True)
        h = QHBoxLayout()
        self.b_de_novo = QPushButton("Tentar de novo")
        self.b_cancelar = QPushButton("Cancelar")
        h.addWidget(self.b_de_novo)
        h.addWidget(self.b_cancelar)
        h.addStretch()
        for x in (self.a_titulo, self.a_etapa, self.a_barra, self.a_dica):
            v.addWidget(x)
        v.addLayout(h)
        return w

    def _pagina_projeto(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        cab = QHBoxLayout()
        cab.setContentsMargins(20, 16, 20, 4)
        self.titulo = RotuloCurto("titulo")
        self.dados = rotulo("", "apagado")
        cab.addWidget(self.titulo, 1)
        cab.addWidget(self.dados)
        v.addLayout(cab)
        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        self.abas.tabBar().setDrawBase(False)

        palco = QWidget()
        pv = QVBoxLayout(palco)
        pv.setContentsMargins(20, 12, 20, 12)
        self.tela = TelaLetra()
        ph = QHBoxLayout()
        self.b_acordes = QPushButton("Acordes", checkable=True, checked=True)
        self.b_guia = QPushButton("Voz guia", checkable=True)
        self.b_guia.setToolTip("Deixa a voz do cantor baixinha, para ajudar a cantar")
        b_cheia = QPushButton("Tela cheia (F11)")
        b_cheia.clicked.connect(self._tela_cheia)
        ph.addWidget(self.b_acordes)
        ph.addWidget(self.b_guia)
        ph.addStretch()
        ph.addWidget(b_cheia)
        self.palco = pv
        pv.addWidget(self.tela, 1)
        pv.addLayout(ph)
        self.mixer, self.letra = Mixer(), Letra(self._tempo)
        self.exportar = Exportar()
        for x, t in ((palco, "Karaokê"), (self.mixer, "Mixer"), (self.letra, "Letra"), (self.exportar, "Exportar")):
            self.abas.addTab(x, t)
        v.addWidget(self.abas, 1)

        tr = QWidget(objectName="transporte")
        h = QHBoxLayout(tr)
        h.setContentsMargins(20, 10, 20, 10)
        h.setSpacing(12)
        self.i_tocar, self.i_pausar = desenho("tocar"), desenho("pausar")
        self.b_tocar = QPushButton(objectName="tocar", icon=self.i_tocar, iconSize=QSize(24, 24))
        self.b_tocar.setAccessibleName("Tocar ou pausar")
        self.b_tocar.setToolTip("Tocar ou pausar (espaço)")
        self.agora, self.resto = rotulo("0:00"), rotulo("0:00", "apagado")
        self.regua = QSlider(Qt.Horizontal, maximum=1000)
        self.regua.setAccessibleName("Posição na música")
        self.b_audio = QPushButton("Áudio", checkable=True, checked=True)
        self.b_midi = QPushButton("MIDI", checkable=True)
        self.b_audio.setToolTip("Ouvir a gravação original sem o cantor")
        self.b_midi.setToolTip("Ouvir como o arquivo MIDI vai soar")
        self.tom = QSpinBox(minimum=-7, maximum=7, prefix="Tom ")
        self.tom.setToolTip("Sobe ou desce o tom, em semitons")
        self.vel = QSpinBox(minimum=50, maximum=150, singleStep=5, value=100, suffix="%", prefix="Vel. ")
        self.vel.setToolTip("Velocidade da música")
        for x in (self.b_tocar, self.agora):
            h.addWidget(x)
        h.addWidget(self.regua, 1)
        for x in (self.resto, self.b_audio, self.b_midi, self.tom, self.vel):
            h.addWidget(x)
        v.addWidget(tr)
        self.aviso = rotulo("", "apagado")
        self.aviso.setContentsMargins(20, 0, 20, 8)
        tr.setMinimumHeight(66)
        v.addWidget(self.aviso)
        return w

    def _ligar(self):
        self.b_novo.clicked.connect(self._escolher)
        self.b_pasta.clicked.connect(self._mudar_biblioteca)
        self.lista.currentItemChanged.connect(lambda i, _: self._selecionar(i))
        self.lista.customContextMenuRequested.connect(self._menu)
        self.b_cancelar.clicked.connect(self._cancelar)
        self.b_de_novo.clicked.connect(self._de_novo)
        self.b_tocar.clicked.connect(self.tocador.alternar)
        self.tela.clicou.connect(self.tocador.alternar)
        self.tela.sair.connect(self._tela_cheia)
        self.tocador.estado.connect(lambda t: self.b_tocar.setIcon(self.i_pausar if t else self.i_tocar))
        self.tocador.posicao.connect(self._andou)
        self.tocador.sem_som.connect(lambda m: QMessageBox.warning(self, "Karaokê MIDI", m))
        self.regua.sliderMoved.connect(lambda v: self.tocador.ir(v / 1000 * self._duracao()))
        self.regua.actionTriggered.connect(
            lambda _: None if self.regua.isSliderDown() else self.tocador.ir(self.regua.sliderPosition() / 1000 * self._duracao()))
        self.b_audio.clicked.connect(lambda: self._fonte(False))
        self.b_midi.clicked.connect(lambda: self._fonte(True))
        self.b_acordes.toggled.connect(self._acordes)
        self.b_guia.toggled.connect(self._guia)
        self.mixer.audio_mudou.connect(self._volumes)
        self.letra.mudou.connect(self._letra_mudou)
        self.letra.ouvir.connect(self._ouvir_de)
        self.letra.refazer.connect(self._refazer_letra)
        self.letra.parar.connect(self._parar_letra)
        self.exportar.pedido.connect(self._exportar)
        self.exportar.abrir_pasta.connect(self._abrir_pasta)
        QShortcut(QKeySequence("F11"), self, self._tela_cheia)
        QShortcut(QKeySequence.Open, self, self._escolher)
        # Adia o trabalho pesado ate a pessoa parar de mexer.
        self._adiar_som = QTimer(self, singleShot=True, interval=700, timeout=self._preparar_som)
        self._adiar_midi = QTimer(self, singleShot=True, interval=500, timeout=self._preparar_midi)
        self._adiar_salvar = QTimer(self, singleShot=True, interval=1000, timeout=self._salvar)
        self.mixer.midi_mudou.connect(self._midi_mudou)
        self.tom.valueChanged.connect(self._afinacao)
        self.vel.valueChanged.connect(self._afinacao)

    def _pagina(self, qual):
        self.paginas.setCurrentWidget({"vazio": self.vazio, "andando": self.andando, "projeto": self.projeto}[qual])

    # ---- biblioteca e fila ----

    def _listar(self, abrir=None):
        """Lateral: a fila em cima, depois os karaokes prontos (mais novos primeiro)."""
        vendo = self._selecionado()
        self.lista.blockSignals(True)
        self.lista.clear()
        for ped in self.pedidos:
            ped.item = QListWidgetItem()
            ped.item.setData(Qt.UserRole, ped)
            self.lista.addItem(ped.item)
            self._texto_pedido(ped)
        try:
            prontos = sorted(self.biblioteca.glob("*/projeto.json"), key=lambda a: a.stat().st_ctime, reverse=True)
        except OSError:
            prontos = []
        prontos = [a for a in prontos if not a.parent.name.startswith(".")]
        atual = None
        for a in prontos:
            i = QListWidgetItem(a.parent.name)
            i.setData(Qt.UserRole, a.parent)
            i.setToolTip(str(a.parent))
            self.lista.addItem(i)
            if a.parent == (abrir or (self.p and self.p.pasta)):
                atual = i
        self.lista.blockSignals(False)
        if isinstance(vendo, Pedido) and vendo in self.pedidos and not abrir:
            atual = vendo.item                          # nao tira a pessoa do que ela estava olhando
        if atual:
            self.lista.setCurrentItem(atual)

    def retomar(self):
        """Ao abrir o programa, volta para a ultima musica em que se mexeu (ou a mais nova)."""
        itens = [self.lista.item(i) for i in range(self.lista.count())]
        ultima = self.ajustes.value("aberta", "")
        item = next((i for i in itens if str(i.data(Qt.UserRole)) == ultima), itens[0] if itens else None)
        if item:
            self.lista.setCurrentItem(item)

    def _texto_pedido(self, ped):
        if ped.item:
            sufixo = "não deu certo" if ped.erro else f"{ped.fracao:.0%}" if ped.fracao else "na fila"
            ped.item.setText(f"{ped.musica.stem}\n{sufixo}")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.adicionar([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    def _escolher(self):
        filtro = " ".join("*" + x for x in sorted(EXTENSOES))
        arqs, _ = QFileDialog.getOpenFileNames(self, "Escolher músicas", self.ajustes.value("ultima", ""),
                                               f"Músicas e vídeos ({filtro});;Todos os arquivos (*.*)")
        if arqs:
            self.ajustes.setValue("ultima", str(Path(arqs[0]).parent))
            self.adicionar([Path(a) for a in arqs])

    def adicionar(self, arquivos):
        musicas = []
        for a in arquivos:
            musicas += sorted(x for x in a.iterdir() if x.suffix.lower() in EXTENSOES) if a.is_dir() else [a]
        if not musicas:
            QMessageBox.information(self, "Karaokê MIDI", "Não encontrei músicas aí.")
            return
        d = NovaMusica(self, musicas, self.ajustes.value("idioma", "Português"), self._placa())
        if d.exec():
            self.ajustes.setValue("idioma", d.idioma.currentText())
            self.ajustes.setValue("placa", int(d.placa.isChecked()))
            self.enfileirar(musicas, IDIOMAS[d.idioma.currentText()], d.texto.toPlainText())

    def _placa(self):
        return bool(int(self.ajustes.value("placa", 1)))

    def enfileirar(self, musicas, idioma, texto=""):
        novos = [Pedido(m, idioma, texto) for m in musicas]
        self.pedidos += novos
        self._listar()
        self.lista.setCurrentItem(novos[0].item)
        self._proximo()

    def _proximo(self):
        if self.t_fila:
            return
        ped = next((x for x in self.pedidos if not x.erro), None)
        if not ped:
            return
        self.t_fila = t = Tarefa(lambda prog: analisar(ped.musica, self.biblioteca, ped.idioma, ped.texto, prog, self._placa()), self)
        t.ped = ped
        t.andamento.connect(lambda f, e: self._fila_andou(ped, f, e))
        t.pronto.connect(lambda p: self._fila_pronta(ped, p))
        t.falhou.connect(lambda m: self._fila_falhou(ped, m))
        t.cancelada.connect(lambda: self._tirar(ped))
        t.finished.connect(self._fila_livre)
        t.start(Tarefa.LowPriority)

    def _fila_andou(self, ped, fracao, etapa):
        ped.fracao, ped.etapa = max(fracao, 0.001), etapa
        self._texto_pedido(ped)
        if self._selecionado() is ped:
            self._mostrar_pedido(ped)

    def _fila_pronta(self, ped, p):
        vendo = self._selecionado() is ped
        self.pedidos.remove(ped)
        self._listar(p.pasta if vendo else None)
        QApplication.alert(self)

    def _fila_falhou(self, ped, motivo):
        ped.erro = motivo
        self._texto_pedido(ped)
        if self._selecionado() is ped:
            self._mostrar_pedido(ped)

    def _fila_livre(self):
        self.t_fila.deleteLater()
        self.t_fila = None
        self._proximo()

    def _tirar(self, ped):
        vendo = self._selecionado() is ped
        if ped in self.pedidos:
            self.pedidos.remove(ped)
        self._listar()
        if vendo:
            self._pagina("projeto" if self.p and self.lista.currentItem() else "vazio")

    def _cancelar(self):
        ped = self._selecionado()
        if not isinstance(ped, Pedido):
            return
        if self.t_fila and self.t_fila.ped is ped and not ped.erro:
            self.t_fila.requestInterruption()
            self.a_etapa.setText("Cancelando…")
            self.b_cancelar.setEnabled(False)
        else:
            self._tirar(ped)

    def _de_novo(self):
        ped = self._selecionado()
        if isinstance(ped, Pedido) and ped.erro:
            ped.erro, ped.fracao, ped.etapa = "", 0, "Na fila"
            self._texto_pedido(ped)
            self._mostrar_pedido(ped)
            self._proximo()

    def _selecionado(self):
        i = self.lista.currentItem()
        return i.data(Qt.UserRole) if i else None

    def _selecionar(self, item):
        x = item.data(Qt.UserRole) if item else None
        if isinstance(x, Pedido):
            self.tocador.pausar()
            self._mostrar_pedido(x)
        elif isinstance(x, Path):
            self.abrir(x)

    def _mostrar_pedido(self, ped):
        self.a_titulo.setText(ped.musica.stem)
        self.a_etapa.setText(ped.erro or f"{ped.etapa}…  {ped.fracao:.0%}" if ped.fracao or ped.erro else "Na fila")
        self.a_barra.setValue(int(ped.fracao * 1000))
        self.a_barra.setVisible(not ped.erro)
        self.a_dica.setVisible(not ped.erro)
        self.b_de_novo.setVisible(bool(ped.erro))
        self.b_cancelar.setText("Tirar da lista" if ped.erro else "Cancelar")
        self.b_cancelar.setEnabled(not (self.t_fila and self.t_fila.ped is ped and self.t_fila.isInterruptionRequested()))
        self._pagina("andando")

    def _menu(self, ponto):
        item = self.lista.itemAt(ponto)
        x = item.data(Qt.UserRole) if item else None
        if not isinstance(x, Path):
            return
        m = QMenu(self)
        m.addAction("Abrir a pasta", lambda: self._abrir_pasta(str(x)))
        m.addAction("Apagar…", lambda: self._apagar(x))
        m.exec(self.lista.mapToGlobal(ponto))

    def _apagar(self, pasta):
        c = QMessageBox(QMessageBox.Warning, "Karaokê MIDI",
                        f"Apagar o karaokê “{pasta.name}”?\n\nA pasta dele e tudo que está dentro serão apagados. "
                        "A música original não é afetada.", parent=self)
        sim = c.addButton("Apagar", QMessageBox.DestructiveRole)
        c.addButton("Cancelar", QMessageBox.RejectRole)
        c.exec()
        if c.clickedButton() is not sim:
            return
        if self.p and self.p.pasta == pasta:
            self._fechar_projeto()
        shutil.rmtree(pasta, ignore_errors=True)
        self._listar()
        if not self.p:
            self._pagina("vazio")

    def _mudar_biblioteca(self):
        d = QFileDialog.getExistingDirectory(self, "Onde guardar os karaokês", str(self.biblioteca))
        if d:
            self.biblioteca = Path(d)
            self.ajustes.setValue("pasta", d)
            self._listar()

    def _abrir_pasta(self, pasta):
        QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))

    # ---- projeto aberto ----

    def abrir(self, pasta):
        if self.p and self.p.pasta == pasta:
            self._pagina("projeto")
            return
        try:
            p = Projeto.abrir(pasta)
        except ValueError as e:
            QMessageBox.warning(self, "Karaokê MIDI", str(e))
            return
        self._fechar_projeto()
        try:
            self._mostrar_projeto(p)
        except Exception as e:                          # melhor avisar do que mostrar a tela pela metade
            logging.exception("abrir projeto")
            self.p = None
            self._pagina("vazio")
            QMessageBox.warning(self, "Karaokê MIDI", f"Não consegui mostrar esta música.\n\n{type(e).__name__}: {e}\n\n"
                                f"Os detalhes estão em {pasta_dados() / 'registro.txt'}")
            return
        self.ajustes.setValue("aberta", str(pasta))

    def _mostrar_projeto(self, p):
        self.p = p
        for w, v in ((self.tom, p.semitons), (self.vel, round(p.velocidade * 100))):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.titulo.setText(p.titulo)
        self.b_guia.setEnabled("voz" in p.faixas)
        self.b_guia.blockSignals(True)
        self.b_guia.setChecked("voz" in p.faixas and p.faixas["voz"].volume > 0 and not p.faixas["voz"].muda)
        self.b_guia.blockSignals(False)
        self.mixer.abrir(p)
        self.letra.abrir(p)
        self.exportar.abrir(p)
        self._cabecalho()
        self._mostrar_letra()
        self._volumes(salvar=False)
        self._preparar_som()
        self._preparar_midi()
        self._andou(0)
        self._pagina("projeto")

    def _fechar_projeto(self):
        self._parar_letra()
        self._adiar_som.stop()
        self._adiar_midi.stop()
        if self._adiar_salvar.isActive():
            self._adiar_salvar.stop()
            self._salvar()
        self.tocador.esvaziar()
        self.p = None

    def _cabecalho(self):
        p = self.p
        partes = [f"Tom: {nome_tom(p.tom, p.semitons)}"] if p.tom else []
        if p.bpm:
            partes.append(f"{p.bpm * p.velocidade:.0f} bpm")
        self.dados.setText("     ".join(partes + [minutos(p.duracao / p.velocidade)]))

    def _mostrar_letra(self):
        self.tela.mostrar(self.p.titulo, self.p.palavras, self.p.acordes, self.p.semitons)

    def _salvar(self):
        if self.p:
            try:
                self.p.salvar()
            except OSError as e:
                logging.exception("salvar")
                self.aviso.setText(f"Não consegui salvar as mudanças: {e}")

    def _refazer_letra(self, texto, ouvir):
        """A IA trabalha noutro processo; se a pessoa trocar de musica, o resultado e descartado."""
        p, placa = self.p, self._placa()
        self._parar_letra()
        self.t_letra = t = Tarefa(lambda prog: refazer_letra(p.pasta, texto, ouvir, prog, placa), self)

        def pronto(d):
            if self.t_letra is not t:
                return
            self.t_letra = None
            self.letra.trabalhando(None)
            palavras = [Palavra(**x) for x in d["palavras"]]
            if not palavras:
                QMessageBox.information(self, "Karaokê MIDI", "Não ouvi ninguém cantando nesta música.")
                return
            p.ouvidas = [Palavra(**x) for x in d["ouvidas"]]
            self.letra.receber(palavras)

        def falhou(m):
            if self.t_letra is t:
                self.t_letra = None
                self.letra.trabalhando(None)
                QMessageBox.warning(self, "Karaokê MIDI", m)

        t.andamento.connect(lambda f, e: self.letra.trabalhando(f, e) if self.t_letra is t else None)
        t.pronto.connect(pronto)
        t.falhou.connect(falhou)
        self._velhas.add(t)
        t.finished.connect(lambda: self._velhas.discard(t))
        self.letra.trabalhando(0, "Começando")
        t.start()

    def _parar_letra(self):
        if self.t_letra:
            self.t_letra.requestInterruption()
            self.t_letra = None
            self.letra.trabalhando(None)

    def _letra_mudou(self):
        self._mostrar_letra()
        self.exportar.atualizar(self.p)
        self._adiar_salvar.start()

    def _volumes(self, salvar=True):
        self.tocador.volumes = {n: 0.0 if f.muda else f.volume for n, f in self.p.faixas.items()}
        if salvar:
            self._adiar_salvar.start()

    def _guia(self, ligada):
        f = self.p.faixas["voz"]
        f.volume, f.muda = (0.35 if ligada else 0.0), False
        self.mixer.abrir(self.p)
        self._volumes()

    def _acordes(self, ligado):
        self.tela.mostrar_acordes = ligado
        self.tela.update()

    def _midi_mudou(self):
        self._adiar_midi.start()
        self._adiar_salvar.start()

    def _afinacao(self):
        if not self.p:
            return
        t = self._tempo()
        self.p.semitons, self.p.velocidade = self.tom.value(), self.vel.value() / 100
        self._voltar_para = t
        self.tocador.pausar()
        self._cabecalho()
        self._mostrar_letra()
        self.exportar.atualizar(self.p)
        self._adiar_som.start()
        self._adiar_midi.start()
        self._adiar_salvar.start()
        self.b_tocar.setEnabled(False)
        self.aviso.setText("Ajustando tom e velocidade…")

    # ---- som ----

    def _trocar_tarefa(self, velha, funcao, pronto):
        """Nova tarefa no lugar da velha; o resultado da velha e ignorado."""
        if velha and velha.isRunning():
            for s in (velha.pronto, velha.falhou, velha.andamento):
                s.disconnect()
            velha.requestInterruption()
            self._velhas.add(velha)
            velha.finished.connect(lambda: self._velhas.discard(velha))
        t = Tarefa(funcao, self)
        t.pronto.connect(pronto)
        t.falhou.connect(lambda m: self.aviso.setText(m))
        t.start()
        return t

    def _preparar_som(self):
        p = self.p
        if not p:
            return
        self.b_tocar.setEnabled(False)
        self.t_som = self._trocar_tarefa(self.t_som, lambda prog: preparar_faixas(p, prog), self._som_pronto)
        self.t_som.andamento.connect(lambda f, t: self.aviso.setText(f"{t}…"))

    def _som_pronto(self, faixas):
        self.tocador.pausar()
        self.tocador.faixas = faixas
        self.b_tocar.setEnabled(True)
        self.aviso.clear()
        volta = getattr(self, "_voltar_para", None)
        if volta is not None:
            self._voltar_para = None
            self.tocador.ir(volta / self.p.velocidade)

    def _preparar_midi(self):
        p = self.p
        if p:
            self.t_midi = self._trocar_tarefa(self.t_midi, lambda prog: preparar_midi(p, prog), self._midi_pronto)

    def _midi_pronto(self, som):
        self.tocador.midi = som

    def _fonte(self, midi):
        self.b_audio.setChecked(not midi)
        self.b_midi.setChecked(midi)
        self.tocador.usar_midi = midi

    def _duracao(self):
        return self.p.duracao / self.p.velocidade if self.p else 0

    def _tempo(self):
        """Tempo na musica original, que e o usado pela letra."""
        return self.tocador.tempo * (self.p.velocidade if self.p else 1)

    def _ouvir_de(self, t):
        self.tocador.ir(t / self.p.velocidade - 0.3)
        self.tocador.tocar()

    def _andou(self, t):
        d = self._duracao()
        self.agora.setText(minutos(t))
        self.resto.setText(minutos(d))
        if not self.regua.isSliderDown():
            self.regua.setValue(int(1000 * t / d) if d else 0)
        self.tela.ir(t * (self.p.velocidade if self.p else 1))

    def _tela_cheia(self):
        if self.tela.isFullScreen():
            self.palco.insertWidget(0, self.tela, 1)
            self.tela.setWindowFlags(Qt.Widget)
            self.tela.show()
        elif self.p:
            self.abas.setCurrentIndex(0)
            self.tela.setParent(None)
            self.tela.setWindowFlags(Qt.Window)
            self.tela.setGeometry(self.screen().geometry())
            self.tela.showFullScreen()
            self.tela.setFocus()

    # ---- exportar ----

    def _exportar(self, pasta, itens, imagem):
        if not pasta:
            QMessageBox.information(self, "Karaokê MIDI", "Escolha a pasta em que os arquivos vão ficar.")
            return
        if imagem and not Path(imagem).is_file():
            QMessageBox.information(self, "Karaokê MIDI", "Não achei a imagem de fundo escolhida.")
            return
        self._salvar()
        p = Projeto.abrir(self.p.pasta)              # copia: a pessoa pode continuar mexendo
        self.t_exp = Tarefa(lambda prog: exportar(p, pasta, itens, imagem or None, prog), self)
        self.exportar.botao.setEnabled(False)
        self.t_exp.andamento.connect(self.exportar.andamento)
        self.t_exp.pronto.connect(lambda fs: self._exportou(f"Pronto! {len(fs)} arquivos criados."
                                                            if len(fs) != 1 else "Pronto! 1 arquivo criado."))
        self.t_exp.falhou.connect(lambda m: self._exportou(f"Não deu certo: {m}"))
        self.t_exp.start()

    def _exportou(self, texto):
        self.exportar.barra.hide()
        self.exportar.estado.setText(texto)
        self.exportar.botao.setEnabled(True)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Space and self.p and self.b_tocar.isEnabled():
            self.tocador.alternar()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        if self.t_fila or (self.t_exp and self.t_exp.isRunning()):
            c = QMessageBox(QMessageBox.Question, "Karaokê MIDI", "Ainda há trabalho em andamento. Sair mesmo assim?", parent=self)
            sair = c.addButton("Sair", QMessageBox.DestructiveRole)
            c.addButton("Continuar", QMessageBox.RejectRole)
            c.exec()
            if c.clickedButton() is not sair:
                e.ignore()
                return
        self._fechar_projeto()
        for t in [self.t_fila, self.t_som, self.t_midi, self.t_exp, *self._velhas]:
            if t and t.isRunning():
                t.requestInterruption()
                t.wait(20000)
        e.accept()


def pasta_dados():
    """Ajustes e registro de erros."""
    base = os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share"
    p = Path(base) / "KaraokeMIDI"
    p.mkdir(parents=True, exist_ok=True)
    return p


def iniciar():
    registro = pasta_dados() / "registro.txt"
    if registro.exists() and registro.stat().st_size > 1_000_000:
        registro.unlink()
    logging.basicConfig(filename=registro, encoding="utf-8", level=logging.INFO, format="%(asctime)s %(message)s")
    if sys.stderr is None:                       # aberto sem console
        sys.stdout = sys.stderr = open(registro, "a", encoding="utf-8", buffering=1)
    sys.excepthook = lambda *e: logging.error("erro inesperado", exc_info=e)
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KaraokeMIDI.App")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(estilo.paleta())
    recursos = caminhos.RAIZ / "recursos"
    app.setStyleSheet(estilo.QSS.replace("__R__", recursos.as_posix()))
    traducao = QTranslator(app)                  # botoes e menus do proprio Qt
    if traducao.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(traducao)
    app.setWindowIcon(QIcon(str(recursos / "icone.png")))
    j = Principal()
    j.show()
    musicas = [Path(a) for a in sys.argv[1:] if Path(a).is_file()]
    if musicas:
        QTimer.singleShot(0, lambda: j.adicionar(musicas))
    else:
        QTimer.singleShot(0, j.retomar)
    return app, j
