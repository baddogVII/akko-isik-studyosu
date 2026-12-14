"""Ana pencere: klavye önizlemesi, efekt listesi, ayarlar, simülasyon, güncelleme."""
import threading
import time
import webbrowser

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QGradient, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox,
                               QStackedWidget, QStyle, QStyleOptionButton, QStylePainter, QTabWidget,
                               QVBoxLayout, QWidget, QCheckBox, QMessageBox)

from .. import APP_TITLE, PREVIEW, VERSION_DETAIL, VERSION_LABEL, __version__
from ..core import updater
from ..core.akko_modes import AKKO, AKKO_NAMES, MODES as AKKO_MODES, key_of as akko_key
from ..core.effects import AMBIENT_KEYS, EFFECT_ANIMS, EFFECT_COLORS, EFFECT_NAMES, EFFECTS
from ..core.settings import CYCLE

ALL_NAMES = dict(EFFECT_NAMES, **AKKO_NAMES)
from . import theme
from .keyboard_view import KeyboardView

STATUS = {
    "bagli": ("Klavyeye bağlı", theme.OK),
    "araniyor": ("Klavye aranıyor. Kablo takılı ve Cloud Driver kapalı olmalı.", theme.WARN),
    "durduruldu": ("Durduruldu. Klavye kendi ışığında.", theme.MUTED),
    "demo": ("Deneme modu. Klavye bağlı değil.", theme.LEGEND),
    "duraklatildi": ("Duraklatıldı. Klavye şu an önizleme sürümünde.", theme.MUTED),
}
PRESETS = [("Kırmızı", "#ff2a2a"), ("Turuncu", "#ff4a1c"), ("Sarı", "#ffc21a"), ("Yeşil", "#2ee06a"),
           ("Turkuaz", "#18d6e0"), ("Mavi", "#2f7bff"), ("Mor", "#9b5cff"), ("Pembe", "#ff4fa3")]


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


DEFAULT_SWATCH = {}      # efekt -> renk düğmesindeki noktanın varsayılan rengi (renk seçilmemişken)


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


def _swatch_grid(on_pick, on_custom):
    """Hazır renkler + "başka renk" düğmesi. (widget, {hex: düğme}, özel düğme) döndürür."""
    sw = QGridLayout()
    sw.setSpacing(8)
    swatches = {}
    for i, (name, hex_) in enumerate(PRESETS):
        b = QPushButton()
        b.setFixedSize(26, 26)
        b.setToolTip(name)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False, h=hex_: on_pick(h))
        swatches[hex_] = b
        sw.addWidget(b, i // 5, i % 5)
    custom = QPushButton()
    custom.setFixedSize(26, 26)
    custom.setToolTip("Başka bir renk")
    custom.setCursor(Qt.PointingHandCursor)
    custom.clicked.connect(on_custom)
    sw.addWidget(custom, 1, 3)
    w = QWidget()
    w.setLayout(sw)
    return w, swatches, custom


def _paint_swatches(swatches, custom, cur):
    """Seçili rengi çerçeveler; hazır olmayan bir renk seçiliyse "başka renk" düğmesi o renge boyanır."""
    is_preset = False
    for hex_, b in swatches.items():
        on = hex_ == cur
        is_preset |= on
        b.setStyleSheet("QPushButton{background:%s;border-radius:13px;border:2px solid %s;padding:0}"
                        % (hex_, theme.TEXT if on else theme.PLATE))
    custom_on = bool(cur) and cur.startswith("#") and not is_preset
    bg = cur if custom_on else ("qconicalgradient(cx:0.5, cy:0.5, angle:0, stop:0 #ff4a4a, stop:0.2 #ffd24a,"
                                " stop:0.4 #4aff7a, stop:0.6 #4ad8ff, stop:0.8 #7a4aff, stop:1 #ff4a4a)")
    custom.setStyleSheet("QPushButton{background:%s;border-radius:13px;border:2px solid %s;padding:0}"
                         % (bg, theme.TEXT if custom_on else theme.PLATE))


def _h2(text):
    lb = QLabel(text)
    lb.setObjectName("h2")
    return lb


def _small(text, name="note"):
    lb = QLabel(text)
    lb.setObjectName(name)
    lb.setWordWrap(True)
    return lb


class MainWindow(QMainWindow):
    quit_requested = Signal()

    def __init__(self, controller, background=False):
        super().__init__()
        self.c = controller
        self.background = background
        self._seen_version = -1
        self._last_status = None
        self._last_tags = None
        self._tray_hint_shown = False
        self.update_state = {"state": "idle", "info": None, "progress": 0.0, "error": ""}
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(theme.app_icon())
        self.resize(1120, 900)
        self.setMinimumSize(760, 600)
        self._build()
        self._pending = QTimer(self, singleShot=True, interval=150)
        self._pending.timeout.connect(self._flush_sliders)
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.tick()
        if self.c.settings.get("auto_update", True) and not PREVIEW:
            QTimer.singleShot(3000, lambda: self.check_updates(silent=True))

    # ------------------------------------------------------------------ yapı
    def _build(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("content")
        scroll.setWidget(content)
        self.setCentralWidget(scroll)
        root = QVBoxLayout(content)
        root.setContentsMargins(26, 20, 26, 24)
        root.setSpacing(14)

        # Başlık satırı
        head = QHBoxLayout()
        head.setSpacing(14)
        title = QLabel(APP_TITLE)
        title.setObjectName("title")
        ver = QLabel(VERSION_LABEL)
        ver.setToolTip(VERSION_DETAIL)
        ver.setObjectName("version")
        head.addWidget(title)
        head.addWidget(ver, 0, Qt.AlignBottom)
        head.addSpacing(10)
        self.dot = QLabel()
        self.dot.setFixedSize(9, 9)
        self.status_text = ElidedLabel()
        self.status_text.setObjectName("muted")
        self.status_text.setMinimumWidth(80)        # uzun durum yazısı pencereyi genişletmesin, kısalsın
        self.status_text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        head.addWidget(self.dot)
        head.addWidget(self.status_text)
        head.addStretch(1)
        self.sim_switch = ToggleSwitch("Simülasyon")
        self.sim_switch.setToolTip("Değişiklikleri önce ekrandaki klavyede dene")
        self.sim_switch.toggled.connect(lambda on: self.c.update({"sim_on": on}))
        head.addWidget(self.sim_switch)
        self.power = QPushButton()
        self.power.setObjectName("power")
        self.power.clicked.connect(lambda: self.c.update({"enabled": not self.c.settings["enabled"]}))
        head.addWidget(self.power)
        root.addLayout(head)

        # Sekmeler: Efektler (klavye, efekt listesi, efekt ayarları) ve Ayarlar (genel, güncelleme)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        effects_page = QWidget()
        el = QVBoxLayout(effects_page)
        el.setContentsMargins(0, 14, 0, 0)
        el.setSpacing(14)
        general_page = QWidget()
        gp = QVBoxLayout(general_page)
        gp.setContentsMargins(0, 10, 0, 0)
        self.settings_tabs = QTabWidget()
        self.settings_tabs.setObjectName("subtabs")
        self.settings_tabs.setDocumentMode(True)
        gp.addWidget(self.settings_tabs)
        genel = QWidget()
        gwrap = QHBoxLayout(genel)
        gwrap.setContentsMargins(0, 16, 0, 0)
        gcol = QWidget()
        gcol.setMaximumWidth(560)
        gl = QVBoxLayout(gcol)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(8)
        gwrap.addWidget(gcol, 1, Qt.AlignTop)
        gwrap.addStretch(0)
        self.settings_tabs.addTab(genel, "Genel")
        deney = QWidget()
        dwrap = QHBoxLayout(deney)
        dwrap.setContentsMargins(0, 16, 0, 0)
        dcol = QWidget()
        dcol.setMaximumWidth(560)
        dl = QVBoxLayout(dcol)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(8)
        dwrap.addWidget(dcol, 1, Qt.AlignTop)
        dwrap.addStretch(0)
        self.settings_tabs.addTab(deney, "Deneysel")
        self.tabs.addTab(effects_page, "Efektler")
        self.tabs.addTab(general_page, "Ayarlar")
        root.addWidget(self.tabs)

        # Simülasyon çubuğu
        self.simbar = QFrame()
        self.simbar.setObjectName("simbar")
        sb = QHBoxLayout(self.simbar)
        sb.setContentsMargins(16, 10, 12, 10)
        self.sim_text = QLabel()
        self.sim_text.setWordWrap(True)
        sb.addWidget(self.sim_text, 1)
        self.btn_reset = QPushButton("Vazgeç")
        self.btn_reset.clicked.connect(self.c.reset_sim)
        self.btn_apply = QPushButton("Klavyeye uygula")
        self.btn_apply.setObjectName("primary")
        self.btn_apply.clicked.connect(self.c.apply_sim)
        sb.addWidget(self.btn_reset)
        sb.addWidget(self.btn_apply)
        el.addWidget(self.simbar)

        # Klavye
        self.kb = KeyboardView()
        self.kb.pressed.connect(self.c.key_event)
        el.addWidget(self.kb)
        self.hint = _small("", "hint")
        el.addWidget(self.hint)

        # Bölümler: CustomRGB (uygulamanın efektleri) ve AkkoRGB (klavyenin kendi animasyonları).
        # Her bölümde iki sütun; seçilen efektin ayrıntıları kendi satırının altında açılır.
        seg = QHBoxLayout()
        seg.setSpacing(8)
        self.seg_btns = {}
        for sec, label in (("custom", "CustomRGB"), ("akko", "AkkoRGB")):
            b = QPushButton(label)
            b.setObjectName("segment")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=sec: self._pick_section(x))
            seg.addWidget(b)
            self.seg_btns[sec] = b
        seg.addSpacing(10)
        self.section_note = _small("", "muted")
        seg.addWidget(self.section_note, 1)
        el.addLayout(seg)
        self.stack = QStackedWidget()
        self.cards = {}
        self.columns = {}
        self.groups = {}
        self.descs = {}
        page = QWidget()
        lower = QHBoxLayout(page)
        lower.setContentsMargins(0, 4, 0, 0)
        lower.setSpacing(30)
        for group, title_ in (("tepki", "Tuşa basınca"), ("kendi", "Kendi kendine")):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(_h2(title_))
            col.addSpacing(6)
            for key, name, desc, _, g in EFFECTS:
                if g != group:
                    continue
                card = EffectCard(key, name)
                card.clicked.connect(lambda k: self.c.change({"effect": k}))
                self.cards[key] = card
                self.groups[key] = ("custom", group)
                self.descs[key] = desc
                col.addWidget(card)
            col.addStretch(1)
            self.columns[("custom", group)] = col
            lower.addLayout(col, 1)
        self.stack.addWidget(page)

        apage = QWidget()
        ah = QHBoxLayout(apage)
        ah.setContentsMargins(0, 4, 0, 0)
        acolw = QWidget()
        acolw.setMaximumWidth(520)
        self.akko_col = QVBoxLayout(acolw)
        self.akko_col.setContentsMargins(0, 0, 0, 0)
        self.akko_col.setSpacing(8)
        boxes = QHBoxLayout()
        boxes.setSpacing(16)
        self.akko_boxes = {}
        for group, title_ in (("kendi", "Kendi kendine"), ("tepki", "Tuşa basınca")):
            bcol = QVBoxLayout()
            bcol.setSpacing(6)
            bcol.addWidget(_h2(title_))
            box = QComboBox()
            box.setMaxVisibleItems(20)
            box.addItem("Seç…", None)
            for m in AKKO_MODES:
                if m[4] != group:
                    continue
                k = akko_key(m[0])
                self.groups[k] = ("akko", group)
                self.descs[k] = m[2]
                if AKKO[k]["off"]:
                    box.addItem(m[1] + " (şimdilik kapalı)", None)
                    box.model().item(box.count() - 1).setEnabled(False)
                else:
                    box.addItem(m[1], k)
            box.activated.connect(lambda i, b=box: b.itemData(i) and self.c.change({"effect": b.itemData(i)}))
            bcol.addWidget(box)
            boxes.addLayout(bcol, 1)
            self.akko_boxes[group] = box
        self.akko_col.addLayout(boxes)
        self.akko_col.addSpacing(4)
        ah.addWidget(acolw, 1, Qt.AlignTop)
        ah.addStretch(1)
        self.stack.addWidget(apage)
        self._last = {"custom": "gokkusagi", "akko": akko_key(AKKO_MODES[0][0])}
        self._details_for = None
        self._section = None
        self._shown_effect = None

        settings = QFrame()
        settings.setObjectName("details")
        self.details = settings
        sl = QVBoxLayout(settings)
        sl.setContentsMargins(15, 4, 16, 14)
        sl.setSpacing(8)
        self.effect_desc = _small("", "effDesc")
        sl.addWidget(self.effect_desc)
        sl.addSpacing(2)
        self.anim_label = QLabel("Animasyon")
        sl.addWidget(self.anim_label)
        self.anim_box = QComboBox()
        self.anim_box.currentIndexChanged.connect(self._anim_changed)
        sl.addWidget(self.anim_box)

        self.color_label = QLabel("Renk")
        sl.addWidget(self.color_label)
        pills = QHBoxLayout()
        pills.setSpacing(8)
        self.btn_palette = RainbowButton("Işıltı")
        self.btn_palette.setObjectName("palette")
        self.btn_palette.setCheckable(True)
        self.btn_palette.setToolTip("Klavyenin kendi renkleri (gökkuşağı)")
        self.btn_palette.clicked.connect(lambda: self.set_color(None))
        self.btn_cycle = QPushButton("Renk döngüsü")
        self.btn_cycle.setObjectName("palette")
        self.btn_cycle.setCheckable(True)
        self.btn_cycle.setToolTip("Klavye renkleri kendisi sürekli döndürür")
        self.btn_cycle.clicked.connect(lambda: self.set_color(CYCLE))
        self.btn_single = QPushButton("Renk")
        self.btn_single.setObjectName("palette")
        self.btn_single.setCheckable(True)
        self.btn_single.setToolTip("Tek renk seç")
        self.btn_single.clicked.connect(self.pick_color)
        pills.addWidget(self.btn_palette)
        pills.addWidget(self.btn_cycle)
        pills.addWidget(self.btn_single)
        pills.addStretch(1)
        sl.addLayout(pills)
        self.color_note = _small("")
        sl.addWidget(self.color_note)
        sl.addSpacing(8)

        self.sliders = {}
        for key, label, lo, hi in (("speed", "Hız", 30, 250), ("intensity", "Yoğunluk", 40, 150)):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addStretch(1)
            out = QLabel()
            out.setObjectName("muted")
            row.addWidget(out)
            sl.addLayout(row)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.valueChanged.connect(lambda v, k=key, o=out: (o.setText("%d%%" % v), self._pending.start()))
            sl.addWidget(s)
            self.sliders[key] = (s, out)
        self.btn_reset_effect = QPushButton("Bu efekti varsayılana döndür")
        self.btn_reset_effect.clicked.connect(lambda: self.c.reset_effect())
        sl.addWidget(self.btn_reset_effect, 0, Qt.AlignLeft)

        # AkkoRGB ayrıntıları
        ad = QFrame()
        ad.setObjectName("details")
        self.akko_details = ad
        al = QVBoxLayout(ad)
        al.setContentsMargins(15, 4, 16, 14)
        al.setSpacing(8)
        self.akko_desc = _small("", "effDesc")
        al.addWidget(self.akko_desc)
        al.addSpacing(2)
        self.akko_sub_label = QLabel("Alt mod")
        al.addWidget(self.akko_sub_label)
        self.akko_sub = QComboBox()
        self.akko_sub.currentIndexChanged.connect(
            lambda i: i >= 0 and self.c.set_akko({"sub": self.akko_sub.itemData(i)}))
        al.addWidget(self.akko_sub)
        self.akko_color_label = QLabel("Renk")
        al.addWidget(self.akko_color_label)
        apills = QHBoxLayout()
        apills.setSpacing(8)
        self.btn_isilti = RainbowButton("Işıltı")
        self.btn_isilti.setObjectName("palette")
        self.btn_isilti.setCheckable(True)
        self.btn_isilti.setToolTip("Klavyenin kendi renkleri (gökkuşağı)")
        self.btn_isilti.clicked.connect(lambda: self.c.set_akko({"isilti": True}))
        self.btn_akko_color = QPushButton("Renk")
        self.btn_akko_color.setObjectName("palette")
        self.btn_akko_color.setCheckable(True)
        self.btn_akko_color.setToolTip("Tek renk seç")
        self.btn_akko_color.clicked.connect(self.pick_akko_color)
        apills.addWidget(self.btn_isilti)
        apills.addWidget(self.btn_akko_color)
        apills.addStretch(1)
        al.addLayout(apills)
        al.addSpacing(8)
        self._akko_pending = QTimer(self, singleShot=True, interval=200)
        self._akko_pending.timeout.connect(
            lambda: self.c.set_akko({k: s_.value() for k, (s_, _o, _l) in self.akko_sliders.items()}))
        self.akko_sliders = {}
        for key, label in (("speed", "Hız"), ("bright", "Parlaklık")):
            row = QHBoxLayout()
            lb = QLabel(label)
            row.addWidget(lb)
            row.addStretch(1)
            out = QLabel()
            out.setObjectName("muted")
            row.addWidget(out)
            al.addLayout(row)
            sld = QSlider(Qt.Horizontal)
            sld.setRange(0, 4)
            sld.setPageStep(1)
            sld.valueChanged.connect(lambda v, o=out: (o.setText("%d / 4" % v), self._akko_pending.start()))
            al.addWidget(sld)
            self.akko_sliders[key] = (sld, out, lb)
        self.btn_reset_akko = QPushButton("Bu modu varsayılana döndür")
        self.btn_reset_akko.clicked.connect(lambda: self.c.reset_akko())
        al.addWidget(self.btn_reset_akko, 0, Qt.AlignLeft)
        self.akko_empty = _small("Şu an klavyede bir CustomRGB efekti açık. Listelerden bir mod seçince klavyede açılır.")
        self.akko_col.addWidget(self.akko_empty)
        self.akko_col.addWidget(self.akko_details)
        self.akko_col.addStretch(1)
        al.addWidget(_small("Bu animasyonu klavye kendisi çizer; ekrandaki klavyede gördüğün temsili bir canlandırma. "
                            "Ayar klavyenin belleğine kaydedilmez, uygulama kapanınca klavye eski ışığına döner."))
        gl.addWidget(_h2("Ekran koruyucu ve açılış"))

        self.idle_on = QCheckBox("Bilgisayar boştayken ekran koruyucuya geç")
        self.idle_on.toggled.connect(lambda on: self.c.update({"idle_on": on}))
        gl.addWidget(self.idle_on)
        idle_row = QHBoxLayout()
        idle_row.setContentsMargins(24, 0, 0, 0)
        self.idle_min = QSpinBox()
        self.idle_min.setRange(1, 60)
        self.idle_min.valueChanged.connect(lambda v: self.c.update({"idle_min": v}))
        idle_row.addWidget(self.idle_min)
        idle_row.addWidget(_small("dakika sonra", "muted"))
        self.idle_effect = QComboBox()
        for k in AMBIENT_KEYS:
            self.idle_effect.addItem(EFFECT_NAMES[k], k)
        self.idle_effect.currentIndexChanged.connect(
            lambda i: self.c.update({"idle_effect": self.idle_effect.itemData(i)}))
        idle_row.addWidget(self.idle_effect)
        idle_row.addStretch(1)
        gl.addLayout(idle_row)
        self.autostart = QCheckBox("Windows açılınca arka planda başlat")
        self.autostart.toggled.connect(lambda on: self.c.update({"autostart": on}))
        gl.addWidget(self.autostart)
        gl.addSpacing(10)

        gl.addWidget(_h2("Güncelleme"))
        self.update_text = _small("")
        gl.addWidget(self.update_text)
        urow = QHBoxLayout()
        self.btn_check = QPushButton("Güncellemeleri denetle")
        self.btn_check.clicked.connect(lambda: self.check_updates(silent=False))
        self.btn_update = QPushButton("Güncelle")
        self.btn_update.setObjectName("primary")
        self.btn_update.clicked.connect(self.start_update)
        urow.addWidget(self.btn_check)
        urow.addWidget(self.btn_update)
        urow.addStretch(1)
        gl.addLayout(urow)
        self.auto_update = QCheckBox("Açılışta yeni sürümü denetle")
        self.auto_update.toggled.connect(lambda on: self.c.update({"auto_update": on}))
        gl.addWidget(self.auto_update)
        if PREVIEW:                         # önizleme kendini güncellemez, Windows açılışına eklenmez
            for w in (self.autostart, self.auto_update, self.btn_check, self.btn_update):
                w.hide()
        gl.addSpacing(10)

        self.btn_reset_all = QPushButton("Tüm ayarları varsayılana döndür")
        self.btn_reset_all.clicked.connect(self.confirm_reset_all)
        gl.addWidget(self.btn_reset_all, 0, Qt.AlignLeft)
        gl.addSpacing(10)
        gl.addWidget(_h2("Klavyenin kendi ışık ayarı"))
        self.own_mode = _small("")
        gl.addWidget(self.own_mode)
        gl.addSpacing(10)
        gl.addWidget(_small("Bu program klavyenin belleğine yazmaz, her şey canlı çizilir."))
        gl.addWidget(_small("Cloud Driver açıkken klavyeye bağlanamaz. Önce onu tamamen kapat."))
        self.close_note = _small("")
        gl.addWidget(self.close_note)
        gl.addStretch(1)

        # Deneysel
        dl.addWidget(_h2("Hızlı renk komutu"))
        dl.addWidget(_small("Cloud Driver'ın Işık Gölgesi modunda kullandığı komut. Bütün klavyenin rengini anında "
                            "değiştirir ve belleğe yazmaz. Test yaklaşık 20 saniye sürer: kırmızı, yeşil, mavi; "
                            "yumuşak renk geçişi; beyaz nefes; 3 kez kırmızı yanıp sönme. "
                            "Her adımı klavyede görüp görmediğini not et."))
        self.btn_fast = QPushButton("Hızlı renk testini başlat")
        self.btn_fast.clicked.connect(lambda: self.c.start_experiment("hizli"))
        dl.addWidget(self.btn_fast, 0, Qt.AlignLeft)
        dl.addSpacing(12)
        dl.addWidget(_h2("Soldan sağa dolan satırlar (Kesişme)"))
        dl.addWidget(_small("Müzik modunun Kesişme alt modu: 6 satırın her biri soldan sağa dolabiliyor, en fazla ilk "
                            "10 tuşa kadar. Test yaklaşık 24 saniye sürer ve 4 adımdan oluşur; ekranda her adımda ne "
                            "beklendiği yazar. Klavyede gördüğün beklenenden farklıysa not et."))
        self.btn_kesisme = QPushButton("Kesişme testini başlat")
        self.btn_kesisme.clicked.connect(lambda: self.c.start_experiment("kesisme"))
        dl.addWidget(self.btn_kesisme, 0, Qt.AlignLeft)
        dl.addSpacing(12)
        dl.addWidget(_h2("Dalga'nın yönleri"))
        dl.addWidget(_small("AkkoRGB Dalga modunun 4 alt modunu sırayla 6'şar saniye açar. Cloud Driver'da yalnızca "
                            "Aşağı ve Yukarı var; diğer ikisinin soldan sağa ya da sağdan sola akıp akmadığını öğrenmek "
                            "için. Her adımda dalganın hangi yöne aktığını not et. Test yaklaşık 24 saniye sürer."))
        self.btn_dalga = QPushButton("Dalga yön testini başlat")
        self.btn_dalga.clicked.connect(lambda: self.c.start_experiment("dalga"))
        dl.addWidget(self.btn_dalga, 0, Qt.AlignLeft)
        dl.addSpacing(12)
        dl.addWidget(_h2("Klavyeye animasyon yükleme (25. mod)"))
        dl.addWidget(_small("Başka bir Akko/MonsGeek ailesinde 25. mod, klavyenin belleğine yüklenen bir animasyonu "
                            "oynatıyor. Bu test bir yılan animasyonunu (39 kare) aynı yöntemle yükler ve 25. modu açar. "
                            "Bu klavyede çalışıp çalışmadığı bilinmiyor. Yükleme klavyenin kalıcı belleğine yazar; "
                            "sık tekrarlama. 90 saniye oynatılır, sonra seçili efekte dönülür."))
        self.btn_gif = QPushButton("Yılan animasyonunu yükle ve dene")
        self.btn_gif.clicked.connect(self._confirm_gif)
        dl.addWidget(self.btn_gif, 0, Qt.AlignLeft)
        dl.addSpacing(12)
        self.exp_text = _small("Şu an çalışan bir test yok.")
        dl.addWidget(self.exp_text)
        self.btn_exp_stop = QPushButton("Testi durdur")
        self.btn_exp_stop.clicked.connect(self.c.stop_experiment)
        dl.addWidget(self.btn_exp_stop, 0, Qt.AlignLeft)
        dl.addSpacing(12)
        dl.addWidget(_small("Testler klavye bağlıyken çalışır. Klavye bağlı değilse renkler yalnızca ekrandaki "
                            "klavyede görünür."))
        dl.addStretch(1)

        el.addWidget(self.stack)
        el.addStretch(1)
        root.addStretch(1)

    # ------------------------------------------------------------------ eylemler
    def set_color(self, hex_):
        v = self.c.view()
        colors = dict(v.get("colors") or {})
        if hex_:
            colors[v["effect"]] = hex_
        else:
            colors.pop(v["effect"], None)
        self.c.change({"colors": colors})

    def pick_color(self):
        v = self.c.view()
        cur = (v.get("colors") or {}).get(v["effect"]) or ""
        start = QColor(cur if cur.startswith("#") else "#ff4a1c")
        col = QColorDialog.getColor(start, self, "Renk seç")
        if col.isValid():
            self.set_color(col.name())
        else:
            self.refresh()                      # vazgeçildi: düğmenin işaretini eski haline getir

    def pick_akko_color(self):
        start = QColor(self.c.akko_item()["color"])
        col = QColorDialog.getColor(start, self, "Renk seç")
        if col.isValid():
            self.c.set_akko({"isilti": False, "color": col.name()})
        else:
            self.refresh()                      # vazgeçildi: düğmenin işaretini eski haline getir

    def _confirm_gif(self):
        r = QMessageBox.question(
            self, "Animasyon yükleme",
            "Bu deneme, Cloud Driver'ın bu klavyede hiç kullanmadığı bir komutla klavyenin kalıcı belleğine bir "
            "animasyon yazacak. Başka modellerde çalışıyor; bu klavyede ne olacağı bilinmiyor (büyük ihtimalle "
            "ya çalışır ya da yok sayılır). Devam edilsin mi?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            self.c.start_experiment("gif")

    def _pick_section(self, sec):
        """Bölüm düğmesi: yalnızca o bölümün listesini gösterir; klavyedeki efekt, listeden seçilince değişir."""
        self._show_section(sec)

    def _show_section(self, sec):
        self._section = sec
        self.stack.setCurrentIndex(0 if sec == "custom" else 1)
        for k, b in self.seg_btns.items():
            b.setChecked(k == sec)
        self.section_note.setText(
            "Uygulamanın çizdiği efektler." if sec == "custom" else
            "Klavyenin kendi animasyonları. Klavye kendisi çizer, uygulama kapanınca eski ışığına döner.")

    def _flush_sliders(self):
        v = self.c.view()
        per = {k: dict(c) for k, c in (v.get("per") or {}).items()}
        item = dict(per.get(v["effect"], {}))
        item.update({k: s.value() / 100.0 for k, (s, _) in self.sliders.items()})
        per[v["effect"]] = item
        self.c.change({"per": per})

    def _anim_changed(self, i):
        if i < 0:
            return
        v = self.c.view()
        per = {k: dict(c) for k, c in (v.get("per") or {}).items()}
        item = dict(per.get(v["effect"], {}))
        item.update({k: s.value() / 100.0 for k, (s, _) in self.sliders.items()})
        item["anim"] = self.anim_box.itemData(i)
        per[v["effect"]] = item
        self.c.change({"per": per})

    def confirm_reset_all(self):
        box = QMessageBox(self)
        box.setWindowTitle("Tüm ayarları varsayılana döndür")
        box.setText("Bütün efektlerin hız, yoğunluk ve renk ayarları ile ekran koruyucu ayarı sıfırlanacak. "
                    "Klavye Gökkuşağı efektine döner.")
        box.setIcon(QMessageBox.Question)
        ok = box.addButton("Varsayılana döndür", QMessageBox.AcceptRole)
        box.addButton("Vazgeç", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is ok:
            self.c.reset_all()

    # ------------------------------------------------------------------ güncelleme
    def check_updates(self, silent=False):
        if PREVIEW or self.update_state["state"] in ("checking", "downloading"):
            return
        self.update_state.update(state="checking", silent=silent, error="")

        def work():
            try:
                info = updater.check()
                self.update_state.update(state="available" if info else "none", info=info)
            except Exception as e:  # ağ yok, GitHub cevap vermedi vb.
                self.update_state.update(state="error", error=str(e))

        threading.Thread(target=work, daemon=True).start()

    def start_update(self):
        info = self.update_state.get("info")
        if not info:
            return
        if not updater.can_self_update() or not info.get("asset_url"):
            webbrowser.open(info.get("url") or "https://github.com/" + updater.REPO + "/releases")
            return
        self.update_state.update(state="downloading", progress=0.0)

        def work():
            try:
                path = updater.download(info["asset_url"],
                                        progress=lambda f: self.update_state.update(progress=f))
                self.update_state.update(state="ready", path=path)
            except Exception as e:
                self.update_state.update(state="error", error=str(e))

        threading.Thread(target=work, daemon=True).start()

    def _render_update(self):
        if PREVIEW:
            self.update_text.setText("Bu bir önizleme sürümü, kendini güncellemez. Asıl uygulaman ayrı çalışır; "
                                     "önizlemeyi kapatınca klavyeyi geri alır.")
            return
        u = self.update_state
        st = u["state"]
        info = u.get("info") or {}
        self.btn_check.setEnabled(st not in ("checking", "downloading"))
        self.btn_update.setVisible(st in ("available", "downloading"))
        self.btn_update.setEnabled(st == "available")
        text = {
            "idle": "Kullandığın sürüm: v%s" % __version__,
            "checking": "Yeni sürüm denetleniyor...",
            "none": "Güncelsin. Kullandığın sürüm: v%s" % __version__,
            "available": "Yeni sürüm hazır: v%s (kullandığın v%s)" % (info.get("version", "?"), __version__),
            "downloading": "İndiriliyor: %%%d" % int(u.get("progress", 0) * 100),
            "ready": "Kuruluyor, uygulama yeniden başlayacak...",
            "error": "Denetlenemedi. İnternet bağlantını kontrol et. (%s)" % u.get("error", ""),
        }[st]
        if st == "error" and u.get("silent"):
            text = "Kullandığın sürüm: v%s" % __version__
        if st == "available" and not updater.can_self_update():
            self.btn_update.setText("Sürüm sayfasını aç")
        self.update_text.setText(text)
        if st == "ready" and not u.get("installing"):
            u["installing"] = True
            updater.install_and_restart(u["path"])
            self.quit_requested.emit()

    # ------------------------------------------------------------------ döngü
    def tick(self):
        e = self.c.engine
        s = self.c.settings
        sim = bool(s.get("sim_on"))
        self.kb.set_frame(e.preview, e.color_hex, dimmed=not s["enabled"] and not sim, sim=sim, pixels=e.pixels)
        if e.status != self._last_status:
            self._last_status = e.status
            text, col = STATUS.get(e.status, (e.status, theme.MUTED))
            self.status_text.setText(text)
            self.dot.setStyleSheet("background:%s;border-radius:4px;" % col)
        tags = (e.idle_active, e.active_effect, self.c.view()["effect"], sim)
        if tags != self._last_tags:
            self._last_tags = tags
            for key, card in self.cards.items():
                if e.idle_active and key == e.active_effect:
                    card.set_tag("ekran koruyucu", "idle")
                elif sim and key == s["effect"] and key != self.c.view()["effect"]:
                    card.set_tag("klavyede", "kb")
                else:
                    card.set_tag("", "")
        if self.c.version != self._seen_version:
            self._seen_version = self.c.version
            self.refresh()
        self._render_update()
        exp = self.c.engine.experiment
        if self.exp_text.text() != (self.c.engine.experiment_text or "Şu an çalışan bir test yok."):
            self.exp_text.setText(self.c.engine.experiment_text or "Şu an çalışan bir test yok.")
        self.btn_exp_stop.setEnabled(exp is not None)
        self.btn_fast.setEnabled(exp is None)
        self.btn_kesisme.setEnabled(exp is None)
        self.btn_dalga.setEnabled(exp is None)
        self.btn_gif.setEnabled(exp is None)
        own = self._own_mode_text()
        if own != self.own_mode.text():
            self.own_mode.setText(own)

    def refresh(self):
        s, v = self.c.settings, self.c.view()
        sim = bool(s.get("sim_on"))
        for key, card in self.cards.items():
            card.set_selected(key == v["effect"])
        eff = v["effect"]
        self._last[self.groups[eff][0]] = eff
        if eff != self._shown_effect:                 # seçili efektin bölümünü göster
            self._shown_effect = eff
            self._show_section(self.groups[eff][0])
        if eff in AKKO:
            self._refresh_akko(eff)
            self.akko_details.show()
            self.akko_empty.hide()
            self.details.hide()                       # CustomRGB listesinde seçili efekt yok
            self._details_for = None
        else:
            self._refresh_custom_colors(eff)
            self.akko_details.hide()                  # AkkoRGB listelerinde seçili mod yok
            self.akko_empty.show()
            for box in self.akko_boxes.values():
                box.setCurrentIndex(0)
        cfg = self.c.effect_cfg()
        anims = EFFECT_ANIMS.get(v["effect"]) or []
        self.anim_box.blockSignals(True)
        if [self.anim_box.itemData(i) for i in range(self.anim_box.count())] != [a for a, _ in anims]:
            self.anim_box.clear()
            for a, name in anims:
                self.anim_box.addItem(name, a)
        self.anim_box.setCurrentIndex(max(0, self.anim_box.findData(cfg.get("anim"))))
        self.anim_box.blockSignals(False)
        self.anim_label.setVisible(bool(anims))
        self.anim_box.setVisible(bool(anims))
        for key, (sl, out) in self.sliders.items():
            if not sl.isSliderDown() and not self._pending.isActive():
                sl.blockSignals(True)
                sl.setValue(int(round(cfg[key] * 100)))
                sl.blockSignals(False)
                out.setText("%d%%" % sl.value())
        cur = (v.get("colors") or {}).get(v["effect"])
        if eff not in AKKO:
            self._place_details(eff)
        self.btn_palette.setChecked(cur is None)
        self.btn_cycle.setChecked(cur == CYCLE)
        single = bool(cur) and cur != CYCLE
        self.btn_single.setChecked(single)
        self.btn_single.setIcon(_color_dot(cur if single else (DEFAULT_SWATCH.get(eff) or "#ff4a1c")))
        live = EFFECT_COLORS.get(eff) == "live"
        self.color_note.setText(
            "Her nefeste klavye başka bir renge geçer." if live and cur == CYCLE else
            "Bütün klavye bu renkte aydınlanıp kararır." if live else
            "Renkleri klavye kendisi sürekli döndürür. Önizlemedeki döngü temsilidir." if cur == CYCLE else
            "Çubuklar bu renkte, tek renk çizilir." if cur else
            "Renkleri klavye kendisi seçer, buradaki önizleme renkleri temsilidir.")
        for w, val in ((self.idle_on, s["idle_on"]), (self.autostart, self.c.autostart()),
                       (self.auto_update, s.get("auto_update", True)), (self.sim_switch, sim)):
            w.blockSignals(True)
            w.setChecked(val)
            w.blockSignals(False)
        self.sim_switch.update()
        self.idle_min.blockSignals(True)
        self.idle_min.setValue(s["idle_min"])
        self.idle_min.blockSignals(False)
        self.idle_effect.blockSignals(True)
        self.idle_effect.setCurrentIndex(max(0, self.idle_effect.findData(s["idle_effect"])))
        self.idle_effect.blockSignals(False)
        self.idle_min.setEnabled(s["idle_on"])
        self.idle_effect.setEnabled(s["idle_on"])
        self.power.setText("Işıkları durdur" if s["enabled"] else "Işıkları başlat")
        self.power.setProperty("stopped", not s["enabled"])
        self.power.style().unpolish(self.power)
        self.power.style().polish(self.power)

        self.simbar.setVisible(sim)
        differs = sim and self.c.sim_differs()
        self.btn_apply.setEnabled(differs)
        self.btn_reset.setEnabled(differs)
        self.sim_text.setText(
            ("Denediğin ayarlar yalnızca burada görünüyor. Klavyen %s efektini göstermeye devam ediyor."
             % ALL_NAMES[s["effect"]]) if differs else
            "Efekt, renk, hız ya da yoğunluk seç. Klavyene uygulamadan önce burada görürsün.")
        self.hint.setText("Bu animasyonu klavye kendisi çizer. Ekrandaki klavyede gördüğün temsili bir canlandırma."
                          if eff in AKKO else
                          "Tuşlara tıklayarak ya da klavyende yazarak denediğin efektin tepkisini görebilirsin."
                          if sim else "Gerçek klavyende ne yanıyorsa burada da o yanar. "
                                      "Tuşlara tıklayarak efekti buradan da deneyebilirsin.")
        self.close_note.setText(
            "Pencereyi kapatınca uygulama saatin yanındaki simgede çalışmaya devam eder. "
            "Tamamen kapatmak için simgeye sağ tıklayıp Çıkış'ı seç." if self.background else
            "Pencereyi kapatınca klavye eski ışığına döner.")

    def _place_details(self, key):
        if self._details_for == key:
            return
        for c in self.columns.values():
            c.removeWidget(self.details)
        col = self.columns[self.groups[key]]
        col.insertWidget(col.indexOf(self.cards[key]) + 1, self.details)
        self.details.show()
        self.effect_desc.setText(self.descs[key])
        self._details_for = key

    def _refresh_custom_colors(self, key):
        """Renk seçenekleri efekte göre: hepsi / canlı (döngü + tek renk) / yok."""
        kind = EFFECT_COLORS.get(key, "all")
        self.color_label.setVisible(kind != "none")
        self.btn_palette.setVisible(kind == "all")
        self.btn_cycle.setVisible(kind != "none")
        self.btn_cycle.setText("Her nefeste başka renk" if kind == "live" else "Renk döngüsü")
        for w in (self.btn_single, self.color_note):
            w.setVisible(kind != "none")

    def _refresh_akko(self, key):
        m, it = AKKO[key], self.c.akko_item(key)
        for box in self.akko_boxes.values():
            box.setCurrentIndex(max(0, box.findData(key)))
        self.akko_desc.setText(m["desc"])
        self.akko_sub.blockSignals(True)
        self.akko_sub.clear()
        for val, name in m["subs"]:
            self.akko_sub.addItem(name, val)
        self.akko_sub.setCurrentIndex(max(0, self.akko_sub.findData(it.get("sub"))))
        self.akko_sub.blockSignals(False)
        for w in (self.akko_sub_label, self.akko_sub):
            w.setVisible(bool(m["subs"]))
        for w in (self.akko_color_label, self.btn_isilti, self.btn_akko_color):
            w.setVisible(m["color"])
        self.btn_isilti.setChecked(it["isilti"])
        self.btn_akko_color.setChecked(not it["isilti"])
        self.btn_akko_color.setIcon(_color_dot(it["color"]))
        for k, (sld, out, lb) in self.akko_sliders.items():
            if not sld.isSliderDown() and not self._akko_pending.isActive():
                sld.blockSignals(True)
                sld.setValue(it[k])
                sld.blockSignals(False)
                out.setText("%d / 4" % it[k])
            vis = k != "speed" or m["speed"]
            for w in (sld, out, lb):
                w.setVisible(vis)

    def _own_mode_text(self):
        kb = getattr(self.c.engine, "kb", None)
        p = getattr(kb, "saved", None)
        if not p:
            return ("Klavyeye bağlanınca, uygulama açılmadan önce klavyede seçili olan ışık modunun "
                    "değerleri burada görünür.")
        return ("Mod %d, hız %d, parlaklık %d, seçenek %d (0x%02X), renk %d, %d, %d. "
                "Klavyenin kendi modlarını uygulamaya eklemek için bu satırı paylaşabilirsin."
                % (p[0], p[1], p[2], p[3], p[3], p[4], p[5], p[6]))

    # ------------------------------------------------------------------ pencere
    def show_and_raise(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, ev):
        if self.background:
            ev.ignore()
            self.hide()
            if not self._tray_hint_shown and hasattr(self, "tray"):
                self._tray_hint_shown = True
                self.tray.showMessage(APP_TITLE, "Arka planda çalışmaya devam ediyor. "
                                                 "Tamamen kapatmak için simgeye sağ tıklayıp Çıkış'ı seç.",
                                      theme.app_icon(), 4000)
        else:
            ev.accept()
            self.quit_requested.emit()
