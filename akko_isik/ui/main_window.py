"""Ana pencere: klavye önizlemesi, efekt listesi, ayarlar, simülasyon, güncelleme."""
import threading
import webbrowser

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget, QCheckBox, QMessageBox)

from .. import APP_TITLE, PREVIEW, VERSION_DETAIL, VERSION_LABEL, __version__
from ..core import updater
from ..core.effects import AMBIENT_KEYS, EFFECT_ANIMS, EFFECT_NAMES, EFFECTS
from ..core.settings import CYCLE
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
        gwrap = QHBoxLayout(general_page)
        gwrap.setContentsMargins(0, 18, 0, 0)
        gcol = QWidget()
        gcol.setMaximumWidth(560)
        gl = QVBoxLayout(gcol)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(8)
        gwrap.addWidget(gcol, 1, Qt.AlignTop)
        gwrap.addStretch(0)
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

        # Alt bölüm: iki sütunda efekt adları; seçilen efektin ayrıntıları kendi satırının altında açılır
        lower = QHBoxLayout()
        lower.setSpacing(30)
        self.cards = {}
        self.columns = {}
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
                col.addWidget(card)
            col.addStretch(1)
            self.columns[group] = col
            lower.addLayout(col, 1)
        self.groups = {e[0]: e[4] for e in EFFECTS}
        self.descs = {e[0]: e[2] for e in EFFECTS}
        self._details_for = None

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

        sl.addWidget(QLabel("Renk"))
        pills = QHBoxLayout()
        pills.setSpacing(8)
        self.btn_palette = QPushButton("Klavyenin renkleri")
        self.btn_palette.setObjectName("palette")
        self.btn_palette.setCheckable(True)
        self.btn_palette.clicked.connect(lambda: self.set_color(None))
        self.btn_cycle = QPushButton("Renk döngüsü")
        self.btn_cycle.setObjectName("palette")
        self.btn_cycle.setCheckable(True)
        self.btn_cycle.setToolTip("Klavye renkleri kendisi sürekli döndürür")
        self.btn_cycle.clicked.connect(lambda: self.set_color(CYCLE))
        pills.addWidget(self.btn_palette)
        pills.addWidget(self.btn_cycle)
        pills.addStretch(1)
        sl.addLayout(pills)
        sw = QGridLayout()
        sw.setSpacing(8)
        self.swatches = {}
        for i, (name, hex_) in enumerate(PRESETS):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setToolTip(name)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, h=hex_: self.set_color(h))
            self.swatches[hex_] = b
            sw.addWidget(b, i // 5, i % 5)
        self.btn_custom = QPushButton()
        self.btn_custom.setFixedSize(26, 26)
        self.btn_custom.setToolTip("Başka bir renk")
        self.btn_custom.setCursor(Qt.PointingHandCursor)
        self.btn_custom.clicked.connect(self.pick_color)
        sw.addWidget(self.btn_custom, 1, 3)
        swrap = QWidget()
        swrap.setLayout(sw)
        sl.addWidget(swrap, 0, Qt.AlignLeft)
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
        gl.addWidget(_h2("Genel"))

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
        el.addLayout(lower)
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
        self.kb.set_frame(e.preview, e.color_hex, dimmed=not s["enabled"] and not sim, sim=sim)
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
        own = self._own_mode_text()
        if own != self.own_mode.text():
            self.own_mode.setText(own)

    def refresh(self):
        s, v = self.c.settings, self.c.view()
        sim = bool(s.get("sim_on"))
        for key, card in self.cards.items():
            card.set_selected(key == v["effect"])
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
        self._place_details(v["effect"])
        self.btn_palette.setChecked(cur is None)
        self.btn_cycle.setChecked(cur == CYCLE)
        is_preset = False
        for hex_, b in self.swatches.items():
            on = hex_ == cur
            is_preset |= on
            b.setStyleSheet("QPushButton{background:%s;border-radius:13px;border:2px solid %s;padding:0}"
                            % (hex_, theme.TEXT if on else theme.PLATE))
        custom_on = cur is not None and cur != CYCLE and not is_preset
        bg = cur if custom_on else ("qconicalgradient(cx:0.5, cy:0.5, angle:0, stop:0 #ff4a4a, stop:0.2 #ffd24a,"
                                    " stop:0.4 #4aff7a, stop:0.6 #4ad8ff, stop:0.8 #7a4aff, stop:1 #ff4a4a)")
        self.btn_custom.setStyleSheet("QPushButton{background:%s;border-radius:13px;border:2px solid %s;padding:0}"
                                      % (bg, theme.TEXT if custom_on else theme.PLATE))
        self.color_note.setText(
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
             % EFFECT_NAMES[s["effect"]]) if differs else
            "Efekt, renk, hız ya da yoğunluk seç. Klavyene uygulamadan önce burada görürsün.")
        self.hint.setText("Tuşlara tıklayarak ya da klavyende yazarak denediğin efektin tepkisini görebilirsin."
                          if sim else "Gerçek klavyende ne yanıyorsa burada da o yanar. "
                                      "Tuşlara tıklayarak efekti buradan da deneyebilirsin.")
        self.close_note.setText(
            "Pencereyi kapatınca uygulama saatin yanındaki simgede çalışmaya devam eder. "
            "Tamamen kapatmak için simgeye sağ tıklayıp Çıkış'ı seç." if self.background else
            "Pencereyi kapatınca klavye eski ışığına döner.")

    def _place_details(self, key):
        if self._details_for == key:
            return
        col = self.columns[self.groups[key]]
        for c in self.columns.values():
            c.removeWidget(self.details)
        col.insertWidget(col.indexOf(self.cards[key]) + 1, self.details)
        self.details.show()
        self.effect_desc.setText(self.descs[key])
        self._details_for = key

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
