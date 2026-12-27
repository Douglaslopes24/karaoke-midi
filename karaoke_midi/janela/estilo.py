"""Cores e folha de estilo."""
import sys

FONTE = "Segoe UI" if sys.platform == "win32" else "Inter"
PALCO_1, PALCO_2 = "#1d1424", "#3a1d33"
FUNDO, PAINEL, CAMPO, BORDA = "#19141c", "#221b26", "#2e2533", "#443849"
TEXTO, APAGADO, DESTAQUE, SOBRE_DESTAQUE = "#f2f1f7", "#ab9fb1", "#ffb627", "#2a1c00"

QSS = f"""
* {{ font-family: "{FONTE}", "Segoe UI", sans-serif; font-size: 14px; color: {TEXTO}; }}
QMainWindow, QDialog, QMessageBox {{ background: {FUNDO}; }}
QToolTip {{ background: {CAMPO}; border: 1px solid {BORDA}; padding: 4px; }}
#lateral, #transporte {{ background: {PAINEL}; }}
#titulo {{ font-size: 22px; font-weight: 700; }}
#grande {{ font-size: 26px; font-weight: 700; }}
#apagado {{ color: {APAGADO}; }}
#marca {{ font-size: 17px; font-weight: 700; }}
QPushButton {{ background: {CAMPO}; border: 1px solid {BORDA}; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {APAGADO}; }}
QPushButton:pressed {{ background: {BORDA}; }}
QPushButton:focus {{ border-color: {DESTAQUE}; }}
QPushButton:disabled {{ color: #75697b; background: {PAINEL}; }}
QPushButton:checked {{ background: {DESTAQUE}; color: {SOBRE_DESTAQUE}; border-color: {DESTAQUE}; }}
QPushButton#principal {{ background: {DESTAQUE}; color: {SOBRE_DESTAQUE}; border-color: {DESTAQUE}; font-weight: 700; padding: 9px 18px; }}
QPushButton#principal:hover {{ background: #ffc654; }}
QPushButton#principal:disabled {{ background: {CAMPO}; color: #75697b; border-color: {BORDA}; }}
QPushButton#tocar {{ border-radius: 22px; min-width: 44px; max-width: 44px; min-height: 44px; max-height: 44px; padding: 0;
  background: {DESTAQUE}; border: none; }}
QPushButton#tocar:disabled {{ background: {CAMPO}; }}
QListWidget, QTableWidget, QPlainTextEdit, QLineEdit {{ background: {CAMPO}; border: 1px solid {BORDA}; border-radius: 6px;
  selection-background-color: #5a4352; selection-color: {TEXTO}; }}
#lateral QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ padding: 9px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: #4a3546; color: {TEXTO}; }}
QTableWidget::item:selected {{ background: #5a4352; color: {TEXTO}; }}
QListWidget::item:hover:!selected {{ background: {CAMPO}; }}
QTableWidget {{ gridline-color: {BORDA}; }}
QHeaderView::section {{ background: {PAINEL}; border: none; border-bottom: 1px solid {BORDA}; padding: 6px; color: {APAGADO}; }}
QLineEdit, QPlainTextEdit {{ padding: 6px; }}
QComboBox, QSpinBox {{ background: {CAMPO}; border: 1px solid {BORDA}; border-radius: 6px; padding: 5px 8px; min-height: 20px; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url(__R__/baixo.svg); width: 12px; height: 12px; }}
QComboBox:focus, QSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {DESTAQUE}; }}
QSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: border; background: transparent; border: none; width: 22px; }}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url(__R__/cima.svg); width: 11px; height: 11px; }}
QSpinBox::down-arrow {{ image: url(__R__/baixo.svg); width: 11px; height: 11px; }}
QComboBox QAbstractItemView {{ background: {CAMPO}; border: 1px solid {BORDA}; selection-background-color: #5a4352; selection-color: {TEXTO}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; padding: 10px 16px; color: {APAGADO}; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {TEXTO}; border-bottom-color: {DESTAQUE}; }}
QTabBar::tab:hover:!selected {{ color: {TEXTO}; }}
QProgressBar {{ background: {CAMPO}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ background: {DESTAQUE}; border-radius: 4px; }}
QSlider::groove:horizontal {{ background: {BORDA}; height: 4px; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {DESTAQUE}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXTO}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:focus {{ background: {DESTAQUE}; }}
QSlider::sub-page:horizontal:disabled {{ background: {BORDA}; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {APAGADO}; border-radius: 4px; background: {CAMPO}; }}
QCheckBox::indicator:checked {{ background: {DESTAQUE}; border-color: {DESTAQUE}; image: url(__R__/certo.svg); }}
QCheckBox:disabled {{ color: #75697b; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDA}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
QMenu {{ background: {CAMPO}; border: 1px solid {BORDA}; padding: 4px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: #5a4352; color: {TEXTO}; }}
"""


def paleta():
    """Para o que a folha de estilo nao cobre (o Windows usaria as cores do tema claro)."""
    from PySide6.QtGui import QColor, QPalette
    p = QPalette()
    for papel, cor in ((QPalette.Window, FUNDO), (QPalette.Base, CAMPO), (QPalette.AlternateBase, PAINEL),
                       (QPalette.Button, CAMPO), (QPalette.WindowText, TEXTO), (QPalette.Text, TEXTO),
                       (QPalette.ButtonText, TEXTO), (QPalette.Highlight, "#5a4352"), (QPalette.HighlightedText, TEXTO),
                       (QPalette.PlaceholderText, APAGADO), (QPalette.ToolTipBase, CAMPO), (QPalette.ToolTipText, TEXTO)):
        p.setColor(papel, QColor(cor))
    return p
