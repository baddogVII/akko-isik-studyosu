"""Custom sayfasının sağ paneli: tuş tuş boyama.

Klavyede tıkla ya da sürükle: tuşlar seçilir ve seçili renge boyanır (Ctrl/Shift ile seçime eklenir).
"Random colour" açıkken her tıklamada farklı renk verilir (Cloud Driver'daki gibi). Desen ekranda serbestçe değişir
ve ayarlarda saklanır; klavyeye yalnızca "Apply to keyboard" ile bir kez gider (kurallar core/paint.py'de)."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..core import paint as P
from ..core.layout import KEYS
from . import theme, tokens
from .widgets import ColorPicker, _h2

SLOT = {k["i"]: str(k["slot"]) for k in KEYS}


def _field(text):
    lb = QLabel(text)
    lb.setObjectName("field")
    return lb


class PaintPanel(QWidget):
    def __init__(self, controller, kb, parent=None):
        super().__init__(parent)
        self.c = controller
        self.kb = kb
        self.pattern = P.clean(controller.settings.get("paint"))
        self.selection = set()
        self.color = tokens.ACCENT_PRIMARY.lower()
        self._save = QTimer(self, singleShot=True, interval=400)     # renk sürüklenirken ayar dosyası sık yazılmasın
        self._save.timeout.connect(self._commit)
        kb.picked.connect(self._picked)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 18, 18, 16)
        v.setSpacing(6)
        v.addWidget(_h2("Per-key colour"))
        v.addSpacing(6)
        v.addWidget(_field("Color"))
        self.picker = ColorPicker()
        self.picker.set_color(self.color)
        self.picker.colorChanged.connect(self._set_color)
        v.addWidget(self.picker)
        sw = QGridLayout()
        sw.setSpacing(6)
        self.swatches = []
        for i, hex_ in enumerate(tokens.SWATCHES):
            b = QPushButton()
            b.setObjectName("swatch")
            b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton#swatch { background: %s; }" % hex_)
            b.clicked.connect(lambda _=False, h=hex_: (self.picker.set_color(h), self._set_color(h.lower())))
            sw.addWidget(b, i // 5, i % 5, Qt.AlignLeft)
        sw.setColumnStretch(5, 1)
        v.addLayout(sw)
        self.random = QCheckBox("Random colour on every click")
        v.addWidget(self.random)
        v.addSpacing(10)

        v.addWidget(_field("Keys"))
        row = QHBoxLayout()
        row.setSpacing(6)
        for text, fn, tip in (("All", self.fill_all, "Select and paint every key"),
                              ("Erase", self.erase, "Turn the selected keys off"),
                              ("Clear", self.clear, "Turn every key off")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        v.addSpacing(14)

        self.btn_apply = QPushButton("Apply to keyboard")
        self.btn_apply.setObjectName("primary")
        self.btn_apply.clicked.connect(self.apply)
        v.addWidget(self.btn_apply)
        self.state = QLabel("")
        self.state.setObjectName("note")
        v.addWidget(self.state)
        v.addStretch(1)
        self._last_text = None

    # ------------------------------------------------------------------ boyama
    def _paint(self, keys, color=None):
        for i in keys:
            c = color or (P.random_color() if self.random.isChecked() else self.color)
            if c is None or c == "#000000":
                self.pattern.pop(SLOT[i], None)
            else:
                self.pattern[SLOT[i]] = c
        self._save.start()

    def _picked(self, keys, add):
        self.selection = (self.selection | set(keys)) if add else set(keys)
        self.kb.set_selected(self.selection)
        self._paint(keys)

    def _set_color(self, hex_):
        self.color = hex_
        if self.selection and not self.random.isChecked():
            self._paint(self.selection, hex_)

    def fill_all(self):
        self.selection = {k["i"] for k in KEYS}
        self.kb.set_selected(self.selection)
        self._paint(self.selection)

    def erase(self):
        self._paint(self.selection, "#000000")

    def clear(self):
        self.pattern = {}
        self.selection = set()
        self.kb.set_selected(self.selection)
        self._save.start()

    def _commit(self):
        if P.clean(self.c.settings.get("paint")) != self.pattern:
            self.c.update({"paint": dict(self.pattern)})

    def apply(self):
        self._save.stop()
        self._commit()
        self.c.apply_paint()

    # ------------------------------------------------------------------ durum
    def pixels(self):
        return P.key_pixels(self.pattern)

    def sync(self):
        """Her karede: klavyedeki desenle karşılaştır, gönderim durumunu göster."""
        e = self.c.engine
        self.c.sync_paint()
        if not self._save.isActive():                # profil değişince desen dışarıdan değişmiş olabilir
            cur = P.clean(self.c.settings.get("paint"))
            if cur != self.pattern:
                self.pattern = cur
        st = e.paint_state
        applied = self.c.settings.get("paint_applied")
        shown = self.c.settings.get("effect") == P.PAINT_KEY
        busy = st in ("pending", "sending", "waiting")
        if busy:
            text, col = ("Wait %d s…" % (int(e.paint_wait) + 1) if st == "waiting" else "Sending…"), theme.MUTED
        elif st == "failed":
            text, col = "Could not send. Try again.", tokens.STATUS_ERROR
        elif applied == self.pattern and shown:
            text, col = ("● Shown on screen only (no keyboard)" if e.demo else "● On the keyboard"), theme.OK
        else:
            text, col = "● Not on the keyboard yet", theme.WARN
        if (text, col) != self._last_text:
            self._last_text = (text, col)
            self.state.setText(text)
            self.state.setStyleSheet("color: %s;" % col)
        self.btn_apply.setEnabled(not busy and not (applied == self.pattern and shown))
