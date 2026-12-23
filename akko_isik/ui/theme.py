"""Renkler, yazı tipleri, stil sayfası ve tutulma (eclipse) simgesi.

Değerler tokens.py'den gelir; stil sayfası theme.qss dosyasıdır. Eski adlar (BG, GOLD...) diğer dosyalar için
aynı belirteçlere bağlanır."""
import os
import re

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QRadialGradient

from . import tokens as T

BG = T.BG_CANVAS
PLATE = T.BG_ELEVATED
SURFACE = T.BG_SURFACE
LINE = T.BORDER_SUBTLE
TEXT = T.TEXT_PRIMARY
MUTED = T.TEXT_SECONDARY
LEGEND = T.TEXT_DISABLED
GOLD = T.ACCENT_PRIMARY
AMBER = T.ACCENT_SECONDARY
ROSE = AMBER                     # eski ad: vurgu rengi
CORAL = AMBER
OK = T.STATUS_OK
WARN = T.STATUS_WARN

DISPLAY_FONT = T.DISPLAY_FONT
BODY_FONT = T.BODY_FONT

QSS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "theme.qss")


def load_qss(path=QSS_PATH):
    """theme.qss'i okur ve @ad yer tutucularını tokens.py değerleriyle doldurur (bilinmeyen ad olduğu gibi kalır)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    values = T.as_dict()
    return re.sub(r"@([a-z_]+)", lambda m: str(values.get(m.group(1), m.group(0))), text)


try:
    QSS = load_qss()
except OSError:                  # paket dışı çalışmada dosya yoksa en azından koyu zemin
    QSS = "QWidget { background: %s; color: %s; }" % (BG, TEXT)


def paint_eclipse(p, rect, glow=True):
    """Tutulma: koyu çekirdek, çevresinde altın-kehribar korona halkası. Tuş simgesi yok (DESIGN.md)."""
    c = rect.center()
    r = min(rect.width(), rect.height()) / 2
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    if glow:
        g = QRadialGradient(c, r)
        g.setColorAt(0.0, QColor(245, 183, 0, 0))
        g.setColorAt(0.58, QColor(245, 183, 0, 0))
        g.setColorAt(0.66, QColor(255, 214, 102, 255))
        g.setColorAt(0.74, QColor(245, 183, 0, 200))
        g.setColorAt(0.86, QColor(255, 122, 26, 90))
        g.setColorAt(1.0, QColor(255, 122, 26, 0))
        p.setBrush(g)
        p.drawEllipse(c, r, r)
    else:
        p.setBrush(QColor(T.ACCENT_PRIMARY))
        p.drawEllipse(c, r * 0.74, r * 0.74)
    p.setBrush(QColor(T.BG_CANVAS))
    p.drawEllipse(c, r * 0.62, r * 0.62)
    # korona kıvılcımı: sağ üstte küçük parlama
    s = QRadialGradient(QPointF(c.x() + r * 0.42, c.y() - r * 0.44), r * 0.22)
    s.setColorAt(0, QColor(255, 244, 214, 230))
    s.setColorAt(1, QColor(255, 214, 102, 0))
    p.setBrush(s)
    p.drawEllipse(QPointF(c.x() + r * 0.42, c.y() - r * 0.44), r * 0.22, r * 0.22)


def eclipse_pixmap(size, glow=True):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint_eclipse(p, QRectF(0, 0, size, size), glow)
    p.end()
    return pm


def app_icon():
    """Uygulama simgesi: tutulma halkası (küçük boyutlarda parıltısız, daha okunur)."""
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(eclipse_pixmap(s, glow=s >= 48))
    return icon
