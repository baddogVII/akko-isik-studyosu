"""Akko 5075B Plus (ISO-UK) çizimi, Eclypse tarzı: koyu kasa, yarı saydam koyu tuşlar; yanan tuşlar kendi
renginde parlar ve kasanın çevresine yumuşak bir ışık yayılır. Tuş yazıları çizilmez (sade görünüm)."""
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core import layout as L
from . import tokens

MARGIN = 0.34          # kasa kenarı (u)
GLOW = 0.9             # kasa dışında ışığa bırakılan pay (u)


def palette_color(col):
    """'Klavyenin renkleri' önizlemesi: sütuna göre gökkuşağı (temsili)."""
    return QColor.fromHsvF((col / 16.0) * 0.86 % 1.0, 0.82, 1.0)


def _mix(c, other, k):
    return QColor(int(c.red() + (other.red() - c.red()) * k), int(c.green() + (other.green() - c.green()) * k),
                  int(c.blue() + (other.blue() - c.blue()) * k))


class KeyboardView(QWidget):
    pressed = Signal(int, bool)          # sütun, basıldı mı
    picked = Signal(list, bool)          # boyama kipinde seçilen tuşlar (düzen sırası), eklensin mi (Ctrl/Shift)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.levels = [0] * 16
        self.color = None
        self.dimmed = False
        self.sim = False
        self.pixels = None          # tuş başına renk (AkkoRGB temsili canlandırması); varsa sütunlar yerine bu çizilir
        self._down = None
        self.paint_mode = False         # Custom: üzerine gelince belirginleşir, tıkla/sürükle seç
        self.hover = None               # fare altındaki tuş (düzen sırası)
        self.selected = set()
        self._press = None              # sürüklemenin başladığı nokta
        self._band = None               # sürükleyerek seçme dikdörtgeni
        self.setMouseTracking(True)
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setMinimumSize(420, 170)
        self.setCursor(Qt.PointingHandCursor)

    # -- boyut
    def _span(self):
        pad = MARGIN + GLOW
        return 16 + 2 * pad, 6 + 2 * pad

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        sw, sh = self._span()
        return int(w * sh / sw)

    def sizeHint(self):
        return QSize(980, self.heightForWidth(980))

    def _geom(self):
        w, h = self.width(), self.height()
        sw, sh = self._span()
        u = min(w / sw, h / sh)
        ox = (w - u * 16) / 2
        oy = (h - u * 6) / 2
        return u, ox, oy

    # -- veri
    def set_frame(self, levels, color_hex, dimmed, sim, pixels=None):
        levels = list(levels)
        if color_hex == "#000000":          # siyah renk = ışık yok
            dimmed = True
        cycling = color_hex == "dongu"
        if (cycling or pixels is not None or self.pixels is not None or levels != self.levels
                or color_hex != self.color or dimmed != self.dimmed or sim != self.sim):
            self.levels, self.color, self.dimmed, self.sim = levels, color_hex, dimmed, sim
            self.pixels = list(pixels) if pixels is not None else None
            self.update()

    def _lit(self, key):
        if self.dimmed:
            return False
        if self.pixels is not None:
            return max(self.pixels[key["i"]]) > 6
        return self.levels[key["col"]] > (5 - key["led_row"])

    def _glow_color(self, key):
        if self.pixels is not None:
            r, g, b = self.pixels[key["i"]]
            m = max(r, g, b, 1)
            c = QColor(int(r * 255 / m), int(g * 255 / m), int(b * 255 / m))
            c.setAlphaF(min(1.0, 0.25 + 0.75 * m / 255))     # sönük tuşlar daha saydam
            return c
        if self.color == "dongu":          # klavyenin renk döngüsü (temsili): bütün tuşlar aynı renkte döner
            return QColor.fromHsvF((time.monotonic() * 0.12) % 1.0, 0.85, 1.0)
        return QColor(self.color) if self.color else palette_color(key["col"])

    # -- şekiller
    def _key_path(self, key, u, ox, oy, inset, radius):
        x, y = ox + key["x"] * u, oy + key["r"] * u
        path = QPainterPath()
        if key["shape"] == "iso_enter":
            e = L.ISO_ENTER
            tx, tw, bx = ox + e["top_x"] * u, e["top_w"] * u, ox + e["bottom_x"] * u
            left, right = tx + inset, tx + tw - inset
            top, bottom = y + inset, y + 2 * u - inset
            step_y, inner_x = y + u - inset, bx + inset
            path.moveTo(left + radius, top)
            path.lineTo(right - radius, top)
            path.quadTo(right, top, right, top + radius)
            path.lineTo(right, bottom - radius)
            path.quadTo(right, bottom, right - radius, bottom)
            path.lineTo(inner_x + radius, bottom)
            path.quadTo(inner_x, bottom, inner_x, bottom - radius)
            path.lineTo(inner_x, step_y + radius)
            path.quadTo(inner_x, step_y, inner_x - radius, step_y)
            path.lineTo(left + radius, step_y)
            path.quadTo(left, step_y, left, step_y - radius)
            path.lineTo(left, top + radius)
            path.quadTo(left, top, left + radius, top)
            path.closeSubpath()
            return path
        path.addRoundedRect(QRectF(x + inset, y + inset, key["w"] * u - 2 * inset, u - 2 * inset), radius, radius)
        return path

    def set_paint_mode(self, on):
        on = bool(on)
        if on != self.paint_mode:
            self.paint_mode = on
            self.hover, self._press, self._band = None, None, None
            self.setCursor(Qt.CrossCursor if on else Qt.PointingHandCursor)
            self.update()

    def set_selected(self, keys):
        keys = set(keys)
        if keys != self.selected:
            self.selected = keys
            self.update()

    def _keys_in(self, rect):
        u, ox, oy = self._geom()
        return [k["i"] for k in L.KEYS if self._key_path(k, u, ox, oy, u * .06, 1).boundingRect().intersects(rect)]

    def _key_at(self, pos):
        u, ox, oy = self._geom()
        for key in L.KEYS:
            if self._key_path(key, u, ox, oy, 0, 1).contains(QPointF(pos)):
                return key
        return None

    # -- çizim
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        u, ox, oy = self._geom()
        m = MARGIN * u
        case = QRectF(ox - m, oy - m, 16 * u + 2 * m, 6 * u + 2 * m)
        lit = [(k, self._glow_color(k)) for k in L.KEYS if self._lit(k)]

        # Kasanın çevresine yayılan ışık: yanan tuşların ortalama rengi, yanan tuş oranıyla
        if lit:
            n = len(lit)
            avg = QColor(int(sum(c.red() for _, c in lit) / n), int(sum(c.green() for _, c in lit) / n),
                         int(sum(c.blue() for _, c in lit) / n))
            share = min(1.0, n / len(L.KEYS) * 1.4)
            p.setPen(Qt.NoPen)
            steps = 7
            for i in range(steps, 0, -1):
                g = QColor(avg)
                g.setAlpha(int(16 * share * (1 - i / (steps + 1)) + 3 * share))
                p.setBrush(g)
                grow = u * GLOW * i / steps
                p.drawRoundedRect(case.adjusted(-grow, -grow, grow, grow), u * .3 + grow, u * .3 + grow)

        # Kasa: koyu gövde, ince açık kenar
        g = QLinearGradient(case.topLeft(), case.bottomLeft())
        g.setColorAt(0, QColor("#1A1B1E"))
        g.setColorAt(1, QColor("#111214"))
        p.setBrush(g)
        p.setPen(QPen(QColor(255, 255, 255, 22), max(1.0, u * .02)))
        p.drawRoundedRect(case, u * .3, u * .3)
        if lit:                                     # kasa kenarında hafif renkli çerçeve
            edge = QColor(avg)
            edge.setAlpha(int(90 * share))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(edge, max(1.0, u * .03)))
            p.drawRoundedRect(case, u * .3, u * .3)
        plate = QRectF(ox - u * .08, oy - u * .08, 16 * u + u * .16, 6 * u + u * .16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0C0D0E"))
        p.drawRoundedRect(plate, u * .12, u * .12)

        # Yanan tuşların altından taşan parıltı
        for key, c in lit:
            k = c.alphaF()
            base = self._key_path(key, u, ox, oy, u * .04, u * .12)
            br = base.boundingRect()
            rg = QRadialGradient(br.center(), max(br.width(), br.height()) * .85)
            c1, c2 = QColor(c), QColor(c)
            c1.setAlpha(int(150 * k))
            c2.setAlpha(0)
            rg.setColorAt(0, c1)
            rg.setColorAt(1, c2)
            p.setBrush(rg)
            p.drawPath(self._key_path(key, u, ox, oy, -u * .08, u * .2))

        # Tuşlar
        colors = dict((k["i"], c) for k, c in lit)
        white = QColor(255, 255, 255)
        for key in L.KEYS:
            path = self._key_path(key, u, ox, oy, u * .06, u * .11)
            br = path.boundingRect()
            c = colors.get(key["i"])
            tg = QLinearGradient(br.topLeft(), br.bottomLeft())
            if c is None:
                tg.setColorAt(0, QColor("#2B2C2F"))
                tg.setColorAt(1, QColor("#222326"))
                p.setPen(QPen(QColor(255, 255, 255, 14), max(1.0, u * .015)))
            else:
                k = c.alphaF()
                dark = QColor("#25262A")
                top = _mix(dark, _mix(c, white, 0.35), k)
                bottom = _mix(dark, c, k)
                tg.setColorAt(0, top)
                tg.setColorAt(1, bottom)
                edge = _mix(QColor("#3A3B3F"), _mix(c, white, 0.55), k)
                p.setPen(QPen(edge, max(1.0, u * .02)))
            p.setBrush(tg)
            p.drawPath(path)
            # üst yüzde hafif parlaklık (tuş kubbesi)
            shine = QLinearGradient(br.topLeft(), br.bottomLeft())
            shine.setColorAt(0, QColor(255, 255, 255, 26 if c is None else 60))
            shine.setColorAt(0.45, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(shine)
            p.drawPath(self._key_path(key, u, ox, oy, u * .1, u * .09))

        if self.paint_mode:
            self._paint_overlay(p, u, ox, oy)

        # Topuz
        kn = L.KNOB
        kr = QRectF(ox + kn["x"] * u, oy + kn["y"] * u - u * .05, kn["d"] * u, kn["d"] * u)
        kg = QRadialGradient(kr.center() - QPointF(kr.width() * .15, kr.height() * .2), kr.width() * .7)
        kg.setColorAt(0, QColor("#3A3B3F"))
        kg.setColorAt(1, QColor("#1C1D20"))
        p.setBrush(kg)
        p.setPen(QPen(QColor(255, 255, 255, 30), max(1.0, u * .02)))
        p.drawEllipse(kr)
        p.end()

    def _paint_overlay(self, p, u, ox, oy):
        """Boyama kipi: seçili tuşlar kehribar çerçeveli, fare altındaki tuş açık çerçeveli, sürükleme dikdörtgeni."""
        amber = QColor(tokens.ACCENT_PRIMARY)
        band = set(self._keys_in(self._band)) if self._band is not None else set()
        p.setBrush(Qt.NoBrush)
        for key in L.KEYS:
            i = key["i"]
            if i in self.selected or i in band:
                p.setPen(QPen(amber, max(1.5, u * .05)))
                p.drawPath(self._key_path(key, u, ox, oy, u * .03, u * .13))
            elif i == self.hover:
                p.setPen(QPen(QColor(255, 255, 255, 170), max(1.2, u * .035)))
                p.drawPath(self._key_path(key, u, ox, oy, u * .03, u * .13))
        if self._band is not None:
            fill = QColor(amber)
            fill.setAlpha(28)
            edge = QColor(amber)
            edge.setAlpha(160)
            p.setBrush(fill)
            p.setPen(QPen(edge, 1, Qt.DashLine))
            p.drawRect(self._band)

    # -- fare
    def mousePressEvent(self, ev):
        if self.paint_mode:
            if ev.button() == Qt.LeftButton:
                self._press = ev.position()
            return
        key = self._key_at(ev.position())
        if key is not None:
            self._down = key["col"]
            self.pressed.emit(self._down, True)

    def mouseMoveEvent(self, ev):
        if not self.paint_mode:
            return
        pos = ev.position()
        if self._press is not None and (ev.buttons() & Qt.LeftButton):
            if self._band is not None or (pos - self._press).manhattanLength() > 5:
                self._band = QRectF(self._press, pos).normalized()
                self.update()
            return
        key = self._key_at(pos)
        h = None if key is None else key["i"]
        if h != self.hover:
            self.hover = h
            self.update()

    def leaveEvent(self, ev):
        if self.hover is not None:
            self.hover = None
            self.update()

    def mouseReleaseEvent(self, ev):
        if self.paint_mode:
            if self._press is None or ev.button() != Qt.LeftButton:
                return
            add = bool(ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier))
            if self._band is not None:
                keys = self._keys_in(self._band)
            else:
                key = self._key_at(self._press)
                keys = [] if key is None else [key["i"]]
            self._press, self._band = None, None
            self.update()
            if keys or not add:
                self.picked.emit(keys, add)
            return
        if self._down is not None:
            self.pressed.emit(self._down, False)
            self._down = None


def accent():
    return QColor(tokens.ACCENT_PRIMARY)
