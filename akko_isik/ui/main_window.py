"""Ana pencere (Eclypse): solda menü ve klavye bilgisi, ortada yalnızca klavye, sağda ayar paneli (inspector).

Arayüz klavyeye dokunmaz: değişiklikler bridge.py üzerinden komut olarak arka uca gider (state.py).
Küçük yapı taşları widgets.py'de, güncelleme bölümü updates.py'de, İngilizce adlar strings_en.py'de."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import APP_BRAND, APP_TAG, APP_TITLE, PREVIEW, VERSION_DETAIL, VERSION_LABEL
from ..core.akko_modes import AKKO, MODES as AKKO_MODES, key_of as akko_key
from ..core.effects import AMBIENT_KEYS, EFFECTS
from ..core.settings import CYCLE
from ..core.winsys import SystemLoad
from . import state as UI, strings_en as EN, theme, tokens
from .bridge import Bridge
from .frameless import EdgeResizer, TitleBar
from .keyboard_view import KeyboardView
from .paint_panel import PaintPanel
from .profile_panel import ProfilePanel
from .side_light import SideLightPanel
from .updates import UpdateMixin
from .widgets import BrandMark, ColorPicker, RainbowButton, ToggleSwitch, _h2, _small

PAGES = [("devices", "Devices", "\u25A3"), ("effects", "Effects", "\u2726"), ("profiles", "Profiles", "\u25A4"),
         ("custom", "Custom", "\u270E"), ("settings", "Settings", "\u2699")]
def device_ids_text(info, status):
    """Cihaz kartındaki kimlik satırı: 'ID 1165 · 3151:4015'. Demo ya da bilgi yoksa boş."""
    if status == "demo":
        return ""
    if not info:
        return ""
    vp = "%04X:%04X" % (info["vid"], info["pid"])
    return ("ID %d · %s" % (info["device_id"], vp)) if info.get("device_id") else vp


STATUS_SHORT = {"bagli": ("Connected", theme.OK), "araniyor": ("Not connected", theme.WARN),
                "durduruldu": ("Lights off", theme.MUTED), "demo": ("Demo", theme.MUTED),
                "duraklatildi": ("Paused", theme.MUTED), "uyku": ("Asleep", theme.MUTED)}
SECTIONS = [("custom", "EclypseRGB"), ("akko", "AkkoRGB")]


def _field(text):
    lb = QLabel(text)
    lb.setObjectName("field")
    return lb


def _scroll(widget, transparent=False):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QFrame.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    if transparent:
        sc.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        widget.setObjectName("inspBody")         # yalnız gövde saydam; düğmeler kendi rengini korusun
        widget.setStyleSheet("QWidget#inspBody { background: transparent; }")
    else:
        widget.setObjectName("canvas")
    sc.setWidget(widget)
    return sc


class MainWindow(UpdateMixin, QMainWindow):
    quit_requested = Signal()

    def __init__(self, controller, background=False):
        super().__init__()
        self.c = controller
        self.background = background
        self._seen_version = -1
        self._last_status = None
        self._tray_hint_shown = False
        self._page = None
        self._section = None
        self._insp = None
        self.update_state = {"state": "idle", "info": None, "progress": 0.0, "error": ""}
        if self.c.settings.get("sim_on"):              # simülasyon kaldırıldı: eski ayardan kalmışsa kapat
            self.c.update({"sim_on": False})
        self.bridge = Bridge(controller, self)
        self.bridge.inspector_changed.connect(self._apply_inspector)
        self._load = SystemLoad()
        self.setWindowTitle(APP_TITLE)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)   # Windows çerçevesi yok, kendi başlığımız var
        self.setWindowIcon(theme.app_icon())
        self.resize(1320, 820)
        self.setMinimumSize(980, 600)
        self._build()
        self._resizer = EdgeResizer(self)
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self._load_timer = QTimer(self, interval=1500)
        self._load_timer.timeout.connect(self._update_load)
        self._load_timer.start()
        self._update_load()
        self.go("effects")
        self.tick()
        if self.c.settings.get("auto_update", True) and not PREVIEW:
            QTimer.singleShot(3000, lambda: self.check_updates(silent=True))

    # ================================================================== yapı
    def _build(self):
        outer = QWidget()
        outer.setObjectName("canvas")
        self.setCentralWidget(outer)
        ov = QVBoxLayout(outer)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(0)
        self.titlebar = TitleBar(self, "")
        ov.addWidget(self.titlebar)
        root = QWidget()
        root.setObjectName("canvas")
        ov.addWidget(root, 1)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._build_rail())
        self.center = QStackedWidget()
        self.center.setObjectName("pages")
        self.center.addWidget(self._build_stage())
        self.center.addWidget(self._page_settings())
        h.addWidget(self.center, 1)
        self.inspector = QFrame()
        self.inspector.setObjectName("inspector")
        self.inspector.setFixedWidth(tokens.INSPECTOR_WIDTH)
        il = QVBoxLayout(self.inspector)
        il.setContentsMargins(0, 0, 0, 0)
        self.insp_pages = QStackedWidget()
        self.insp_pages.setStyleSheet("QStackedWidget { background: transparent; }")
        self.insp_pages.addWidget(_scroll(self._build_effect_inspector(), transparent=True))
        self.insp_pages.addWidget(_scroll(self._build_device_inspector(), transparent=True))
        self.paint_panel = PaintPanel(self.c, self.kb)
        self.insp_pages.addWidget(_scroll(self.paint_panel, transparent=True))
        self.profile_panel = ProfilePanel(self.c, self.switch_profile)
        self.insp_pages.addWidget(_scroll(self.profile_panel, transparent=True))
        il.addWidget(self.insp_pages)
        h.addWidget(self.inspector)

    def _build_rail(self):
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(tokens.RAIL_WIDTH)
        v = QVBoxLayout(rail)
        v.setContentsMargins(14, 18, 14, 14)
        v.setSpacing(4)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(BrandMark(28))
        name = QLabel(APP_BRAND)
        name.setObjectName("brand")
        tag = QLabel(APP_TAG)
        tag.setObjectName("brandTag")
        brand.addWidget(name)
        brand.addWidget(tag, 0, Qt.AlignBottom)
        brand.addStretch(1)
        v.addLayout(brand)
        v.addSpacing(22)
        self.nav = {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key, label, icon in PAGES:
            b = QPushButton("%s   %s" % (icon, label))
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            group.addButton(b)
            v.addWidget(b)
            self.nav[key] = b
        v.addStretch(1)

        dev = QFrame()
        dev.setObjectName("telemetry")
        dl = QVBoxLayout(dev)
        dl.setContentsMargins(4, 12, 4, 10)
        dl.setSpacing(4)
        title = QLabel("Akko 5075B Plus")
        title.setObjectName("deviceName")
        dl.addWidget(title)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.dot = QLabel()
        self.dot.setFixedSize(7, 7)
        self.status_text = QLabel("")
        self.status_text.setObjectName("telemetryValue")
        row.addWidget(self.dot)
        row.addWidget(self.status_text)
        row.addStretch(1)
        dl.addLayout(row)
        self.dev_ids = QLabel("")
        self.dev_ids.setObjectName("telemetryValue")
        self.dev_ids.setVisible(False)
        dl.addWidget(self.dev_ids)
        self.power = ToggleSwitch("Lights")
        self.power.toggled.connect(lambda on: self.bridge.send(UI.SetPower(on)))
        dl.addWidget(self.power)
        v.addWidget(dev)

        tel = QFrame()
        tel.setObjectName("telemetry")
        tl = QVBoxLayout(tel)
        tl.setContentsMargins(4, 10, 4, 0)
        tl.setSpacing(2)
        head = QLabel("Performance")
        head.setObjectName("telemetryHead")
        tl.addWidget(head)
        self.load_label = QLabel("–")
        self.load_label.setObjectName("telemetryValue")
        tl.addWidget(self.load_label)
        ver = QLabel(VERSION_LABEL)
        ver.setObjectName("version")
        ver.setToolTip(VERSION_DETAIL)
        tl.addWidget(ver)
        v.addWidget(tel)
        return rail

    def _build_stage(self):
        page = QWidget()
        page.setObjectName("canvas")
        v = QVBoxLayout(page)
        v.setContentsMargins(36, 30, 36, 30)
        v.addStretch(1)
        self.kb = KeyboardView()
        self.kb.pressed.connect(self.c.key_event)
        v.addWidget(self.kb)
        self.soon = QLabel("Coming soon")
        self.soon.setObjectName("muted")
        self.soon.setAlignment(Qt.AlignCenter)
        v.addWidget(self.soon)
        v.addStretch(1)
        return page

    # ------------------------------------------------------------------ sağ panel: efekt
    def _build_effect_inspector(self):
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(18, 18, 18, 16)
        v.setSpacing(6)

        seg = QHBoxLayout()
        seg.setSpacing(6)
        self.seg_btns = {}
        for sec, label in SECTIONS:
            b = QPushButton(label)
            b.setObjectName("segment")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=sec: self._show_section(x))
            seg.addWidget(b, 1)
            self.seg_btns[sec] = b
        v.addLayout(seg)
        v.addSpacing(10)

        prow = QHBoxLayout()
        prow.addWidget(_field("Profile"))
        prow.addStretch(1)
        self.profile_dirty = QLabel("● Unsaved")
        self.profile_dirty.setObjectName("readout")
        self.profile_dirty.setStyleSheet("color: %s;" % theme.WARN)
        prow.addWidget(self.profile_dirty)
        v.addLayout(prow)
        self.profile_box = QComboBox()
        self.profile_box.activated.connect(lambda i: self.switch_profile(self.profile_box.itemData(i)))
        v.addWidget(self.profile_box)
        v.addSpacing(6)

        v.addWidget(_field("Effect"))
        self.effect_box = QComboBox()
        self.effect_box.setMaxVisibleItems(24)
        self.effect_box.activated.connect(
            lambda i: self.effect_box.itemData(i) and self.bridge.send(UI.SelectEffect(self.effect_box.itemData(i))))
        v.addWidget(self.effect_box)
        v.addSpacing(6)

        self.anim_label = _field("Animation")
        v.addWidget(self.anim_label)
        self.anim_box = QComboBox()
        self.anim_box.activated.connect(lambda i: self.bridge.send(UI.SetAnim(self.anim_box.itemData(i))))
        v.addWidget(self.anim_box)
        self.sub_label = _field("Direction")
        v.addWidget(self.sub_label)
        self.sub_box = QComboBox()
        self.sub_box.activated.connect(lambda i: self.bridge.send(UI.SetSubMode(self.sub_box.itemData(i))))
        v.addWidget(self.sub_box)
        v.addSpacing(4)

        self.sliders = {}
        for key, label, cmd in (("speed", "Speed", UI.SetSpeed), ("brightness", "Brightness", UI.SetBrightness)):
            row = QHBoxLayout()
            lb = _field(label)
            row.addWidget(lb)
            row.addStretch(1)
            out = QLabel()
            out.setObjectName("readout")
            row.addWidget(out)
            v.addLayout(row)
            s = QSlider(Qt.Horizontal)
            s.setPageStep(1)
            s.valueChanged.connect(lambda val, o=out, c=cmd: self._slider_moved(val, o, c))
            v.addWidget(s)
            v.addSpacing(4)
            self.sliders[key] = (s, out, lb)

        self.color_label = _field("Color")
        v.addWidget(self.color_label)
        pills = QHBoxLayout()
        pills.setSpacing(6)
        self.btn_palette = RainbowButton("Dazzle")
        self.btn_palette.setObjectName("palette")
        self.btn_palette.setCheckable(True)
        self.btn_palette.clicked.connect(lambda: self.bridge.send(UI.SetColor(None)))
        self.btn_cycle = QPushButton("Cycle")
        self.btn_cycle.setObjectName("palette")
        self.btn_cycle.setCheckable(True)
        self.btn_cycle.clicked.connect(lambda: self.bridge.send(UI.SetColor(CYCLE)))
        self.btn_single = QPushButton("Single")
        self.btn_single.setObjectName("palette")
        self.btn_single.setCheckable(True)
        self.btn_single.clicked.connect(lambda: self.bridge.send(UI.SetColor(self.picker.color())))
        for b in (self.btn_palette, self.btn_cycle, self.btn_single):
            pills.addWidget(b)
        pills.addStretch(1)
        v.addLayout(pills)
        v.addSpacing(4)
        self.picker = ColorPicker()
        self.picker.set_color(tokens.ACCENT_PRIMARY)
        self.picker.colorChanged.connect(lambda hx: self.bridge.send(UI.SetColor(hx)))
        v.addWidget(self.picker)
        v.addSpacing(12)

        v.addWidget(_field("Effect Customize"))
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.btn_reset_effect = QPushButton("\u21BA")
        self.btn_reset_effect.setObjectName("tool")
        self.btn_reset_effect.setToolTip("Reset to default")
        self.btn_reset_effect.clicked.connect(lambda: self.bridge.send(UI.ResetEffect()))
        tools.addWidget(self.btn_reset_effect)
        tools.addStretch(1)
        v.addLayout(tools)
        v.addStretch(1)
        return body

    # ------------------------------------------------------------------ sağ panel: cihaz (yan ışık)
    def _build_device_inspector(self):
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(18, 18, 18, 16)
        v.setSpacing(6)
        v.addWidget(_h2("Side light"))
        v.addSpacing(4)
        self.side_light = SideLightPanel(self.c)
        v.addWidget(self.side_light)
        v.addStretch(1)
        return body

    # ------------------------------------------------------------------ ayarlar
    def _page_settings(self):
        outer = QWidget()
        h = QHBoxLayout(outer)
        h.setContentsMargins(36, 30, 36, 24)
        inner = QWidget()
        inner.setMaximumWidth(560)
        gl = QVBoxLayout(inner)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(8)
        h.addWidget(inner, 1, Qt.AlignTop)
        h.addStretch(0)

        title = QLabel("Settings")
        title.setObjectName("h1")
        gl.addWidget(title)
        gl.addSpacing(10)
        gl.addWidget(_h2("Screensaver & startup"))
        self.idle_on = QCheckBox("Screensaver effect when idle")
        self.idle_on.toggled.connect(lambda on: self.c.update({"idle_on": on}))
        gl.addWidget(self.idle_on)
        idle_row = QHBoxLayout()
        idle_row.setContentsMargins(24, 0, 0, 0)
        self.idle_min = QSpinBox()
        self.idle_min.setRange(1, 60)
        self.idle_min.setSuffix(" min")
        self.idle_min.valueChanged.connect(lambda val: self.c.update({"idle_min": val}))
        idle_row.addWidget(self.idle_min)
        self.idle_effect = QComboBox()
        for k in AMBIENT_KEYS:
            self.idle_effect.addItem(EN.effect_name(k), k)
        self.idle_effect.currentIndexChanged.connect(
            lambda i: self.c.update({"idle_effect": self.idle_effect.itemData(i)}))
        idle_row.addWidget(self.idle_effect)
        idle_row.addStretch(1)
        gl.addLayout(idle_row)
        self.autostart = QCheckBox("Start with Windows")
        self.autostart.toggled.connect(lambda on: self.c.update({"autostart": on}))
        gl.addWidget(self.autostart)
        gl.addSpacing(14)

        gl.addWidget(_h2("Music"))
        arow = QHBoxLayout()
        arow.addWidget(QLabel("Audio device"))
        self.audio_box = QComboBox()
        self.audio_box.setMinimumWidth(280)
        self.audio_box.activated.connect(
            lambda i: self.c.update({"audio_device": self.audio_box.itemData(i)}))
        arow.addWidget(self.audio_box)
        self.btn_audio = QPushButton("Refresh")
        self.btn_audio.clicked.connect(self._fill_audio)
        arow.addWidget(self.btn_audio)
        arow.addStretch(1)
        gl.addLayout(arow)
        self.audio_state = _small("", "muted")
        gl.addWidget(self.audio_state)
        gl.addSpacing(14)

        gl.addWidget(_h2("Updates"))
        self.update_text = _small("", "muted")
        gl.addWidget(self.update_text)
        urow = QHBoxLayout()
        self.btn_check = QPushButton("Check for updates")
        self.btn_check.clicked.connect(lambda: self.check_updates(silent=False))
        self.btn_update = QPushButton("Update")
        self.btn_update.setObjectName("primary")
        self.btn_update.clicked.connect(self.start_update)
        urow.addWidget(self.btn_check)
        urow.addWidget(self.btn_update)
        urow.addStretch(1)
        gl.addLayout(urow)
        self.auto_update = QCheckBox("Check at startup")
        self.auto_update.toggled.connect(lambda on: self.c.update({"auto_update": on}))
        gl.addWidget(self.auto_update)
        if PREVIEW:                         # önizleme kendini güncellemez, Windows açılışına eklenmez
            for w in (self.autostart, self.auto_update, self.btn_check, self.btn_update):
                w.hide()
        gl.addSpacing(14)
        gl.addWidget(_h2("Reset"))
        self.btn_reset_all = QPushButton("Reset all settings")
        self.btn_reset_all.clicked.connect(self.confirm_reset_all)
        gl.addWidget(self.btn_reset_all, 0, Qt.AlignLeft)
        gl.addStretch(1)
        return _scroll(outer)

    # ================================================================== gezinme
    def go(self, page):
        if page == "settings" and self._page != "settings":
            self._fill_audio()
        self._page = page
        self.nav[page].setChecked(True)
        self.center.setCurrentIndex(1 if page == "settings" else 0)
        self.soon.setVisible(False)
        self.inspector.setVisible(page != "settings")
        self.insp_pages.setCurrentIndex({"devices": 1, "custom": 2, "profiles": 3}.get(page, 0))
        self.kb.set_paint_mode(page == "custom")

    def _show_section(self, sec):
        """Alt sekme: Effect listesinde yalnızca o bölümün efektleri görünür; klavye, listeden seçilince değişir."""
        self._section = sec
        for k, b in self.seg_btns.items():
            b.setChecked(k == sec)
        box = self.effect_box
        box.blockSignals(True)
        box.clear()
        if sec == "custom":
            groups = [("Reactive", [e[0] for e in EFFECTS if e[4] == "tepki"]),
                      ("Ambient", [e[0] for e in EFFECTS if e[4] == "kendi"]),
                      ("Music", [e[0] for e in EFFECTS if e[4] == "ses"])]
        else:
            modes = sorted(AKKO_MODES, key=lambda m: EN.CLOUD_ORDER.index(m[0]))
            groups = [("Ambient", [akko_key(m[0]) for m in modes if m[4] == "kendi"]),
                      ("Reactive", [akko_key(m[0]) for m in modes if m[4] == "tepki"])]
        box.addItem("Select…", None)
        for title, keys in groups:
            box.addItem("— %s —" % title, None)
            box.model().item(box.count() - 1).setEnabled(False)
            for k in keys:
                if k in AKKO and AKKO[k]["off"]:
                    continue
                box.addItem("   " + EN.effect_name(k), k)
        cur = self.c.view()["effect"]
        box.setCurrentIndex(max(0, box.findData(cur)))
        box.blockSignals(False)

    # ================================================================== eylemler
    def _slider_moved(self, val, out, cmd):
        st = self._insp
        if st is not None:
            out.setText("%d / 4" % val)
        self.bridge.send(cmd(val))

    def confirm_reset_all(self):
        box = QMessageBox(self)
        box.setWindowTitle("Reset all settings")
        box.setText("Reset every effect and the screensaver setting?")
        box.setIcon(QMessageBox.Question)
        ok = box.addButton("Reset", QMessageBox.AcceptRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is ok:
            self.c.reset_all()

    # ================================================================== durum -> arayüz
    def _apply_inspector(self, st):
        self._insp = st
        if self._section != st.section:
            self._show_section(st.section)
        busy = self.bridge.busy()
        i = self.effect_box.findData(st.effect)
        if i >= 0 and self.effect_box.currentIndex() != i:
            self.effect_box.setCurrentIndex(i)
        for label, box, items, cur in ((self.anim_label, self.anim_box, st.anims, st.anim),
                                       (self.sub_label, self.sub_box, st.subs, st.sub)):
            box.blockSignals(True)
            if [(box.itemData(k), box.itemText(k)) for k in range(box.count())] != list(items):
                box.clear()
                for a, name in items:
                    box.addItem(name, a)
            box.setCurrentIndex(max(0, box.findData(cur)))
            box.blockSignals(False)
            label.setVisible(bool(items))
            box.setVisible(bool(items))
        for key, sv in (("speed", st.speed), ("brightness", st.brightness)):
            sld, out, lb = self.sliders[key]
            if not sld.isSliderDown() and not busy:
                sld.blockSignals(True)
                sld.setRange(sv.lo, sv.hi)
                sld.setValue(sv.value)
                sld.blockSignals(False)
                out.setText(sv.text)
            for w in (sld, out, lb):
                w.setVisible(sv.visible)
        kinds = st.color_kinds
        self.color_label.setVisible(bool(kinds))
        self.btn_palette.setVisible("palette" in kinds)
        self.btn_cycle.setVisible("cycle" in kinds)
        self.btn_cycle.setText("Breaths" if st.cycle_label != "Cycle" else "Cycle")
        self.btn_single.setVisible("single" in kinds)
        self.picker.setVisible("single" in kinds)
        single = isinstance(st.color, str) and st.color.startswith("#")
        self.btn_palette.setChecked(st.color is None)
        self.btn_cycle.setChecked(st.color == CYCLE)
        self.btn_single.setChecked(single)
        if single and not self.picker._drag and not busy:
            self.picker.set_color(st.color)

    def tick(self):
        e = self.c.engine
        s = self.c.settings
        if self._page == "custom":                     # boyanan desen (ekranda; klavyeye Apply ile gider)
            self.paint_panel.sync()
            self.kb.set_frame([0] * 16, None, dimmed=False, sim=False, pixels=self.paint_panel.pixels())
        elif self.center.currentIndex() == 0:
            self.kb.set_frame(e.preview, e.color_hex, dimmed=not s["enabled"], sim=False, pixels=e.pixels)
        if e.status != self._last_status:
            self._last_status = e.status
            text, col = STATUS_SHORT.get(e.status, (e.status, theme.MUTED))
            self.status_text.setText(text)
            self.status_text.setToolTip(UI.STATUS_EN.get(e.status, ""))
            self.dot.setStyleSheet("background:%s;border-radius:3px;" % col)
        ids = device_ids_text(getattr(getattr(e, "kb", None), "info", None), e.status)
        if ids != self.dev_ids.text():
            self.dev_ids.setText(ids)
            self.dev_ids.setVisible(bool(ids))
        if self.c.version != self._seen_version:
            self._seen_version = self.c.version
            self.refresh()
        self._render_update()
        if self._page == "devices":
            self.side_light.sync()

    def refresh(self):
        s = self.c.settings
        self.bridge.refresh()
        self._refresh_profiles()
        for w, val in ((self.idle_on, s["idle_on"]), (self.autostart, self.c.autostart()),
                       (self.auto_update, s.get("auto_update", True)), (self.power, s["enabled"])):
            w.blockSignals(True)
            w.setChecked(val)
            w.blockSignals(False)
        self.power.update()
        self.idle_min.blockSignals(True)
        self.idle_min.setValue(s["idle_min"])
        self.idle_min.blockSignals(False)
        self.idle_effect.blockSignals(True)
        self.idle_effect.setCurrentIndex(max(0, self.idle_effect.findData(s["idle_effect"])))
        self.idle_effect.blockSignals(False)
        self.idle_min.setEnabled(s["idle_on"])
        self.idle_effect.setEnabled(s["idle_on"])

    def _refresh_profiles(self):
        s = self.c.settings
        names = self.c.profile_names()
        box = self.profile_box
        if [box.itemData(i) for i in range(box.count())] != names:
            box.blockSignals(True)
            box.clear()
            for n in names:
                box.addItem(n, n)
            box.blockSignals(False)
        box.setCurrentIndex(max(0, box.findData(s["profile"])))
        self.profile_dirty.setVisible(self.c.profile_dirty())
        self.profile_panel.sync()

    def switch_profile(self, name):
        """Profile geç; etkin profilde kaydedilmemiş değişiklik varsa önce sor (Save / Discard / Cancel)."""
        s = self.c.settings
        if not name or name == s["profile"]:
            self._refresh_profiles()
            return
        if self.c.profile_dirty():
            box = QMessageBox(self if self.isVisible() else None)
            box.setWindowTitle("Unsaved changes")
            box.setIcon(QMessageBox.Question)
            box.setText("Save the changes to “%s” before switching to “%s”?" % (s["profile"], name))
            save = box.addButton("Save", QMessageBox.AcceptRole)
            discard = box.addButton("Discard", QMessageBox.DestructiveRole)
            box.addButton("Cancel", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is save:
                self.c.profile_save()
            elif box.clickedButton() is not discard:
                self._refresh_profiles()
                return
        self.c.profile_load(name)

    def _fill_audio(self):
        """Ses çıkışları: Default (Windows'ta seçili olanı izler) ve listedekiler (USB/Bluetooth kulaklık dahil)."""
        from ..core.audio import METER
        cur = self.c.settings.get("audio_device", "default")
        names = METER.devices()
        box = self.audio_box
        box.blockSignals(True)
        box.clear()
        box.addItem("Default output (follows Windows)", "default")
        for n in names:
            box.addItem(n, n)
        if cur != "default" and cur not in names:
            box.addItem("%s (not found)" % cur, cur)
        box.setCurrentIndex(max(0, box.findData(cur)))
        box.blockSignals(False)

    def _audio_text(self):
        from ..core.audio import METER
        st = METER.status
        return {"listening": "Listening: %s" % METER.device_name,
                "no-device": "No audio output found.",
                "unavailable": "Audio capture is not available on this system.",
                "error": "Could not open the audio device."}.get(st, "Starts when the Music effect is on.")

    def _update_load(self):
        if self._page == "settings":
            t = self._audio_text()
            if self.audio_state.text() != t:
                self.audio_state.setText(t)
        cpu, ram = self._load.sample()
        parts = []
        if cpu is not None:
            parts.append("%.1f%% CPU" % cpu)
        if ram is not None:
            parts.append("%.0f%% RAM" % ram)
        self.load_label.setText(" · ".join(parts) or "–")

    # ================================================================== pencere
    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == ev.Type.WindowStateChange and hasattr(self, "titlebar"):
            self.titlebar.sync()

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
                self.tray.showMessage(APP_TITLE, "Still running in the tray.", theme.app_icon(), 4000)
        else:
            ev.accept()
            self.quit_requested.emit()
