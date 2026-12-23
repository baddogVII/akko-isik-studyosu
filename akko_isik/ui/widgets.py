"""Arayüzün küçük yapı taşları: kısaltılan yazı, bölüm düğmeleri, renk düğmeleri, başlıklar."""
import time

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QGradient, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QStyle,
                               QStyleOptionButton, QStylePainter, QWidget)

from . import theme

class BrandMark(QWidget):
    """Marka işareti: tutulma halkası (tuş simgesi yok)."""

    def __init__(self, size=30, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        theme.paint_eclipse(p, QRectF(self.rect()))
        p.end()


class ElidedLabel(QLabel):
    """Sığmayan yazıyı sonuna "…" koyarak kısaltır; tam metin ipucunda görünür."""

    def setText(self, text):
        self._full = text
        self.setToolTip(text)
        super().setText(text)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        text = self.fontMetrics().elidedText(getattr(self, "_full", self.text()), Qt.ElideRight, self.width())
        p.drawText(self.rect(), int(self.alignment()) | int(Qt.AlignVCenter), text)


class RainbowButton(QPushButton):
    """Yazısı soldan sağa akan RGB dalgasıyla boyanan düğme (Işıltı)."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self._t = QTimer(self, interval=40)
        self._t.timeout.connect(lambda: self.isVisible() and self.update())
        self._t.start()

    def paintEvent(self, _):
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        text, opt.text = opt.text, ""
        p = QStylePainter(self)
        p.drawControl(QStyle.CE_PushButton, opt)
        w = max(1.0, p.fontMetrics().horizontalAdvance(text))
        x0 = (self.width() - w) / 2
        shift = (time.monotonic() * 0.35 % 1.0) * w
        g = QLinearGradient(x0 - shift, 0, x0 - shift + w, 0)
        g.setSpread(QGradient.RepeatSpread)
        for i in range(7):
            g.setColorAt(i / 6, QColor.fromHsvF((i / 6) % 1.0, 0.75, 1.0))
        f = p.font()
        f.setBold(True)
        p.setFont(f)
        p.setPen(QPen(QBrush(g), 1))
        p.drawText(self.rect(), Qt.AlignCenter, text)


class ToggleSwitch(QAbstractButton):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setText(text)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(44 + self.fontMetrics().horizontalAdvance(self.text()) + 8, 26)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track = QRectF(1, (self.height() - 20) / 2, 36, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.GOLD if self.isChecked() else theme.PLATE))
        p.drawRoundedRect(track, 10, 10)
        if not self.isChecked():
            p.setPen(QColor(theme.LINE))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track, 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.BG if self.isChecked() else theme.LEGEND))
        x = track.right() - 17 if self.isChecked() else track.left() + 3
        p.drawEllipse(QRectF(x, track.top() + 3, 14, 14))
        p.setPen(QColor(theme.TEXT if self.isChecked() else theme.MUTED))
        p.drawText(QRectF(track.right() + 8, 0, self.width(), self.height()), Qt.AlignVCenter, self.text())
        if self.hasFocus():
            p.setPen(QColor(theme.GOLD))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track.adjusted(-2, -2, 2, 2), 12, 12)


class EffectCard(QFrame):
    """Listede tek satır: efektin adı. Seçilince ayrıntıları (açıklama ve ayarlar) altında açılır."""
    clicked = Signal(str)

    def __init__(self, key, name, parent=None):
        super().__init__(parent)
        self.key = key
        self.setObjectName("effect")
        self.setProperty("selected", False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(6)
        self.name = QLabel(name)
        self.name.setObjectName("effName")
        self.tag = QLabel("")
        self.tag.hide()
        self.arrow = QLabel("\u25B8")
        self.arrow.setObjectName("effArrow")
        row.addWidget(self.name)
        row.addWidget(self.tag)
        row.addStretch(1)
        row.addWidget(self.arrow)
        for w in (self.name, self.tag, self.arrow):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_selected(self, on):
        if self.property("selected") != on:
            self.setProperty("selected", on)
            self.arrow.setText("\u25BE" if on else "\u25B8")
            self.style().unpolish(self)
            self.style().polish(self)
            for w in self.findChildren(QLabel):
                w.style().unpolish(w)
                w.style().polish(w)

    def set_tag(self, text, kind):
        if not text:
            self.tag.hide()
            return
        self.tag.setText(text)
        self.tag.setObjectName("tagIdle" if kind == "idle" else "tagKb")
        self.tag.style().unpolish(self.tag)
        self.tag.style().polish(self.tag)
        self.tag.show()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.rect().contains(ev.position().toPoint()):
            self.clicked.emit(self.key)

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.clicked.emit(self.key)
        else:
            super().keyPressEvent(ev)


def _color_dot(hex_):
    """Renk düğmesinin yanındaki küçük renk noktası."""
    pm = QPixmap(14, 14)
    pm.fill(Qt.transparent)
    pp = QPainter(pm)
    pp.setRenderHint(QPainter.Antialiasing)
    pp.setPen(QPen(QColor(theme.LINE), 1))
    pp.setBrush(QColor(hex_))
    pp.drawEllipse(1, 1, 12, 12)
    pp.end()
    return QIcon(pm)


def _h2(text):
    lb = QLabel(text)
    lb.setObjectName("h2")
    return lb


def _small(text, name="note"):
    lb = QLabel(text)
    lb.setObjectName(name)
    lb.setWordWrap(True)
    return lb


class ColorPicker(QWidget):
    """Satır içi renk seçici: solda doygunluk/parlaklık karesi, sağda dikey ton çubuğu (referans tasarımdaki gibi).
    Sürüklerken colorChanged('#rrggbb') yayar; komut kuyruğu art arda gelenleri birleştirir."""
    colorChanged = Signal(str)
    BAR = 14
    GAP = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self.h, self.s, self.v = 0.12, 1.0, 1.0
        self._drag = None
        self.setMinimumHeight(110)
        self.setFixedHeight(120)
        self.setCursor(Qt.CrossCursor)

    def set_color(self, hex_):
        c = QColor(hex_)
        if not c.isValid():
            return
        h, s, v, _ = c.getHsvF()
        if h >= 0:
            self.h = h
        self.s, self.v = s, v
        self.update()

    def color(self):
        return QColor.fromHsvF(self.h, self.s, self.v).name()

    def _rects(self):
        w, h = self.width(), self.height()
        sq = QRectF(0.5, 0.5, w - self.BAR - self.GAP - 1, h - 1)
        bar = QRectF(w - self.BAR - 0.5, 0.5, self.BAR, h - 1)
        return sq, bar

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sq, bar = self._rects()
        r = 6
        g = QLinearGradient(sq.topLeft(), sq.topRight())
        g.setColorAt(0, QColor(255, 255, 255))
        g.setColorAt(1, QColor.fromHsvF(self.h, 1, 1))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(sq, r, r)
        dark = QLinearGradient(sq.topLeft(), sq.bottomLeft())
        dark.setColorAt(0, QColor(0, 0, 0, 0))
        dark.setColorAt(1, QColor(0, 0, 0, 255))
        p.setBrush(dark)
        p.drawRoundedRect(sq, r, r)
        hue = QLinearGradient(bar.topLeft(), bar.bottomLeft())
        for i in range(7):
            hue.setColorAt(i / 6, QColor.fromHsvF((i / 6) % 1.0, 1, 1))
        p.setBrush(hue)
        p.drawRoundedRect(bar, 4, 4)
        x = sq.left() + self.s * sq.width()
        y = sq.top() + (1 - self.v) * sq.height()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255), 2))
        p.drawEllipse(QRectF(x - 5, y - 5, 10, 10))
        p.setPen(QPen(QColor(0, 0, 0, 120), 1))
        p.drawEllipse(QRectF(x - 6.5, y - 6.5, 13, 13))
        hy = bar.top() + self.h * bar.height()
        p.setPen(QPen(QColor(255, 255, 255), 2))
        p.drawRoundedRect(QRectF(bar.left() - 2, hy - 3, bar.width() + 4, 6), 3, 3)
        p.end()

    def _pick(self, pos):
        sq, bar = self._rects()
        if self._drag == "bar":
            self.h = min(0.999, max(0.0, (pos.y() - bar.top()) / bar.height()))
        else:
            self.s = min(1.0, max(0.0, (pos.x() - sq.left()) / sq.width()))
            self.v = min(1.0, max(0.0, 1 - (pos.y() - sq.top()) / sq.height()))
        self.update()
        self.colorChanged.emit(self.color())

    def mousePressEvent(self, ev):
        sq, bar = self._rects()
        pos = ev.position()
        self._drag = "bar" if pos.x() >= bar.left() - self.GAP / 2 else "sq"
        self._pick(pos)

    def mouseMoveEvent(self, ev):
        if self._drag:
            self._pick(ev.position())

    def mouseReleaseEvent(self, ev):
        self._drag = None
