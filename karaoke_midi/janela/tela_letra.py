"""A tela do karaoke: letra grande que se pinta conforme e cantada, e os acordes."""
from bisect import bisect_right

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from ..harmonia import nome_acorde
from ..tela import montar_telas
from . import estilo


class TelaLetra(QWidget):
    sair = Signal()
    clicou = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self.telas, self.acordes, self.tempo, self.titulo, self.mostrar_acordes = [], [], 0.0, "", True
        self._corpo, self._chave = 0, None
        self.setMinimumSize(480, 260)
        self.setFocusPolicy(Qt.StrongFocus)

    def mostrar(self, titulo, palavras, acordes, semitons=0):
        self.titulo, self.telas = titulo, montar_telas(palavras)
        self.acordes = [(t, nome_acorde(a, b, semitons)) for t, a, b in acordes]
        self._tempos = [t for t, _ in self.acordes]
        self._chave = None
        self.update()

    def ir(self, tempo):
        self.tempo = tempo
        self.update()

    def mousePressEvent(self, _):
        self.clicou.emit()

    def _tamanho(self):
        """Maior corpo em que o verso mais comprido cabe na largura e 4 linhas cabem na altura."""
        chave = (self.width(), self.height())
        if chave != self._chave:
            corpo = max(14.0, self.height() * 0.105)
            m = QFontMetricsF(self._fonte(100))
            maior = max((m.horizontalAdvance(" ".join(w.texto for w in l)) for t in self.telas for l in t.linhas),
                        default=1)
            self._corpo = min(corpo, self.width() * 0.92 / maior * 100)
            self._chave = chave
        return self._corpo

    @staticmethod
    def _fonte(px, peso=QFont.Bold):
        f = QFont(estilo.FONTE)
        f.setPixelSize(max(8, int(px)))
        f.setWeight(peso)
        return f

    def paintEvent(self, _):
        g = QPainter(self)
        g.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        fundo = QLinearGradient(0, 0, self.width(), self.height())
        fundo.setColorAt(0, QColor(estilo.PALCO_1))
        fundo.setColorAt(1, QColor(estilo.PALCO_2))
        g.fillRect(self.rect(), fundo)
        if self.mostrar_acordes and self.acordes:
            self._pintar_acordes(g)
        tela = next((t for t in self.telas if t.inicio <= self.tempo < t.fim), None)
        if tela:
            self._pintar_tela(g, tela)
        else:
            self._pintar_espera(g)

    def _pintar_acordes(self, g):
        i = bisect_right(self._tempos, self.tempo) - 1
        alto = self.height() * 0.075
        g.setFont(self._fonte(alto))
        x, y = self.width() * 0.04, self.height() * 0.04
        if i >= 0:
            g.setPen(QColor(estilo.DESTAQUE))
            g.drawText(QRectF(x, y, 400, alto * 1.4), Qt.AlignLeft | Qt.AlignVCenter, self.acordes[i][1])
            x += QFontMetricsF(g.font()).horizontalAdvance(self.acordes[i][1]) + alto * 0.7
        g.setPen(QColor(estilo.APAGADO))
        g.setFont(self._fonte(alto * 0.62, QFont.Medium))
        proximos = "   ".join(a for _, a in self.acordes[i + 1:i + 4])
        g.drawText(QRectF(x, y, self.width() - x, alto * 1.4), Qt.AlignLeft | Qt.AlignVCenter, proximos)

    def _pintar_tela(self, g, tela):
        px = self._tamanho()
        g.setFont(self._fonte(px))
        m = QFontMetricsF(g.font())
        passo = px * 1.6
        y = self.height() * 0.54 - passo * len(tela.linhas) / 2
        falta = tela.linhas[0][0].inicio - self.tempo
        if 0 < falta <= 3 and tela.linhas[0][0].inicio - tela.inicio > 1.5:
            g.setPen(Qt.NoPen)
            g.setBrush(QColor(estilo.DESTAQUE))
            for k in range(int(falta) + 1):
                g.drawEllipse(QRectF(self.width() / 2 + (k - 1) * px * 0.6 - px * 0.11, y - px * 0.55, px * 0.22, px * 0.22))
        for linha in tela.linhas:
            texto = " ".join(w.texto for w in linha)
            x = (self.width() - m.horizontalAdvance(texto)) / 2
            caixa = QRectF(x, y, m.horizontalAdvance(texto) + px, passo)
            cantado, antes = 0.0, ""
            for w in linha:
                if self.tempo <= w.inicio:
                    break
                ini = m.horizontalAdvance(antes)
                parte = min(1.0, (self.tempo - w.inicio) / max(0.05, w.fim - w.inicio))
                cantado = ini + m.horizontalAdvance(w.texto) * parte
                antes += w.texto + " "
            g.setPen(QColor(estilo.TEXTO))
            g.drawText(caixa, Qt.AlignLeft | Qt.AlignVCenter, texto)
            if cantado:
                g.save()
                g.setClipRect(QRectF(x - px * 0.1, y, cantado + px * 0.1, passo))
                g.fillRect(QRectF(x - px * 0.1, y, cantado + px * 0.1, passo), self._fundo_em(y + passo / 2))
                g.setPen(QColor(estilo.DESTAQUE))
                g.drawText(caixa, Qt.AlignLeft | Qt.AlignVCenter, texto)
                g.restore()
            y += passo

    def _fundo_em(self, _):
        fundo = QLinearGradient(0, 0, self.width(), self.height())
        fundo.setColorAt(0, QColor(estilo.PALCO_1))
        fundo.setColorAt(1, QColor(estilo.PALCO_2))
        return fundo

    def _pintar_espera(self, g):
        prox = next((t for t in self.telas if t.inicio > self.tempo), None)
        g.setPen(QColor(estilo.TEXTO))
        g.setFont(self._fonte(self.height() * 0.085))
        if self.telas and prox is self.telas[0] or not self.telas:
            g.drawText(self.rect().adjusted(30, 0, -30, 0), Qt.AlignCenter | Qt.TextWordWrap, self.titulo)
        elif prox:
            g.setPen(QColor(estilo.APAGADO))
            g.drawText(self.rect(), Qt.AlignCenter, f"♪  {int(prox.linhas[0][0].inicio - self.tempo)}")

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_F11) and self.isFullScreen():
            self.sair.emit()
        elif e.key() == Qt.Key_Space:
            self.clicou.emit()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        e.ignore()
        self.sair.emit()
