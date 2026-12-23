"""Ana pencere (Eclypse): solda menü, ortada sayfalar ve klavye sahnesi, sağda ayar paneli (inspector).

Arayüz klavyeye dokunmaz: değişiklikler bridge.py üzerinden komut olarak arka uca gider (state.py).
Küçük yapı taşları widgets.py'de, güncelleme bölümü updates.py'de, İngilizce adlar strings_en.py'de."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QSpinBox, QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from .. import APP_BRAND, APP_TAG, APP_TITLE, PREVIEW, VERSION_DETAIL, VERSION_LABEL
from ..core.akko_modes import AKKO, MODES as AKKO_MODES, key_of as akko_key
from ..core.effects import AMBIENT_KEYS, EFFECTS
from ..core.settings import CYCLE
from ..core.winsys import SystemLoad
from . import state as UI, strings_en as EN, theme, tokens
from .bridge import Bridge
from .keyboard_view import KeyboardView
from .side_light import SideLightPanel
from .updates import UpdateMixin
from .widgets import BrandMark, EffectCard, ElidedLabel, RainbowButton, ToggleSwitch, _color_dot, _h2, _small

PAGES = [("devices", "Devices", "\u25A3"), ("effects", "Effects", "\u2726"), ("profiles", "Profiles", "\u25A4"),
         ("custom", "Custom", "\u270E"), ("settings", "Settings", "\u2699")]
STATUS_COLORS = {"bagli": theme.OK, "araniyor": theme.WARN, "demo": theme.MUTED}


def _field(text):
    lb = QLabel(text)
    lb.setObjectName("field")
    return lb


def _scroll(widget):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QFrame.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)       # klavye sahnesi genişliğe göre küçülür
    sc.setWidget(widget)
    widget.setObjectName("canvas")
    return sc


def _column(max_w=None):
    """Sayfa gövdesi: üstten başlayan dikey düzen (isteğe bağlı en fazla genişlik)."""
    outer = QWidget()
    h = QHBoxLayout(outer)
    h.setContentsMargins(28, 4, 28, 24)
    inner = QWidget()
    if max_w:
        inner.setMaximumWidth(max_w)
    v = QVBoxLayout(inner)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(10)
    h.addWidget(inner, 1, Qt.AlignTop)
    if max_w:
        h.addStretch(0)
    return outer, v


class MainWindow(UpdateMixin, QMainWindow):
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
        self.bridge = Bridge(controller, self)
        self.bridge.inspector_changed.connect(self._apply_inspector)
        self._load = SystemLoad()
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(theme.app_icon())
        self.resize(1320, 860)
        self.setMinimumSize(980, 620)
        self._build()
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
        root = QWidget()
        root.setObjectName("canvas")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._build_rail())
        center = QWidget()
        center.setObjectName("canvas")
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        cv.addWidget(self._build_topbar())
        self.pages = QStackedWidget()
        self.pages.setObjectName("pages")
        cv.addWidget(self.pages, 1)
        h.addWidget(center, 1)
        self.inspector = self._build_inspector()
        h.addWidget(self.inspector)

        # Klavye sahnesi: tek örnek, Devices ve Effects sayfaları arasında taşınır
        self.stage = QFrame()
        self.stage.setObjectName("stage")
        sl = QVBoxLayout(self.stage)
        sl.setContentsMargins(18, 18, 18, 14)
        sl.setSpacing(8)
        self.kb = KeyboardView()
        self.kb.setMinimumSize(380, 150)            # dar pencerede sahne küçülsün, sayfa yana taşmasın
        self.kb.pressed.connect(self.c.key_event)
        sl.addWidget(self.kb)
        self.hint = _small("", "hint")
        sl.addWidget(self.hint)

        self.page_index = {}
        for key, builder in (("devices", self._page_devices), ("effects", self._page_effects),
                             ("profiles", self._page_profiles), ("custom", self._page_custom),
                             ("settings", self._page_settings)):
            self.page_index[key] = self.pages.addWidget(builder())

    def _build_rail(self):
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(tokens.RAIL_WIDTH)
        v = QVBoxLayout(rail)
        v.setContentsMargins(14, 18, 14, 12)
        v.setSpacing(4)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(BrandMark(30))
        name = QLabel(APP_BRAND)
        name.setObjectName("brand")
        tag = QLabel(APP_TAG)
        tag.setObjectName("brandTag")
        brand.addWidget(name)
        brand.addWidget(tag, 0, Qt.AlignBottom)
        brand.addStretch(1)
        v.addLayout(brand)
        ver = QLabel(VERSION_LABEL)
        ver.setObjectName("version")
        ver.setToolTip(VERSION_DETAIL)
        v.addWidget(ver)
        v.addSpacing(18)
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
        tel = QFrame()
        tel.setObjectName("telemetry")
        tl = QVBoxLayout(tel)
        tl.setContentsMargins(4, 10, 4, 0)
        tl.setSpacing(2)
        head = QLabel("Performance")
        head.setObjectName("telemetryHead")
        tl.addWidget(head)
        self.cpu_label = QLabel("CPU –")
        self.cpu_label.setObjectName("telemetryValue")
        self.ram_label = QLabel("RAM –")
        self.ram_label.setObjectName("telemetryValue")
        tl.addWidget(self.cpu_label)
        tl.addWidget(self.ram_label)
        v.addWidget(tel)
        return rail

    def _build_topbar(self):
        bar = QWidget()
        bar.setObjectName("canvas")
        h = QHBoxLayout(bar)
        h.setContentsMargins(28, 18, 28, 10)
        h.setSpacing(12)
        self.page_title = QLabel("")
        self.page_title.setObjectName("h1")
        h.addWidget(self.page_title)
        h.addSpacing(8)
        self.dot = QLabel()
        self.dot.setFixedSize(9, 9)
        self.status_text = ElidedLabel()
        self.status_text.setObjectName("muted")
        self.status_text.setMinimumWidth(80)
        self.status_text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        h.addWidget(self.dot)
        h.addWidget(self.status_text, 1)
        self.sim_switch = ToggleSwitch("Simulation")
        self.sim_switch.setToolTip("Try changes on the on-screen keyboard first")
        self.sim_switch.toggled.connect(lambda on: self.c.update({"sim_on": on}))
        h.addWidget(self.sim_switch)
        self.power = QPushButton()
        self.power.setObjectName("power")
        self.power.clicked.connect(lambda: self.bridge.send(UI.SetPower(not self.c.settings["enabled"])))
        h.addWidget(self.power)
        return bar

    # ------------------------------------------------------------------ sağ panel
    def _build_inspector(self):
        panel = QFrame()
        panel.setObjectName("inspector")
        panel.setFixedWidth(tokens.INSPECTOR_WIDTH)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        body.setObjectName("inspectorBody")
        body.setStyleSheet("QWidget#inspectorBody { background: transparent; }")
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        sc.setWidget(body)
        outer.addWidget(sc)
        v = QVBoxLayout(body)
        v.setContentsMargins(18, 20, 18, 16)
        v.setSpacing(6)

        v.addWidget(_field("Profile"))
        self.profile_box = QComboBox()
        self.profile_box.addItem("Default")
        self.profile_box.setEnabled(False)
        self.profile_box.setToolTip("Profiles arrive in a later step")
        v.addWidget(self.profile_box)
        v.addSpacing(8)

        v.addWidget(_field("Effect"))
        self.effect_box = QComboBox()
        self.effect_box.setMaxVisibleItems(24)
        for title, entries in (
                ("CustomRGB · Reactive", [e[0] for e in EFFECTS if e[4] == "tepki"]),
                ("CustomRGB · Ambient", [e[0] for e in EFFECTS if e[4] == "kendi"]),
                ("Keyboard · Ambient", [akko_key(m[0]) for m in AKKO_MODES if m[4] == "kendi"]),
                ("Keyboard · Reactive", [akko_key(m[0]) for m in AKKO_MODES if m[4] == "tepki"])):
            self.effect_box.addItem("— %s —" % title, None)
            self.effect_box.model().item(self.effect_box.count() - 1).setEnabled(False)
            for k in entries:
                if k in AKKO and AKKO[k]["off"]:
                    continue
                self.effect_box.addItem("   " + EN.effect_name(k), k)
        self.effect_box.activated.connect(
            lambda i: self.effect_box.itemData(i) and self.bridge.send(UI.SelectEffect(self.effect_box.itemData(i))))
        v.addWidget(self.effect_box)
        self.insp_desc = _small("", "effDesc")
        v.addWidget(self.insp_desc)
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
        v.addSpacing(6)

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
            s.valueChanged.connect(lambda val, k=key, o=out, c=cmd: self._slider_moved(k, val, o, c))
            v.addWidget(s)
            v.addSpacing(4)
            self.sliders[key] = (s, out, lb)

        v.addSpacing(4)
        self.color_label = _field("Color")
        v.addWidget(self.color_label)
        pills = QHBoxLayout()
        pills.setSpacing(6)
        self.btn_palette = RainbowButton("Dazzle")
        self.btn_palette.setObjectName("palette")
        self.btn_palette.setCheckable(True)
        self.btn_palette.setToolTip("The keyboard's own rainbow colours")
        self.btn_palette.clicked.connect(lambda: self.bridge.send(UI.SetColor(None)))
        self.btn_cycle = QPushButton("Cycle")
        self.btn_cycle.setObjectName("palette")
        self.btn_cycle.setCheckable(True)
        self.btn_cycle.clicked.connect(lambda: self.bridge.send(UI.SetColor(CYCLE)))
        self.btn_single = QPushButton("Custom…")
        self.btn_single.setObjectName("palette")
        self.btn_single.setCheckable(True)
        self.btn_single.setToolTip("Pick any colour")
        self.btn_single.clicked.connect(self.pick_color)
        for b in (self.btn_palette, self.btn_cycle, self.btn_single):
            pills.addWidget(b)
        pills.addStretch(1)
        v.addLayout(pills)
        self.swatch_box = QWidget()
        grid = QGridLayout(self.swatch_box)
        grid.setContentsMargins(0, 6, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.swatches = {}
        for i, hex_ in enumerate(tokens.SWATCHES):
            b = QPushButton()
            b.setObjectName("swatch")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(hex_)
            b.setStyleSheet("QPushButton#swatch { background: %s; }" % hex_)
            b.clicked.connect(lambda _=False, x=hex_: self.bridge.send(UI.SetColor(x.lower())))
            grid.addWidget(b, i // 5, i % 5, Qt.AlignLeft)
            self.swatches[hex_.lower()] = b
        grid.setColumnStretch(5, 1)
        v.addWidget(self.swatch_box)
        self.color_note = _small("")
        v.addWidget(self.color_note)
        v.addSpacing(10)
        self.btn_reset_effect = QPushButton("Reset effect to default")
        self.btn_reset_effect.clicked.connect(lambda: self.bridge.send(UI.ResetEffect()))
        v.addWidget(self.btn_reset_effect, 0, Qt.AlignLeft)
        v.addStretch(1)
        self.save_state = _small("", "muted")
        v.addWidget(self.save_state)
        return panel

    # ------------------------------------------------------------------ sayfalar
    def _stage_slot(self, layout):
        holder = QVBoxLayout()
        holder.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(holder)
        return holder

    def _page_devices(self):
        outer, v = _column()
        self.devices_slot = self._stage_slot(v)
        cards = QHBoxLayout()
        cards.setSpacing(14)
        dev = QFrame()
        dev.setObjectName("card")
        dl = QVBoxLayout(dev)
        dl.setContentsMargins(18, 16, 18, 16)
        dl.setSpacing(6)
        dl.addWidget(_h2("Akko 5075B Plus"))
        dl.addWidget(_small("ISO-UK · 75% · wired (USB 3151:4015)", "muted"))
        self.device_status = _small("")
        dl.addWidget(self.device_status)
        dl.addSpacing(6)
        dl.addWidget(_field("Keyboard's own lighting"))
        self.own_mode = _small("")
        dl.addWidget(self.own_mode)
        dl.addSpacing(6)
        dl.addWidget(_small("Effects are drawn live and are not saved to the keyboard. "
                            "The app cannot connect while Cloud Driver is running; close it completely first.",
                            "muted"))
        dl.addStretch(1)
        side = QFrame()
        side.setObjectName("card")
        sdl = QVBoxLayout(side)
        sdl.setContentsMargins(18, 16, 18, 16)
        sdl.setSpacing(6)
        sdl.addWidget(_h2("Side light"))
        self.side_light = SideLightPanel(self.c)
        sdl.addWidget(self.side_light)
        sdl.addStretch(1)
        cards.addWidget(dev, 1)
        cards.addWidget(side, 1)
        v.addSpacing(6)
        v.addLayout(cards)
        v.addStretch(1)
        return _scroll(outer)

    def _page_effects(self):
        outer, v = _column()
        self.simbar = QFrame()
        self.simbar.setObjectName("simbar")
        sb = QHBoxLayout(self.simbar)
        sb.setContentsMargins(16, 10, 12, 10)
        self.sim_text = QLabel()
        self.sim_text.setWordWrap(True)
        sb.addWidget(self.sim_text, 1)
        self.btn_reset = QPushButton("Discard")
        self.btn_reset.clicked.connect(self.c.reset_sim)
        self.btn_apply = QPushButton("Apply to keyboard")
        self.btn_apply.setObjectName("primary")
        self.btn_apply.clicked.connect(self.c.apply_sim)
        sb.addWidget(self.btn_reset)
        sb.addWidget(self.btn_apply)
        v.addWidget(self.simbar)
        self.effects_slot = self._stage_slot(v)
        v.addSpacing(8)

        seg = QHBoxLayout()
        seg.setSpacing(8)
        self.seg_btns = {}
        for sec, label in (("custom", "CustomRGB"), ("akko", "Keyboard (AkkoRGB)")):
            b = QPushButton(label)
            b.setObjectName("segment")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=sec: self._show_section(x))
            seg.addWidget(b)
            self.seg_btns[sec] = b
        seg.addSpacing(10)
        self.section_note = _small("", "muted")
        seg.addWidget(self.section_note, 1)
        v.addLayout(seg)

        self.stack = QStackedWidget()
        self.cards = {}
        self.groups = {}
        page = QWidget()
        lower = QHBoxLayout(page)
        lower.setContentsMargins(0, 4, 0, 0)
        lower.setSpacing(30)
        for group in ("tepki", "kendi"):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(_h2(EN.GROUPS_EN[group]))
            col.addSpacing(6)
            for key, _n, _d, _c, g in EFFECTS:
                if g != group:
                    continue
                card = EffectCard(key, EN.effect_name(key))
                card.setToolTip(EN.effect_desc(key))
                card.clicked.connect(lambda k: self.bridge.send(UI.SelectEffect(k)))
                self.cards[key] = card
                self.groups[key] = "custom"
                col.addWidget(card)
            col.addStretch(1)
            lower.addLayout(col, 1)
        self.stack.addWidget(page)

        apage = QWidget()
        al = QHBoxLayout(apage)
        al.setContentsMargins(0, 4, 0, 0)
        al.setSpacing(30)
        for group in ("kendi", "tepki"):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(_h2(EN.GROUPS_EN[group]))
            col.addSpacing(6)
            for m in AKKO_MODES:
                k = akko_key(m[0])
                if m[4] != group or AKKO[k]["off"]:
                    continue
                card = EffectCard(k, EN.effect_name(k))
                card.setToolTip(EN.effect_desc(k))
                card.clicked.connect(lambda kk: self.bridge.send(UI.SelectEffect(kk)))
                self.cards[k] = card
                self.groups[k] = "akko"
                col.addWidget(card)
            col.addStretch(1)
            al.addLayout(col, 1)
        self.stack.addWidget(apage)
        v.addWidget(self.stack)
        v.addStretch(1)
        self._section = None
        self._shown_effect = None
        return _scroll(outer)

    def _placeholder(self, title, text):
        outer, v = _column(640)
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 20, 22, 20)
        cl.setSpacing(8)
        cl.addWidget(_h2(title))
        lb = _small(text, "placeholder")
        cl.addWidget(lb)
        v.addWidget(card)
        v.addStretch(1)
        return _scroll(outer)

    def _page_profiles(self):
        return self._placeholder(
            "Profiles",
            "Coming in a later step. This page will hold the keyboard's onboard profiles, "
            "Fn layer and key assignments once their firmware commands are confirmed.")

    def _page_custom(self):
        return self._placeholder(
            "Custom",
            "Coming in the next step: an interactive ISO-UK key matrix with hover, click and drag selection. "
            "For now, pick effects on the Effects page.")

    def _page_settings(self):
        outer, v = _column(620)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        self.settings_tabs = tabs
        v.addWidget(tabs)
        gen = QWidget()
        gl = QVBoxLayout(gen)
        gl.setContentsMargins(0, 16, 0, 0)
        gl.setSpacing(8)
        tabs.addTab(gen, "General")
        lab = QWidget()
        ll = QVBoxLayout(lab)
        ll.setContentsMargins(0, 16, 0, 0)
        ll.setSpacing(8)
        tabs.addTab(lab, "Lab")

        gl.addWidget(_h2("Screensaver & startup"))
        self.idle_on = QCheckBox("Switch to a screensaver effect when the computer is idle")
        self.idle_on.toggled.connect(lambda on: self.c.update({"idle_on": on}))
        gl.addWidget(self.idle_on)
        idle_row = QHBoxLayout()
        idle_row.setContentsMargins(24, 0, 0, 0)
        idle_row.addWidget(_small("after", "muted"))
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
        self.autostart = QCheckBox("Start in the background when Windows starts")
        self.autostart.toggled.connect(lambda on: self.c.update({"autostart": on}))
        gl.addWidget(self.autostart)
        gl.addSpacing(12)

        gl.addWidget(_h2("Updates"))
        self.update_text = _small("")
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
        self.auto_update = QCheckBox("Check for a new version at startup")
        self.auto_update.toggled.connect(lambda on: self.c.update({"auto_update": on}))
        gl.addWidget(self.auto_update)
        if PREVIEW:                         # önizleme kendini güncellemez, Windows açılışına eklenmez
            for w in (self.autostart, self.auto_update, self.btn_check, self.btn_update):
                w.hide()
        gl.addSpacing(12)
        gl.addWidget(_h2("Reset"))
        self.btn_reset_all = QPushButton("Reset all settings to default")
        self.btn_reset_all.clicked.connect(self.confirm_reset_all)
        gl.addWidget(self.btn_reset_all, 0, Qt.AlignLeft)
        gl.addSpacing(12)
        self.close_note = _small("", "muted")
        gl.addWidget(self.close_note)
        gl.addStretch(1)

        # Lab: klavyede yapılan deneyler
        ll.addWidget(_small("Tests that probe the keyboard firmware. They run only while the keyboard is connected; "
                            "otherwise colours appear only on the on-screen keyboard.", "muted"))
        self.lab_buttons = []
        for kind, title, desc, button in (
                ("hizli", "Fast colour command",
                 "The command Cloud Driver uses for Light Shadow: changes the whole keyboard colour instantly "
                 "without writing to memory. About 20 s: red, green, blue; smooth blend; white breathing; "
                 "3 red blinks.", "Start fast colour test"),
                ("kesisme", "Rows filling left to right (Cross)",
                 "Music mode's Cross sub-mode: each of the 6 rows can fill from the left, up to the first 10 keys. "
                 "About 24 s, 4 steps; the expected result is shown for each step.", "Start Cross test"),
                ("dalga", "Wave directions",
                 "Opens the 4 sub-modes of the keyboard's Wave mode for 6 s each, to find which way each one "
                 "flows. About 24 s.", "Start Wave direction test"),
                ("renk2", "Bar colour setting 2",
                 "Result on the real keyboard: the bar is red and every other key is green. Writes to keyboard "
                 "memory once; the old setting returns afterwards.", "Start colour 2 test"),
                ("ayri", "Music mode Split sub-mode",
                 "Result on the real keyboard: each row opens from the centre outwards. About 26 s, 4 steps, "
                 "green. Writes to keyboard memory once.", "Start Split test"),
                ("yan", "Side light",
                 "Reads and stores the side light setting, shows solid blue for about 10 s, then restores the "
                 "old setting (2 memory writes). The main light does not change.", "Start side light test")):
            ll.addSpacing(6)
            ll.addWidget(_h2(title))
            ll.addWidget(_small(desc))
            b = QPushButton(button)
            b.clicked.connect(lambda _=False, k=kind: self.c.start_experiment(k))
            ll.addWidget(b, 0, Qt.AlignLeft)
            self.lab_buttons.append(b)
        ll.addSpacing(12)
        self.exp_text = _small("No test is running.")
        ll.addWidget(self.exp_text)
        self.btn_exp_stop = QPushButton("Stop test")
        self.btn_exp_stop.clicked.connect(self.c.stop_experiment)
        ll.addWidget(self.btn_exp_stop, 0, Qt.AlignLeft)
        ll.addStretch(1)
        return _scroll(outer)

    # ================================================================== gezinme
    def go(self, page):
        """Sol menüden bir sayfaya geçer; klavye sahnesi Devices ve Effects sayfalarında görünür."""
        self.pages.setCurrentIndex(self.page_index[page])
        self.nav[page].setChecked(True)
        self.page_title.setText(dict((k, n) for k, n, _ in PAGES)[page])
        slot = {"devices": getattr(self, "devices_slot", None), "effects": getattr(self, "effects_slot", None)}.get(page)
        if slot is not None and self.stage.parent() is not slot.parentWidget():
            slot.addWidget(self.stage)
        self.stage.setVisible(slot is not None)
        self.inspector.setVisible(page != "settings")
        self._page = page

    def _show_section(self, sec):
        self._section = sec
        self.stack.setCurrentIndex(0 if sec == "custom" else 1)
        for k, b in self.seg_btns.items():
            b.setChecked(k == sec)
        self.section_note.setText(
            "Effects drawn by the app." if sec == "custom" else
            "The keyboard's own animations. The keyboard draws them; it returns to its own lighting when the app "
            "closes.")

    # ================================================================== eylemler
    def _slider_moved(self, key, val, out, cmd):
        st = getattr(self, "_insp", None)
        if st is not None:
            out.setText("%d / 4" % val if st.section == "akko" else "%d%%" % val)
        self.bridge.send(cmd(val))

    def pick_color(self):
        st = getattr(self, "_insp", None)
        cur = st.color if st is not None else None
        start = QColor(cur if isinstance(cur, str) and cur.startswith("#") else tokens.ACCENT_PRIMARY)
        col = QColorDialog.getColor(start, self, "Pick a colour")
        if col.isValid():
            self.bridge.send(UI.SetColor(col.name()))
        else:
            self.bridge.refresh()               # vazgeçildi: düğmelerin işaretini eski haline getir

    def confirm_reset_all(self):
        box = QMessageBox(self)
        box.setWindowTitle("Reset all settings")
        box.setText("Speed, brightness and colour of every effect and the screensaver setting will be reset. "
                    "The keyboard returns to the Rainbow effect.")
        box.setIcon(QMessageBox.Question)
        ok = box.addButton("Reset", QMessageBox.AcceptRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is ok:
            self.c.reset_all()

    # ================================================================== durum -> arayüz
    def _apply_inspector(self, st):
        self._insp = st
        busy = self.bridge.busy()
        i = self.effect_box.findData(st.effect)
        if i >= 0 and self.effect_box.currentIndex() != i:
            self.effect_box.setCurrentIndex(i)
        self.insp_desc.setText(st.desc)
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
        self.btn_cycle.setText(st.cycle_label)
        self.btn_single.setVisible("single" in kinds)
        self.swatch_box.setVisible("single" in kinds)
        self.color_note.setVisible(bool(kinds))
        single = isinstance(st.color, str) and st.color.startswith("#")
        self.btn_palette.setChecked(st.color is None)
        self.btn_cycle.setChecked(st.color == CYCLE)
        in_swatches = single and st.color.lower() in self.swatches
        self.btn_single.setChecked(single and not in_swatches)
        self.btn_single.setIcon(_color_dot(st.color if single else tokens.ACCENT_PRIMARY))
        for hex_, b in self.swatches.items():
            b.setChecked(single and st.color.lower() == hex_)
        self.color_note.setText(st.color_note)
        self.btn_reset_effect.setText("Reset mode to default" if st.section == "akko" else "Reset effect to default")

    def tick(self):
        e = self.c.engine
        s = self.c.settings
        sim = bool(s.get("sim_on"))
        if self.stage.isVisible():
            self.kb.set_frame(e.preview, e.color_hex, dimmed=not s["enabled"] and not sim, sim=sim, pixels=e.pixels)
        if e.status != self._last_status:
            self._last_status = e.status
            text = UI.STATUS_EN.get(e.status, e.status)
            col = STATUS_COLORS.get(e.status, theme.MUTED)
            self.status_text.setText(text)
            self.device_status.setText(text)
            self.dot.setStyleSheet("background:%s;border-radius:4px;" % col)
        tags = (e.idle_active, e.active_effect, self.c.view()["effect"], sim)
        if tags != self._last_tags:
            self._last_tags = tags
            for key, card in self.cards.items():
                if e.idle_active and key == e.active_effect:
                    card.set_tag("screensaver", "idle")
                elif sim and key == s["effect"] and key != self.c.view()["effect"]:
                    card.set_tag("on keyboard", "kb")
                else:
                    card.set_tag("", "")
        if self.c.version != self._seen_version:
            self._seen_version = self.c.version
            self.refresh()
        self._render_update()
        if self._page == "devices":
            self.side_light.sync()
            own = self._own_mode_text()
            if own != self.own_mode.text():
                self.own_mode.setText(own)
        exp = e.experiment
        text = e.experiment_text or "No test is running."
        if self.exp_text.text() != text:
            self.exp_text.setText(text)
        self.btn_exp_stop.setEnabled(exp is not None)
        for b in self.lab_buttons:
            b.setEnabled(exp is None)

    def refresh(self):
        s, v = self.c.settings, self.c.view()
        sim = bool(s.get("sim_on"))
        eff = v["effect"]
        for key, card in self.cards.items():
            card.set_selected(key == eff)
        if eff != self._shown_effect:
            self._shown_effect = eff
            self._show_section(self.groups.get(eff, "custom"))
        self.bridge.refresh()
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
        self.power.setText("Stop lights" if s["enabled"] else "Start lights")
        self.power.setProperty("stopped", not s["enabled"])
        self.power.style().unpolish(self.power)
        self.power.style().polish(self.power)

        self.simbar.setVisible(sim)
        differs = sim and self.c.sim_differs()
        self.btn_apply.setEnabled(differs)
        self.btn_reset.setEnabled(differs)
        self.sim_text.setText(
            ("Changes are shown only here. Your keyboard keeps showing %s." % EN.effect_name(s["effect"]))
            if differs else "Pick an effect, colour, speed or brightness. You'll see it here before applying it.")
        self.save_state.setText("\u25CF Not applied to the keyboard (simulation)" if differs else
                                "Changes apply to the keyboard instantly.")
        self.hint.setText("The keyboard draws this animation itself; the on-screen keyboard shows a representation."
                          if eff in AKKO else
                          "Click keys or type on your keyboard to see how the effect reacts." if sim else
                          "What lights up on your keyboard lights up here too. Click keys to try the effect.")
        self.close_note.setText(
            "Closing the window keeps the app running in the tray next to the clock. "
            "To quit completely, right-click the icon and choose Quit." if self.background else
            "Closing the window returns the keyboard to its own lighting.")

    def _update_load(self):
        cpu, ram = self._load.sample()
        self.cpu_label.setText("CPU %s" % ("–" if cpu is None else "%.1f%%" % cpu))
        self.ram_label.setText("RAM %s" % ("–" if ram is None else "%.0f%%" % ram))

    def _own_mode_text(self):
        kb = getattr(self.c.engine, "kb", None)
        p = getattr(kb, "saved", None)
        if not p:
            return "Once connected, the lighting mode the keyboard had before the app started appears here."
        return ("Mode %d, speed %d, brightness %d, option %d (0x%02X), colour %d, %d, %d."
                % (p[0], p[1], p[2], p[3], p[3], p[4], p[5], p[6]))

    # ================================================================== pencere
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
                self.tray.showMessage(APP_TITLE, "Still running in the background. "
                                                 "To quit completely, right-click the icon and choose Quit.",
                                      theme.app_icon(), 4000)
        else:
            ev.accept()
            self.quit_requested.emit()
