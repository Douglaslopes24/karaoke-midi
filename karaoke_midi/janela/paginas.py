"""As abas de um projeto: mixer, letra e exportar."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSlider, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from .. import letra
from ..exportar import ITENS, PADRAO, PRECISA_DE_LETRA
from ..projeto import INSTRUMENTOS
from ..separar import NOMES


def rotulo(texto, nome=None, quebra=False):
    r = QLabel(texto)
    if nome:
        r.setObjectName(nome)
    r.setWordWrap(quebra)
    return r


class RotuloCurto(QLabel):
    """Uma linha so: o que nao cabe vira reticencias, sem alargar a janela."""

    def __init__(self, nome):
        super().__init__(objectName=nome)
        self._texto = ""

    def setText(self, texto):
        self._texto = texto
        self.setToolTip(texto)
        self._encurtar()

    def _encurtar(self):
        super().setText(self.fontMetrics().elidedText(self._texto, Qt.ElideRight, max(0, self.width() - 4)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._encurtar()

    def minimumSizeHint(self):
        return QSize(80, super().minimumSizeHint().height())

    def sizeHint(self):
        return self.minimumSizeHint()


def rolavel(w):
    r = QScrollArea()
    r.setWidgetResizable(True)
    r.setWidget(w)
    return r


class Mixer(QWidget):
    audio_mudou = Signal()
    midi_mudou = Signal()

    def __init__(self):
        super().__init__()
        self.grade = QGridLayout()
        self.grade.setHorizontalSpacing(16)
        self.grade.setVerticalSpacing(12)
        self.grade.setColumnStretch(1, 2)
        self.grade.setColumnStretch(5, 1)
        dentro = QWidget()
        v = QVBoxLayout(dentro)
        v.addWidget(rotulo("À esquerda, o som original de cada faixa: vale para o player, o playback e o vídeo. "
                           "À direita, como ela entra no arquivo MIDI.", "apagado", True))
        v.addSpacing(8)
        v.addLayout(self.grade)
        v.addStretch()
        fora = QVBoxLayout(self)
        fora.addWidget(rolavel(dentro))

    def abrir(self, p):
        while self.grade.count():
            w = self.grade.takeAt(0).widget()
            if w:
                w.deleteLater()
        for c, t in ((0, "Faixa"), (1, "Volume do áudio"), (3, "No MIDI"), (4, "Instrumento"), (5, "Volume no MIDI")):
            self.grade.addWidget(rotulo(t, "apagado"), 0, c)
        for i, (n, f) in enumerate(p.faixas.items(), 1):
            self._linha(i, n, f, len(p.notas.get(n, [])))

    def _linha(self, i, n, f, quantas):
        self.grade.addWidget(rotulo(NOMES[n]), i, 0)
        vol = QSlider(Qt.Horizontal, minimum=0, maximum=150, value=round(f.volume * 100))
        vol.setAccessibleName(f"Volume de {NOMES[n]}")
        vol.setToolTip(f"{vol.value()}%")
        mudo = QPushButton("Mudo", checkable=True, checked=f.muda)
        no_midi = QCheckBox(checked=f.no_midi and quantas > 0, enabled=quantas > 0)
        no_midi.setToolTip(f"{quantas} notas" if quantas else "Nenhuma nota encontrada nesta faixa")
        if n == "voz" and quantas:
            no_midi.setToolTip("Desmarcada, a melodia vai no MIDI sem som: não toca, mas o karaokê consegue dar nota.")
        vm = QSlider(Qt.Horizontal, minimum=0, maximum=127, value=f.volume_midi, enabled=quantas > 0)
        vm.setAccessibleName(f"Volume MIDI de {NOMES[n]}")

        def audio():
            f.volume, f.muda = vol.value() / 100, mudo.isChecked()
            vol.setToolTip(f"{vol.value()}%")
            self.audio_mudou.emit()

        def midi(*_):
            f.no_midi, f.volume_midi = no_midi.isChecked(), vm.value()
            if inst:
                f.instrumento = inst.currentText()
            self.midi_mudou.emit()

        inst = None
        if n != "bateria":
            inst = QComboBox()
            inst.addItems(INSTRUMENTOS)
            inst.setCurrentText(f.instrumento)
            inst.setEnabled(quantas > 0)
            inst.currentTextChanged.connect(midi)
        vol.valueChanged.connect(audio)
        mudo.toggled.connect(audio)
        no_midi.toggled.connect(midi)
        vm.valueChanged.connect(midi)
        self.grade.addWidget(vol, i, 1)
        self.grade.addWidget(mudo, i, 2)
        self.grade.addWidget(no_midi, i, 3, Qt.AlignCenter)
        self.grade.addWidget(inst or rotulo("Kit de bateria", "apagado"), i, 4)
        self.grade.addWidget(vm, i, 5)


class ColarLetra(QDialog):
    def __init__(self, pai, texto=""):
        super().__init__(pai)
        self.setWindowTitle("Usar a letra certa")
        self.resize(560, 560)
        v = QVBoxLayout(self)
        v.addWidget(rotulo("Cole a letra, com um verso por linha. A IA encaixa cada palavra no instante em que ela "
                           "é cantada. Também aceita letra já sincronizada (.lrc).", quebra=True))
        self.campo = QPlainTextEdit(texto)
        self.campo.setPlaceholderText("Cole a letra aqui")
        v.addWidget(self.campo)
        botoes = QDialogButtonBox()
        abrir = botoes.addButton("Abrir arquivo…", QDialogButtonBox.ActionRole)
        botoes.addButton("Cancelar", QDialogButtonBox.RejectRole)
        ok = botoes.addButton("Usar esta letra", QDialogButtonBox.AcceptRole)
        ok.setObjectName("principal")
        abrir.clicked.connect(self._abrir)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)

    def _abrir(self):
        arq, _ = QFileDialog.getOpenFileName(self, "Abrir letra", "", "Letra (*.txt *.lrc);;Todos (*.*)")
        if arq:
            self.campo.setPlainText(letra.ler_texto(arq))

    def texto(self):
        return self.campo.toPlainText()


class Letra(QWidget):
    mudou = Signal()
    ouvir = Signal(float)
    refazer = Signal(object, bool)        # letra certa (ou None), ouvir de novo
    parar = Signal()

    def __init__(self, tempo_atual):
        super().__init__()
        self.p, self._desfazer, self._tempo_atual, self._enchendo = None, [], tempo_atual, False
        v = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.b_colar = QPushButton("Usar a letra certa…")
        self.b_colar.clicked.connect(self._colar)
        self.b_encaixar = QPushButton("Sincronizar com a voz")
        self.b_encaixar.setToolTip("A IA ouve o cantor e põe cada palavra no instante em que ela é cantada.\n"
                                   "O texto continua o mesmo; os tempos ajustados à mão são trocados.")
        self.b_encaixar.clicked.connect(self._encaixar)
        self.b_reouvir = QPushButton("Ouvir de novo")
        self.b_reouvir.setToolTip("A IA escreve a letra outra vez, do zero, incluindo os refrões em coro")
        self.b_reouvir.clicked.connect(lambda: self.refazer.emit(None, True))
        self.b_novo = QPushButton("Novo verso")
        self.b_novo.setToolTip("Cria um verso no ponto em que a música está")
        self.b_novo.clicked.connect(self._novo)
        self.b_apagar = QPushButton("Apagar")
        self.b_apagar.clicked.connect(self._apagar)
        self.b_volta = QPushButton("Desfazer")
        self.b_volta.setShortcut(QKeySequence.Undo)
        self.b_volta.clicked.connect(self._voltar)
        for b in (self.b_colar, self.b_encaixar, self.b_reouvir, self.b_novo, self.b_apagar, self.b_volta):
            topo.addWidget(b)
        topo.addStretch()
        v.addLayout(topo)
        self.trabalho = QWidget()
        h = QHBoxLayout(self.trabalho)
        h.setContentsMargins(0, 0, 0, 0)
        self.t_estado = rotulo("")
        self.t_barra = QProgressBar(maximum=1000, textVisible=False)
        b_parar = QPushButton("Cancelar")
        b_parar.clicked.connect(self.parar)
        h.addWidget(self.t_estado)
        h.addWidget(self.t_barra, 1)
        h.addWidget(b_parar)
        self.trabalho.hide()
        v.addWidget(self.trabalho)
        v.addWidget(rotulo("Clique duas vezes para corrigir o texto ou o tempo. Para sincronizar de ouvido, toque a música, "
                           "selecione um verso e aperte F8 no instante em que ele começa.", "apagado", True))
        self.tabela = QTableWidget(0, 2)
        self.tabela.setHorizontalHeaderLabels(["Começa em", "Verso"])
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.itemChanged.connect(self._editado)
        v.addWidget(self.tabela)
        baixo = QHBoxLayout()
        b_ouvir = QPushButton("Ouvir deste verso")
        b_ouvir.clicked.connect(self._ouvir)
        b_marca = QPushButton("Marcar começo agora (F8)")
        b_marca.clicked.connect(self.marcar)
        QShortcut(QKeySequence("F8"), self, self.marcar)
        self._de_baixo = [b_ouvir, b_marca]
        baixo.addWidget(b_ouvir)
        baixo.addWidget(b_marca)
        baixo.addStretch()
        baixo.addWidget(rotulo("Letra inteira:", "apagado"))
        for t, d in (("Adiantar 0,1 s", -0.1), ("Atrasar 0,1 s", 0.1)):
            b = QPushButton(t)
            b.clicked.connect(lambda _=0, d=d: self._trocar(letra.deslocar(self.p.palavras, d)))
            self._de_baixo.append(b)
            baixo.addWidget(b)
        v.addLayout(baixo)

    def abrir(self, p):
        self.p, self._desfazer = p, []
        self._encher()
        self.b_reouvir.setEnabled("voz" in p.faixas or "backing" in p.faixas)

    def trabalhando(self, fracao=None, etapa=""):
        """Mostra o andamento da IA; None quando acabou. Enquanto isso, a letra fica parada."""
        ativo = fracao is not None
        self.trabalho.setVisible(ativo)
        for w in (self.b_colar, self.b_encaixar, self.b_reouvir, self.b_novo, self.b_apagar, self.b_volta, self.tabela,
                  *self._de_baixo):
            w.setEnabled(not ativo)
        if ativo:
            self.t_estado.setText(f"{etapa}…")
            self.t_barra.setValue(int(fracao * 1000))
        else:
            self._encher()

    def receber(self, palavras):
        self._trocar(palavras, 0)

    def _encaixar(self):
        self.refazer.emit(letra.para_txt(self.p.palavras), False)

    def _encher(self, linha=None):
        linha = self.tabela.currentRow() if linha is None else linha
        self._enchendo = True
        vs = letra.versos(self.p.palavras)
        self.tabela.setRowCount(len(vs))
        for i, v in enumerate(vs):
            self.tabela.setItem(i, 0, QTableWidgetItem(letra.escrever_tempo(v[0].inicio)))
            self.tabela.setItem(i, 1, QTableWidgetItem(" ".join(w.texto for w in v)))
        self._enchendo = False
        if vs:
            self.tabela.selectRow(max(0, min(linha, len(vs) - 1)))
        self.b_volta.setEnabled(bool(self._desfazer))
        self.b_apagar.setEnabled(bool(vs))
        self.b_encaixar.setEnabled(bool(vs) and self.b_reouvir.isEnabled())

    def _trocar(self, novas, linha=None):
        self._desfazer = self._desfazer[-49:] + [self.p.palavras]
        self.p.palavras = novas
        self._encher(linha)
        self.mudou.emit()

    def _voltar(self):
        if self._desfazer:
            self.p.palavras = self._desfazer.pop()
            self._encher()
            self.mudou.emit()

    def _editado(self, item):
        if self._enchendo:
            return
        try:
            if item.column() == 1:
                self._trocar(letra.editar_verso(self.p.palavras, item.row(), item.text()))
            else:
                self._mover(item.row(), letra.ler_tempo(item.text()))
        except ValueError:
            QMessageBox.information(self, "Karaokê MIDI", "Escreva o tempo em minutos e segundos, como 1:02.50")
            self._encher()

    def _mover(self, linha, tempo):
        novas = letra.mover_verso(self.p.palavras, linha, tempo)
        onde = next((i for i, v in enumerate(letra.versos(novas)) if abs(v[0].inicio - max(0, tempo)) < 1e-6), linha)
        self._trocar(novas, onde)

    def marcar(self):
        i = self.tabela.currentRow()
        if i >= 0 and self.tabela.isEnabled():
            self._mover(i, self._tempo_atual())
            if self.tabela.currentRow() + 1 < self.tabela.rowCount():
                self.tabela.selectRow(self.tabela.currentRow() + 1)

    def _novo(self):
        t = self._tempo_atual()
        novas = letra.inserir_verso(self.p.palavras, t, "Novo verso")
        onde = next(i for i, v in enumerate(letra.versos(novas)) if v[0].inicio == t and v[0].texto == "Novo")
        self._trocar(novas, onde)
        self.tabela.editItem(self.tabela.item(onde, 1))

    def _apagar(self):
        i = self.tabela.currentRow()
        if i >= 0:
            self._trocar(letra.editar_verso(self.p.palavras, i, ""))

    def _ouvir(self):
        i = self.tabela.currentRow()
        if i >= 0:
            self.ouvir.emit(letra.versos(self.p.palavras)[i][0].inicio)

    def _colar(self):
        d = ColarLetra(self, letra.para_txt(self.p.palavras) if self.p.palavras else "")
        if d.exec() and d.texto().strip():
            self.refazer.emit(d.texto(), False)


class Exportar(QWidget):
    pedido = Signal(str, list, str)       # pasta, itens, imagem
    abrir_pasta = Signal(str)

    def __init__(self):
        super().__init__()
        dentro = QWidget()
        v = QVBoxLayout(dentro)
        v.setSpacing(10)
        v.addWidget(rotulo("O que criar", "titulo"))
        self.caixas = {}
        for k, t in ITENS.items():
            self.caixas[k] = QCheckBox(t, checked=k in PADRAO)
            self.caixas[k].toggled.connect(self._ajustar)
            v.addWidget(self.caixas[k])
            if k == "video":
                self.linha_img = QWidget()
                h = QHBoxLayout(self.linha_img)
                h.setContentsMargins(26, 0, 0, 0)
                self.imagem = QLineEdit(placeholderText="Imagem de fundo do vídeo (opcional)")
                b = QPushButton("Escolher…")
                b.clicked.connect(self._escolher_imagem)
                h.addWidget(self.imagem)
                h.addWidget(b)
                v.addWidget(self.linha_img)
        v.addSpacing(6)
        v.addWidget(rotulo("Salvar em", "apagado"))
        h = QHBoxLayout()
        self.pasta = QLineEdit()
        b = QPushButton("Escolher…")
        b.clicked.connect(self._escolher_pasta)
        h.addWidget(self.pasta)
        h.addWidget(b)
        v.addLayout(h)
        self.ajuste = rotulo("", "apagado", True)
        v.addWidget(self.ajuste)
        h = QHBoxLayout()
        self.botao = QPushButton("Criar arquivos")
        self.botao.setObjectName("principal")
        self.botao.clicked.connect(lambda: self.pedido.emit(
            self.pasta.text().strip(), [k for k, c in self.caixas.items() if c.isChecked() and c.isEnabled()],
            self.imagem.text().strip()))
        self.b_abrir = QPushButton("Abrir a pasta")
        self.b_abrir.clicked.connect(lambda: self.abrir_pasta.emit(self.pasta.text().strip()))
        h.addWidget(self.botao)
        h.addWidget(self.b_abrir)
        h.addStretch()
        v.addLayout(h)
        self.barra = QProgressBar(maximum=1000, textVisible=False)
        self.estado = rotulo("", quebra=True)
        v.addWidget(self.barra)
        v.addWidget(self.estado)
        v.addStretch()
        fora = QVBoxLayout(self)
        fora.addWidget(rolavel(dentro))

    def abrir(self, p):
        self.pasta.setText(str(p.pasta))
        self.barra.hide()
        self.estado.clear()
        self.atualizar(p)

    def atualizar(self, p):
        for k in PRECISA_DE_LETRA:
            self.caixas[k].setEnabled(bool(p.palavras))
            self.caixas[k].setToolTip("" if p.palavras else "Esta música está sem letra")
        partes = []
        if p.semitons:
            partes.append(f"tom {p.semitons:+d}")
        if p.velocidade != 1:
            partes.append(f"velocidade {p.velocidade:.0%}")
        self.ajuste.setText(f"Os arquivos saem com {' e '.join(partes)}, como no player." if partes else "")
        self._ajustar()

    def _ajustar(self):
        self.linha_img.setVisible(self.caixas["video"].isChecked() and self.caixas["video"].isEnabled())
        self.botao.setEnabled(any(c.isChecked() and c.isEnabled() for c in self.caixas.values()))

    def _escolher_pasta(self):
        if d := QFileDialog.getExistingDirectory(self, "Salvar em", self.pasta.text()):
            self.pasta.setText(d)

    def _escolher_imagem(self):
        arq, _ = QFileDialog.getOpenFileName(self, "Imagem de fundo", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)")
        if arq:
            self.imagem.setText(arq)

    def andamento(self, fracao, texto):
        self.barra.show()
        self.barra.setValue(int(fracao * 1000))
        self.estado.setText(texto)
