"""Renkler, yazı tipleri ve stil sayfası."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

BG = "#1c1a2b"
PLATE = "#24223a"
LINE = "#3a3657"
TEXT = "#eeeaf8"
MUTED = "#a29dbf"
LEGEND = "#8e89ad"
ROSE = "#ff5c93"
CORAL = "#ff8a5c"
GOLD = "#ffd166"
OK = "#7ee0a8"
WARN = "#ffc46b"

DISPLAY_FONT = "Bahnschrift"
BODY_FONT = "Segoe UI"

QSS = f"""
QMainWindow, QDialog, QWidget#content, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; }}
QWidget {{ color: {TEXT}; font-family: "{BODY_FONT}"; font-size: 10pt; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-family: "{DISPLAY_FONT}"; font-size: 19pt; font-weight: 600; }}
QLabel#h2 {{ font-family: "{DISPLAY_FONT}"; font-size: 12.5pt; font-weight: 600; }}
QLabel#muted, QLabel#version, QLabel#note, QLabel#hint {{ color: {MUTED}; }}
QLabel#version {{ font-size: 9pt; }}
QLabel#note, QLabel#hint {{ font-size: 9pt; }}
QLabel#tagKb {{ color: {MUTED}; border: 1px solid {LINE}; border-radius: 4px; padding: 1px 5px; font-size: 8pt; }}
QLabel#tagIdle {{ color: {BG}; background: {GOLD}; border-radius: 4px; padding: 1px 5px; font-size: 8pt; }}

QPushButton {{ background: transparent; border: 1px solid {LINE}; border-radius: 8px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton:disabled {{ color: #6f6a8c; border-color: #2e2b45; }}
QPushButton#primary {{ background: {GOLD}; color: {BG}; border-color: {GOLD}; font-weight: 600; }}
QPushButton#primary:disabled {{ background: #5c5340; border-color: #5c5340; color: #2a2638; }}
QPushButton#power[stopped="true"] {{ border-color: {ROSE}; color: {ROSE}; }}
QPushButton#segment {{ border-radius: 8px; padding: 6px 18px; color: {MUTED};
                       font-family: "{DISPLAY_FONT}"; font-size: 11pt; font-weight: 600; }}
QPushButton#segment:checked {{ background: {PLATE}; color: {ROSE}; border-color: {ROSE}; }}
QPushButton#palette {{ border-radius: 13px; padding: 3px 11px; color: {MUTED}; }}
QPushButton#palette:checked {{ border-color: {TEXT}; color: {TEXT}; }}

QFrame#effect {{ border: none; border-left: 3px solid transparent; border-top-right-radius: 8px;
                 border-bottom-right-radius: 8px; background: transparent; }}
QFrame#effect:hover {{ background: {PLATE}; }}
QFrame#effect[selected="true"] {{ background: {PLATE}; border-left-color: {ROSE}; }}
QFrame#effect QLabel#effName {{ font-family: "{DISPLAY_FONT}"; font-size: 11pt; font-weight: 600; }}
QFrame#effect[selected="true"] QLabel#effName {{ color: {ROSE}; }}
QFrame#effect[selected="true"] {{ border-bottom-right-radius: 0; }}
QFrame#effect QLabel#effArrow {{ color: {LEGEND}; font-size: 9pt; }}
QFrame#effect[selected="true"] QLabel#effArrow {{ color: {ROSE}; }}
QLabel#effDesc {{ color: {MUTED}; font-size: 9pt; }}
QFrame#details {{ background: {PLATE}; border: none; border-left: 3px solid {ROSE};
                  border-bottom-right-radius: 8px; margin-bottom: 6px; }}

QTabWidget::pane {{ border: none; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 6px 2px 8px 2px; margin-right: 26px;
                border: none; border-bottom: 2px solid transparent;
                font-family: "{DISPLAY_FONT}"; font-size: 12pt; font-weight: 600; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ROSE}; }}
QTabWidget#subtabs QTabBar::tab {{ font-size: 10pt; margin-right: 20px; padding: 4px 2px 6px 2px; }}
QFrame#simbar {{ background: {PLATE}; border-left: 3px solid {GOLD}; border-top-right-radius: 10px;
                 border-bottom-right-radius: 10px; }}

QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ROSE}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {ROSE}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {LINE}; border-radius: 4px; background: {PLATE}; }}
QCheckBox::indicator:checked {{ background: {ROSE}; border-color: {ROSE}; }}
QSpinBox, QComboBox {{ background: {PLATE}; border: 1px solid {LINE}; border-radius: 6px; padding: 3px 6px; }}
QComboBox QAbstractItemView {{ background: {PLATE}; selection-background-color: {LINE}; border: 1px solid {LINE}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QMenu {{ background: {PLATE}; border: 1px solid {LINE}; padding: 4px; }}
QMenu::item {{ padding: 5px 22px 5px 22px; border-radius: 4px; }}
QMenu::item:selected {{ background: {LINE}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
QToolTip {{ background: {PLATE}; color: {TEXT}; border: 1px solid {LINE}; }}
"""


def app_icon():
    """Koyu tuş üstünde pembe, turuncu ve sarı üç çubuk."""
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(70, 66, 104))
        p.setBrush(QColor(36, 33, 58))
        p.drawRoundedRect(QRectF(s * .04, s * .04, s * .92, s * .92), s * .2, s * .2)
        p.setPen(Qt.NoPen)
        for i, (h, col) in enumerate(((.38, ROSE), (.62, CORAL), (.48, GOLD))):
            x0 = s * (.2 + i * .22)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(QPointF(x0, s * (.8 - h)), QPointF(x0 + s * .16, s * .8)), s * .05, s * .05)
        p.end()
        icon.addPixmap(pm)
    return icon
