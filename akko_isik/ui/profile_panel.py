"""Profiles sayfasının sağ paneli: uygulamanın kendi ışık profilleri (klavyenin belleğine yazılmaz).

Bir profil efekti, hız/parlaklık/renkleri, AkkoRGB ayarlarını, ekran koruyucuyu ve Custom desenini saklar.
Etkin profil kaydedildikten sonra bir ayar değişirse "●" görünür; Save ile kaybolur."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from ..core import settings as S
from . import theme
from .widgets import _h2


class ProfilePanel(QWidget):
    def __init__(self, controller, switch, parent=None):
        super().__init__(parent)
        self.c = controller
        self.switch = switch                 # MainWindow.switch_profile (kaydedilmemiş değişiklik sorusu orada)
        self._shown = None
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 18, 18, 16)
        v.setSpacing(8)
        v.addWidget(_h2("Profiles"))
        self.listw = QListWidget()
        self.listw.setObjectName("profiles")
        self.listw.itemDoubleClicked.connect(lambda it: self.switch(it.data(Qt.UserRole)))
        self.listw.currentItemChanged.connect(lambda *_: self._buttons())
        self.listw.setMinimumHeight(200)
        v.addWidget(self.listw)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.btn_load = QPushButton("Load")
        self.btn_load.clicked.connect(lambda: self._selected() and self.switch(self._selected()))
        self.btn_save = QPushButton("Save")
        self.btn_save.setObjectName("primary")
        self.btn_save.clicked.connect(self.c.profile_save)
        row.addWidget(self.btn_load)
        row.addWidget(self.btn_save)
        v.addLayout(row)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.btn_new = QPushButton("New…")
        self.btn_new.clicked.connect(self.new)
        self.btn_rename = QPushButton("Rename…")
        self.btn_rename.clicked.connect(self.rename)
        self.btn_delete = QPushButton("Delete")
        self.btn_delete.clicked.connect(self.delete)
        for b in (self.btn_new, self.btn_rename, self.btn_delete):
            row2.addWidget(b)
        v.addLayout(row2)
        self.state = QLabel("")
        self.state.setObjectName("note")
        v.addWidget(self.state)
        v.addStretch(1)

    def _selected(self):
        it = self.listw.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _ask_name(self, title, text=""):
        name, ok = QInputDialog.getText(self, title, "Name:", QLineEdit.Normal, text)
        return S.clean_name(name) if ok else None

    def new(self):
        name = self._ask_name("New profile")
        if name and not self.c.profile_new(name):
            QMessageBox.information(self, "New profile", "A profile with this name already exists "
                                    "(or the limit of %d profiles is reached)." % S.MAX_PROFILES)

    def rename(self):
        old = self._selected()
        if not old:
            return
        name = self._ask_name("Rename profile", old)
        if name and name != old and not self.c.profile_rename(old, name):
            QMessageBox.information(self, "Rename profile", "A profile with this name already exists.")

    def delete(self):
        name = self._selected()
        if not name or len(self.c.profile_names()) <= 1:
            return
        if QMessageBox.question(self, "Delete profile", "Delete the profile \u201c%s\u201d?" % name) \
                == QMessageBox.Yes:
            self.c.profile_delete(name)

    def _buttons(self):
        sel = self._selected()
        self.btn_load.setEnabled(bool(sel) and sel != self.c.settings["profile"])
        self.btn_delete.setEnabled(bool(sel) and len(self.c.profile_names()) > 1)
        self.btn_rename.setEnabled(bool(sel))

    def sync(self):
        """Liste ve kaydedilmemiş değişiklik işareti (ayarlar değişince çağrılır)."""
        s = self.c.settings
        dirty = self.c.profile_dirty()
        key = (tuple(self.c.profile_names()), s["profile"], dirty)
        if key != self._shown:
            moved = self._shown is None or self._shown[1] != s["profile"]
            sel = s["profile"] if moved else (self._selected() or s["profile"])      # profil değişince seçim ona
            self._shown = key
            self.listw.blockSignals(True)
            self.listw.clear()
            for name in key[0]:
                cur = name == s["profile"]
                it = QListWidgetItem(name + ("  ●" if cur and dirty else ""))
                it.setData(Qt.UserRole, name)
                if cur:
                    f = QFont(it.font())
                    f.setBold(True)
                    it.setFont(f)
                self.listw.addItem(it)
                if name == sel:
                    self.listw.setCurrentItem(it)
            self.listw.blockSignals(False)
            self.state.setText("● Unsaved changes in \u201c%s\u201d" % s["profile"] if dirty else
                               "All changes saved in \u201c%s\u201d" % s["profile"])
            self.state.setStyleSheet("color: %s;" % (theme.WARN if dirty else theme.MUTED))
        self.btn_save.setEnabled(dirty)
        self._buttons()
