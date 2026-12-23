"""Tepsi simgesi (QSystemTrayIcon) denetçisi: pencereyi aç, ışıkları aç/kapat, profil ve efekt seç, çık.

Pencerenin kapatma düğmesi uygulamayı kapatmaz, tepsiye gizler (MainWindow.closeEvent); çıkış buradaki Quit ile.
Menü, ayarlar değişince (Controller.listeners) arayüz iş parçacığında yenilenir."""
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import APP_TITLE, VERSION_LABEL
from ..core.akko_modes import AKKO, MODES as AKKO_MODES, key_of as akko_key
from ..core.effects import EFFECTS
from . import strings_en as EN, theme


class TrayController(QObject):
    def __init__(self, app, win, ctrl):
        super().__init__(app)
        self.win, self.c = win, ctrl
        self.icon = QSystemTrayIcon(theme.app_icon(), app)
        self.icon.setToolTip("%s %s" % (APP_TITLE, VERSION_LABEL))
        self.menu = QMenu()
        act_open = QAction("Open window", self.menu)
        act_open.triggered.connect(win.show_and_raise)
        self.act_power = QAction("", self.menu)
        self.act_power.triggered.connect(lambda: ctrl.update({"enabled": not ctrl.settings["enabled"]}))
        self.profile_menu = QMenu("Profile", self.menu)
        self.profile_group = QActionGroup(self.profile_menu)
        self.profile_group.setExclusive(True)
        self._profile_names = None
        effect_menu = QMenu("Effect", self.menu)
        group = QActionGroup(effect_menu)
        group.setExclusive(True)
        self.effect_actions = {}
        for title, entries in (("EclypseRGB", [(k, EN.effect_name(k)) for k, _, _, _, _ in EFFECTS]),
                               ("AkkoRGB", [(akko_key(m[0]), EN.effect_name(akko_key(m[0]))) for m in AKKO_MODES
                                            if not AKKO[akko_key(m[0])]["off"]])):
            part = QMenu(title, effect_menu)
            for key, name in entries:
                a = QAction(name, part, checkable=True)
                a.triggered.connect(lambda _=False, k=key: ctrl.update({"effect": k}))
                group.addAction(a)
                part.addAction(a)
                self.effect_actions[key] = a
            effect_menu.addMenu(part)
        act_quit = QAction("Quit", self.menu)
        act_quit.triggered.connect(win.quit_requested.emit)
        self.menu.addAction(act_open)
        self.menu.addAction(self.act_power)
        self.menu.addSeparator()
        self.menu.addMenu(self.profile_menu)
        self.menu.addMenu(effect_menu)
        self.menu.addSeparator()
        self.menu.addAction(act_quit)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        ctrl.listeners.append(lambda: QTimer.singleShot(0, self.refresh))
        self.refresh()
        self.icon.show()

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.win.show_and_raise()

    def _rebuild_profiles(self, names):
        self._profile_names = names
        for a in self.profile_group.actions():
            self.profile_group.removeAction(a)
        self.profile_menu.clear()
        for name in names:
            a = QAction(name, self.profile_menu, checkable=True)
            a.triggered.connect(lambda _=False, n=name: self.win.switch_profile(n))
            self.profile_group.addAction(a)
            self.profile_menu.addAction(a)

    def refresh(self):
        s = self.c.settings
        self.act_power.setText("Stop lights" if s["enabled"] else "Start lights")
        names = self.c.profile_names()
        if names != self._profile_names:
            self._rebuild_profiles(names)
        dirty = self.c.profile_dirty()
        for a in self.profile_group.actions():
            cur = a.text().rstrip(" ●") == s["profile"]
            a.setChecked(cur)
            want = s["profile"] + (" ●" if dirty else "") if cur else a.text().rstrip(" ●")
            if a.text() != want:
                a.setText(want)
        a = self.effect_actions.get(s["effect"])
        if a:
            a.setChecked(True)
        elif self.effect_actions:              # Custom deseni: listedeki hiçbir efekt seçili görünmesin
            for act in self.effect_actions.values():
                act.setChecked(False)

    def hide(self):
        self.icon.hide()

    def showMessage(self, *args):
        self.icon.showMessage(*args)
