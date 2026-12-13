"""Akko 5075B Plus (ISO) çizimi: beyaz kasa, beyaz tuşlar, siyah vurgu tuşları ve sağ üstte topuz.
LED'ler tuşların altından (güney yönlü) parlar; ışık tuşun alt kenarında ve çevresinde görünür."""
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core import layout as L
from . import theme

MARGIN = 0.42          # kasa kenarı (u)


def palette_color(col):
    """'Klavyenin renkleri' önizlemesi: sütuna göre gökkuşağı (temsili)."""
    return QColor.fromHsvF((col / 16.0) * 0.86 % 1.0, 0.82, 1.0)


class KeyboardView(QWidget):
    pressed = Signal(int, bool)          # sütun, basıldı mı

    def __init__(self, parent=None):
        super().__init__(parent)
        self.levels = [0] * 16
        self.color = None
        self.dimmed = False
        self.sim = False
        self.pixels = None          # tuş başına renk (AkkoRGB temsili canlandırması); varsa sütunlar yerine bu çizilir
        self._down = None
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setMinimumSize(620, 250)
        self.setCursor(Qt.PointingHandCursor)

    # -- boyut
    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return int(w * (6 + 2 * MARGIN) / (16 + 2 * MARGIN))

    def sizeHint(self):
        return QSize(980, self.heightForWidth(980))

    def _geom(self):
        w, h = self.width(), self.height()
        u = min(w / (16 + 2 * MARGIN), h / (6 + 2 * MARGIN))
        ox = (w - u * (16 + 2 * MARGIN)) / 2 + MARGIN * u
        oy = (h - u * (6 + 2 * MARGIN)) / 2 + MARGIN * u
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
    def _key_path(self, key, u, ox, oy, inset_l, inset_t, inset_r, inset_b, radius):
        x, y = ox + key["x"] * u, oy + key["r"] * u
        path = QPainterPath()
        if key["shape"] == "iso_enter":
            # Tek parça L şekli: üst kısım geniş, alt kısım daha dar ve sağa yaslı
            e = L.ISO_ENTER
            tx, tw, bx = ox + e["top_x"] * u, e["top_w"] * u, ox + e["bottom_x"] * u
            left, right = tx + inset_l, tx + tw - inset_r
            top, bottom = y + inset_t, y + 2 * u - inset_b
            step_y, inner_x = y + u - inset_b, bx + inset_l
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
        r = QRectF(x + inset_l, y + inset_t, key["w"] * u - inset_l - inset_r, u - inset_t - inset_b)
        path.addRoundedRect(r, radius, radius)
        return path

    def _key_at(self, pos):
        u, ox, oy = self._geom()
        for key in L.KEYS:
            if self._key_path(key, u, ox, oy, 0, 0, 0, 0, 1).contains(QPointF(pos)):
                return key
        return None

    # -- çizim
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        u, ox, oy = self._geom()
        m = MARGIN * u

        # Kasa: gölge, beyaz alüminyum gövde, simülasyonda sarı çerçeve
        case = QRectF(ox - m, oy - m, 16 * u + 2 * m, 6 * u + 2 * m)
        p.setPen(Qt.NoPen)
        for i, a in enumerate((26, 18, 10)):
            p.setBrush(QColor(0, 0, 0, a))
            p.drawRoundedRect(case.adjusted(-i * 2, u * .08 - i, i * 2, u * .14 + i * 2), u * .42, u * .42)
        g = QLinearGradient(case.topLeft(), case.bottomLeft())
        g.setColorAt(0, QColor("#f4f4f7"))
        g.setColorAt(1, QColor("#dedee5"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#c9c9d2"), max(1.0, u * .02)))
        p.drawRoundedRect(case, u * .38, u * .38)
        if self.sim:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(theme.GOLD), max(2.0, u * .05)))
            p.drawRoundedRect(case.adjusted(-u * .08, -u * .08, u * .08, u * .08), u * .44, u * .44)
        # tuş yuvası (plaka gölgesi)
        plate = QRectF(ox - u * .06, oy - u * .06, 16 * u + u * .12, 6 * u + u * .12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#cfcfd8"))
        p.drawRoundedRect(plate, u * .12, u * .12)

        # Işık: tuşların altından taşan parıltı
        for key in L.KEYS:
            if not self._lit(key):
                continue
            c = self._glow_color(key)
            k = c.alphaF()
            base = self._key_path(key, u, ox, oy, u * .02, u * .04, u * .02, u * .02, u * .1)
            br = base.boundingRect()
            rg = QRadialGradient(QPointF(br.center().x(), br.bottom() - u * .1), max(br.width(), u) * .75)
            c1, c2 = QColor(c), QColor(c)
            c1.setAlpha(int(235 * k))
            c2.setAlpha(0)
            rg.setColorAt(0, c1)
            rg.setColorAt(1, c2)
            p.setBrush(rg)
            p.drawPath(self._key_path(key, u, ox, oy, -u * .1, -u * .02, -u * .1, -u * .16, u * .16))

        # Tuşlar
        small = QFont(theme.BODY_FONT)
        small.setPixelSize(max(7, int(u * .17)))
        small.setWeight(QFont.Weight.DemiBold)
        big = QFont(theme.BODY_FONT)
        big.setPixelSize(max(8, int(u * .24)))
        big.setWeight(QFont.Weight.DemiBold)
        for key in L.KEYS:
            lit = self._lit(key)
            dark = key["dark"]
            side = QColor("#25252b") if dark else QColor("#d6d6de")
            top_a = QColor("#34343c") if dark else QColor("#ffffff")
            top_b = QColor("#2a2a31") if dark else QColor("#f1f1f5")
            # yan yüz
            p.setPen(Qt.NoPen)
            p.setBrush(side)
            p.drawPath(self._key_path(key, u, ox, oy, u * .03, u * .03, u * .03, u * .03, u * .1))
            # alt kenarda LED ışığı
            if lit:
                c = self._glow_color(key)
                c.setAlpha(int(210 * c.alphaF()))
                p.setBrush(c)
                p.drawPath(self._key_path(key, u, ox, oy, u * .08, u * .62, u * .08, u * .03, u * .08))
            # üst yüz
            top = self._key_path(key, u, ox, oy, u * .1, u * .06, u * .1, u * .2, u * .09)
            tg = QLinearGradient(top.boundingRect().topLeft(), top.boundingRect().bottomLeft())
            tg.setColorAt(0, top_a)
            tg.setColorAt(1, top_b)
            p.setBrush(tg)
            p.drawPath(top)
            if lit:
                c = self._glow_color(key)
                k = c.alphaF()
                lg = QLinearGradient(top.boundingRect().topLeft(), top.boundingRect().bottomLeft())
                c0, c1 = QColor(c), QColor(c)
                c0.setAlpha(0)
                c1.setAlpha(int((70 if not dark else 90) * k))
                lg.setColorAt(0.35, c0)
                lg.setColorAt(1, c1)
                p.setBrush(lg)
                p.drawPath(top)
            # yazılar
            tr = top.boundingRect().adjusted(u * .08, u * .05, -u * .07, -u * .04)
            if key["shape"] == "iso_enter":
                tr = QRectF(tr.x() + u * .2, tr.y(), tr.width() - u * .2, u * .55)
            p.setPen(QColor("#f2f2f5") if dark else QColor("#3a3a44"))
            label = key["label"]
            if key["shift"]:
                p.setFont(big)
                p.drawText(tr, Qt.AlignLeft | Qt.AlignTop, key["shift"])
                p.drawText(tr, Qt.AlignLeft | Qt.AlignBottom, label)
            elif len(label) == 1 and label.isalpha():
                p.setFont(big)
                p.drawText(tr, Qt.AlignLeft | Qt.AlignTop, label)
            elif label in ("↑", "↓", "←", "→", "↵"):
                p.setFont(big)
                p.drawText(tr, Qt.AlignCenter if label != "↵" else Qt.AlignRight | Qt.AlignTop, label)
            elif label:
                p.setFont(small if len(label) > 1 else big)
                align = Qt.AlignCenter if dark and len(label) > 3 else Qt.AlignLeft | Qt.AlignTop
                p.drawText(tr, align, label)
            if key["alt"]:
                p.setFont(small)
                p.drawText(tr, Qt.AlignRight | Qt.AlignBottom, key["alt"])

        # Topuz
        k = L.KNOB
        kr = QRectF(ox + k["x"] * u, oy + k["y"] * u - u * .05, k["d"] * u, k["d"] * u)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(kr.translated(0, u * .06))
        kg = QRadialGradient(kr.center() - QPointF(kr.width() * .15, kr.height() * .2), kr.width() * .7)
        kg.setColorAt(0, QColor("#ffffff"))
        kg.setColorAt(1, QColor("#d8d8e0"))
        p.setBrush(kg)
        p.setPen(QPen(QColor("#c4c4ce"), max(1.0, u * .02)))
        p.drawEllipse(kr)
        p.end()

    # -- fare
    def mousePressEvent(self, ev):
        key = self._key_at(ev.position())
        if key is not None:
            self._down = key["col"]
            self.pressed.emit(self._down, True)

    def mouseReleaseEvent(self, ev):
        if self._down is not None:
            self.pressed.emit(self._down, False)
            self._down = None
