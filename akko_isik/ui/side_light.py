"""Ayarlar > Genel > Yan ışık: klavyenin yan ışığının kalıcı ayarı (0x08).

Ayar klavyenin belleğine yazılır ve uygulama kapanınca da kalır. Değişiklikler kısa bir beklemeyle birleştirilir;
motor en fazla saniyede bir yazar.
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QComboBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

from ..core.protocol import SLED_FACTORY, SLED_MODES
from .widgets import RainbowButton, _color_dot, _small

SUBS = {4: [(0, "Sağa"), (1, "Sola"), (2, "Aşağı"), (3, "Yukarı")],      # Dalga
        5: [(0, "Zikzak"), (1, "Geri dön")]}                              # Sabit Akış


class SideLightPanel(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        self._shown = None             # en son ekrana yansıtılan ayar
        self._local = None             # kullanıcının seçtiği (henüz yazılmamış olabilir)
        self._send = QTimer(self, singleShot=True, interval=500)
        self._send.timeout.connect(self._flush)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.state = _small("")
        lay.addWidget(self.state)
        self.body = QWidget()                   # denetimler: yalnızca klavyedeki ayar okununca görünür
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.body)

        row = QHBoxLayout()
        row.addWidget(QLabel("Mod"))
        self.mode = QComboBox()
        for num, name in SLED_MODES.items():
            self.mode.addItem(name, num)
        self.mode.currentIndexChanged.connect(lambda _i: self._changed())
        row.addWidget(self.mode)
        self.sub = QComboBox()
        self.sub.currentIndexChanged.connect(lambda _i: self._changed())
        row.addWidget(self.sub)
        row.addStretch(1)
        bl.addLayout(row)

        self.color_row = QWidget()
        cr = QHBoxLayout(self.color_row)
        cr.setContentsMargins(0, 0, 0, 0)
        self.btn_isilti = RainbowButton("Işıltı")
        self.btn_isilti.setObjectName("palette")
        self.btn_isilti.setCheckable(True)
        self.btn_isilti.setToolTip("Klavyenin kendi renkleri")
        self.btn_isilti.clicked.connect(self._pick_isilti)
        self.btn_color = QPushButton("Renk")
        self.btn_color.setObjectName("palette")
        self.btn_color.setCheckable(True)
        self.btn_color.setToolTip("Tek renk seç")
        self.btn_color.clicked.connect(self._pick_color)
        cr.addWidget(self.btn_isilti)
        cr.addWidget(self.btn_color)
        cr.addStretch(1)
        bl.addWidget(self.color_row)

        self.sliders = {}
        for key, title in (("speed", "Hız"), ("bright", "Parlaklık")):
            head = QHBoxLayout()
            head.addWidget(QLabel(title))
            head.addStretch(1)
            out = QLabel("")
            head.addWidget(out)
            bl.addLayout(head)
            sld = QSlider(Qt.Horizontal)
            sld.setRange(0, 4)
            sld.setPageStep(1)
            sld.valueChanged.connect(lambda v, o=out: (o.setText("%d / 4" % v), self._changed()))
            bl.addWidget(sld)
            self.sliders[key] = (sld, out)

        self.btn_factory = QPushButton("Yan ışığı fabrika ayarına döndür")
        self.btn_factory.clicked.connect(lambda: self._set(list(SLED_FACTORY)))
        bl.addWidget(self.btn_factory, 0, Qt.AlignLeft)
        lay.addWidget(_small("Bu ayar klavyenin belleğine yazılır ve uygulama kapanınca da kalır. Klavyeden de "
                             "değiştirilebilir: Fn+sol Ctrl mod, Fn+Z parlaklık, Fn+X hız, Fn+sol Alt renk. "
                             "Uygulama yan ışığı klavyeye bağlanınca okur.", "muted"))
        self._apply(None)
        self.body.setVisible(False)

    # ------------------------------------------------------------------ ayar <-> denetimler
    def _value(self):
        """Denetimlerden yan ışık ayarı. Hız ekranda 4 = en hızlı (klavyeye ters gider, ana ışıktaki gibi)."""
        base = list(self._local or self._shown or SLED_FACTORY)
        mode = self.mode.currentData()
        sub = self.sub.currentData() if mode in SUBS and self.sub.currentIndex() >= 0 else 0
        low = 0x07 if self.btn_isilti.isChecked() else 0x08
        speed = 4 - self.sliders["speed"][0].value()
        bright = self.sliders["bright"][0].value()
        return [mode, speed, bright, ((sub or 0) << 4) | low] + base[4:7]

    def _apply(self, p):
        """Ayarı denetimlere yansıtır (sinyal göndermeden)."""
        widgets = [self.mode, self.sub] + [s for s, _ in self.sliders.values()]
        for w in widgets:
            w.blockSignals(True)
        try:
            p = p or SLED_FACTORY
            self.mode.setCurrentIndex(max(0, self.mode.findData(p[0])))
            self._fill_subs(p[0], p[3] >> 4)
            isilti = (p[3] & 0x0F) == 0x07
            self.btn_isilti.setChecked(isilti)
            self.btn_color.setChecked(not isilti)
            self.btn_color.setIcon(_color_dot("#%02x%02x%02x" % tuple(p[4:7])))
            self.sliders["speed"][0].setValue(4 - max(0, min(4, p[1])))
            self.sliders["bright"][0].setValue(max(0, min(4, p[2])))
            for sld, out in self.sliders.values():
                out.setText("%d / 4" % sld.value())
            off = p[0] == 0
            self.color_row.setVisible(not off)
            for sld, out in self.sliders.values():
                sld.setEnabled(not off)
        finally:
            for w in widgets:
                w.blockSignals(False)

    def _fill_subs(self, mode, cur):
        self.sub.clear()
        for val, name in SUBS.get(mode, []):
            self.sub.addItem(name, val)
        self.sub.setVisible(mode in SUBS)
        if mode in SUBS:
            self.sub.setCurrentIndex(max(0, self.sub.findData(cur)))

    # ------------------------------------------------------------------ kullanıcı
    def _changed(self):
        mode = self.mode.currentData()
        if mode in SUBS and self.sub.count() != len(SUBS[mode]) or mode not in SUBS and self.sub.count():
            self.sub.blockSignals(True)
            self._fill_subs(mode, 0)
            self.sub.blockSignals(False)
        self._set(self._value())

    def _set(self, p):
        self._local = p
        self._apply(p)
        self._send.start()

    def _pick_isilti(self):
        p = self._value()
        p[3] = (p[3] & 0xF0) | 0x07
        self._set(p)

    def _pick_color(self):
        p = self._value()
        col = QColorDialog.getColor(QColor("#%02x%02x%02x" % tuple(p[4:7])), self, "Yan ışık rengi")
        if not col.isValid():
            self._apply(self._local or self._shown)
            return
        p[3] = (p[3] & 0xF0) | 0x08
        p[4:7] = [col.red(), col.green(), col.blue()]
        self._set(p)

    def _flush(self):
        if self._local is not None:
            self.c.set_sled(self._local)

    # ------------------------------------------------------------------ döngü
    def sync(self):
        """Ana pencerenin zamanlayıcısından çağrılır: klavyeden okunan ayarı ve bağlantı durumunu yansıtır."""
        e = self.c.engine
        connected = e.status == "bagli"
        known = e.sled
        if not connected:
            text = "Klavye bağlanınca yan ışığın ayarı burada görünür."
        elif known is None:
            text = "Yan ışığın ayarı okunuyor..."
        elif e.sled_want is not None or self._send.isActive():
            text = "Klavyeye yazılıyor..."
        else:
            text = "Klavyedeki yan ışık ayarı aşağıda."
        if self.state.text() != text:
            self.state.setText(text)
        ready = connected and known is not None
        if self.body.isVisibleTo(self) != ready:
            self.body.setVisible(ready)
        busy = self._send.isActive() or e.sled_want is not None or any(s.isSliderDown() for s, _ in self.sliders.values())
        if known is not None and known != self._shown and not busy:
            self._shown = list(known)
            self._local = None
            self._apply(known)
