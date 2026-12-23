"""Qt köprüsü: arayüz komutlarını kuyruğa alır, kısa aralıklarla arka uca iletir; durum değişince sinyal yayar."""
from PySide6.QtCore import QObject, QTimer, Signal

from .state import CommandQueue, inspector_state


class Bridge(QObject):
    inspector_changed = Signal(object)          # InspectorState

    FLUSH_MS = 60                               # sürgü sürüklenirken en fazla ~16 komut/sn

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        self.queue = CommandQueue(controller)
        self._timer = QTimer(self, singleShot=True, interval=self.FLUSH_MS)
        self._timer.timeout.connect(self.queue.flush)

    def send(self, cmd):
        self.queue.push(cmd)
        self._timer.start()

    def busy(self):
        """Kuyrukta henüz gönderilmemiş komut var mı (arayüz bu sırada kendi değerlerini ezmesin)."""
        return len(self.queue) > 0 or self._timer.isActive()

    def refresh(self):
        self.inspector_changed.emit(inspector_state(self.c))
