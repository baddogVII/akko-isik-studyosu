"""Windows çerçevesi olmayan pencere: ince koyu başlık şeridi (sürükle, çift tıkla büyüt) ve kendi
küçült/büyüt/kapat düğmeleri. Kenarlardan boyutlandırma ve Windows'un kenara yaslama (snap) özelliği
Qt'nin startSystemMove/startSystemResize çağrılarıyla işletim sistemine bırakılır."""
from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QWidget

EDGE = 6          # kenardan bu kadar piksel içeride boyutlandırma imleci çıkar
HEIGHT = 34


class TitleBar(QWidget):
    def __init__(self, win, title=""):
        super().__init__(win)
        self.win = win
        self.setObjectName("titleBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(HEIGHT)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 0, 0, 0)
        h.setSpacing(0)
        self.label = QLabel(title)
        self.label.setObjectName("titleText")
        h.addWidget(self.label)
        h.addStretch(1)
        self.btn_min = self._button("\u2013", "winBtn", win.showMinimized)
        self.btn_max = self._button("\u25A1", "winBtn", self.toggle_max)
        self.btn_close = self._button("\u2715", "winClose", win.close)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            h.addWidget(b)

    def _button(self, text, name, fn):
        b = QPushButton(text)
        b.setObjectName(name)
        b.setFixedSize(46, HEIGHT)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(fn)
        return b

    def toggle_max(self):
        if self.win.isMaximized():
            self.win.showNormal()
        else:
            self.win.showMaximized()

    def sync(self):
        self.btn_max.setText("\u2750" if self.win.isMaximized() else "\u25A1")

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.win.windowHandle():
            self.win.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.toggle_max()


class EdgeResizer(QObject):
    """Uygulama genelinde fare olaylarını izler; pencere kenarına yakınsa imleci değiştirir ve
    basılınca boyutlandırmayı işletim sistemine başlatır."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._cursor = False
        QApplication.instance().installEventFilter(self)

    def _edges(self, gpos):
        w = self.win
        if w.isMaximized() or w.isFullScreen():
            return Qt.Edges()
        p = w.mapFromGlobal(gpos)
        x, y, wd, ht = p.x(), p.y(), w.width(), w.height()
        if not (-1 <= x <= wd and -1 <= y <= ht):
            return Qt.Edges()
        e = Qt.Edges()
        if x < EDGE:
            e |= Qt.LeftEdge
        elif x >= wd - EDGE:
            e |= Qt.RightEdge
        if y < EDGE:
            e |= Qt.TopEdge
        elif y >= ht - EDGE:
            e |= Qt.BottomEdge
        return e

    @staticmethod
    def _shape(e):
        if e in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            return Qt.SizeFDiagCursor
        if e in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            return Qt.SizeBDiagCursor
        if e & (Qt.LeftEdge | Qt.RightEdge):
            return Qt.SizeHorCursor
        return Qt.SizeVerCursor

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in (QEvent.MouseMove, QEvent.HoverMove, QEvent.MouseButtonPress):
            return False
        if not isinstance(obj, QWidget) or obj.window() is not self.win:
            return False
        gpos = ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else QPoint()
        e = self._edges(gpos)
        if t == QEvent.MouseButtonPress:
            if e and ev.button() == Qt.LeftButton and self.win.windowHandle():
                self.win.windowHandle().startSystemResize(e)
                return True
            return False
        if e:
            if not self._cursor:
                QApplication.setOverrideCursor(self._shape(e))
                self._cursor = True
            else:
                QApplication.changeOverrideCursor(self._shape(e))
        elif self._cursor:
            QApplication.restoreOverrideCursor()
            self._cursor = False
        return False
