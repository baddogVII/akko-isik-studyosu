"""Uygulama girişi: tek kopya, tepsi simgesi, motor, pencere.

Seçenekler:
  --gizli              pencere açmadan tepside başla (Windows açılışı için)
  --demo               klavye olmadan, yalnızca önizleme
  --ekran-goruntusu D  önizleme modunda birkaç ekran görüntüsünü D klasörüne kaydedip çık (CI testi)
"""
import argparse
import logging
import logging.handlers
import os
import sys
import traceback

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import APP_NAME, APP_TITLE, MAIN_APP_NAME, PREVIEW, VERSION_LABEL, __version__
from .core import layout, settings as S
from .core.akko_modes import MODES as AKKO_MODES, key_of as akko_key
from .core.effects import EFFECTS
from .core.engine import Controller, Engine
from .core.winsys import IS_WIN, start_key_hook, start_power_watch
from .ui import theme
from .ui.main_window import MainWindow

log = logging.getLogger("akko")


def _server_name(name=None):
    return "%s-%s" % (name or APP_NAME, os.environ.get("USERNAME") or os.environ.get("USER") or "kullanici")


def _signal_running(msg, name=None):
    """Çalışan bir kopya varsa ona mesaj gönderir ve True döner."""
    sock = QLocalSocket()
    sock.connectToServer(_server_name(name))
    if sock.waitForConnected(400):
        sock.write(msg)
        sock.flush()
        sock.waitForBytesWritten(400)
        sock.disconnectFromServer()
        return True
    return False


def _build_tray(app, win, ctrl):
    tray = QSystemTrayIcon(theme.app_icon(), app)
    tray.setToolTip("%s %s" % (APP_TITLE, VERSION_LABEL))
    menu = QMenu()
    act_open = QAction("Pencereyi aç", menu)
    act_open.triggered.connect(win.show_and_raise)
    act_power = QAction("", menu)
    act_power.triggered.connect(lambda: ctrl.update({"enabled": not ctrl.settings["enabled"]}))
    sub = QMenu("Efekt", menu)
    group = QActionGroup(sub)
    group.setExclusive(True)
    effect_actions = {}
    for title, entries in (("CustomRGB", [(k, n) for k, n, _, _, _ in EFFECTS]),
                           ("AkkoRGB", [(akko_key(m[0]), m[1]) for m in AKKO_MODES])):
        part = QMenu(title, sub)
        for key, name in entries:
            a = QAction(name, part, checkable=True)
            a.triggered.connect(lambda _=False, k=key: ctrl.update({"effect": k}))
            group.addAction(a)
            part.addAction(a)
            effect_actions[key] = a
        sub.addMenu(part)
    act_quit = QAction("Çıkış", menu)
    act_quit.triggered.connect(win.quit_requested.emit)
    menu.addAction(act_open)
    menu.addAction(act_power)
    menu.addMenu(sub)
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)

    def refresh():
        act_power.setText("Işıkları durdur" if ctrl.settings["enabled"] else "Işıkları başlat")
        a = effect_actions.get(ctrl.settings["effect"])
        if a:
            a.setChecked(True)

    ctrl.listeners.append(lambda: QTimer.singleShot(0, refresh))
    refresh()
    tray.activated.connect(lambda reason: win.show_and_raise()
                           if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
    tray._menu = menu          # çöp toplayıcıdan koru
    tray.show()
    return tray


def _open_color_dialog(win):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    dlg = QColorDialog(QColor("#ff2a2a"), win)
    dlg.setWindowTitle("Renk seç")
    dlg.show()
    return dlg


def _screenshots(app, win, ctrl, out):
    """CI için: birkaç durumun ekran görüntüsünü alır ve çıkar."""
    os.makedirs(out, exist_ok=True)
    steps = []
    held = {}

    def shot(name):
        win.grab().save(os.path.join(out, name))

    def kb_shot(name):
        win.kb.grab().save(os.path.join(out, name))

    steps += [(900, lambda: shot("00_gokkusagi.png")),
              (10, lambda: ctrl.change({"per": {"gokkusagi": {"anim": "sinus"}}})),
              (10, lambda: win.stack.grab().save(os.path.join(out, "00d_customrgb_renk_dugmeleri.png"))),
              (10, lambda: win.seg_btns["akko"].click()), (300, lambda: shot("00e_akkorgb_bolumu_efekt_degismedi.png")),
              (10, lambda: win.seg_btns["custom"].click()),
              (900, lambda: shot("00b_gokkusagi_sinus.png")),
              (10, lambda: ctrl.change({"per": {"gokkusagi": {"anim": "yatay_sag"}}})),
              (900, lambda: shot("00c_gokkusagi_yatay_akis.png")),
              (10, lambda: ctrl.change({"per": {}})),
              (10, lambda: ctrl.update({"effect": "renk_dongusu"})), (900, lambda: kb_shot("01_renk_dongusu.png")),
              (10, lambda: ctrl.update({"effect": "nefes"})), (2000, lambda: shot("02_nefes.png")),
              (10, lambda: win.stack.grab().save(os.path.join(out, "02b_nefes_renk_dugmeleri.png"))),
              (10, lambda: ctrl.update({"effect": "sarj"})),
              (300, lambda: ctrl.key_event(5, True)), (2600, lambda: shot("03_sarj_tasma.png")),
              (10, lambda: ctrl.key_event(5, False)),
              (10, lambda: ctrl.update({"effect": "dalga"})),
              (700, lambda: ctrl.key_event(4, True)), (60, lambda: ctrl.key_event(4, False)),
              (140, lambda: shot("04_dalga.png")),
              (10, lambda: ctrl.update({"effect": "matrix"})), (1500, lambda: shot("04b_matrix_yagmuru.png")),
              (10, lambda: ctrl.update({"effect": "kalp"})), (1400, lambda: shot("04c_kalp_atisi.png")),
              (10, lambda: ctrl.update({"effect": "kum_saati"})), (2500, lambda: shot("04d_kum_saati.png")),
              (10, lambda: ctrl.update({"sim_on": True})),
              (10, lambda: ctrl.change({"effect": "bloklar", "colors": {"bloklar": "#9b5cff"}})),
              (2500, lambda: shot("05_simulasyon.png")),
              (10, lambda: ctrl.update({"sim_on": False})),
              (10, lambda: ctrl.update({"effect": "akko_7"})),
              (10, lambda: ctrl.set_akko({"isilti": False, "color": "#2ee06a", "sub": 1})),
              (700, lambda: shot("05b_akkorgb.png")),
              (10, lambda: win.stack.grab().save(os.path.join(out, "05c_akkorgb_ayrintilar.png"))),
              (10, lambda: ctrl.update({"effect": "akko_11"})), (900, lambda: shot("05d_akkorgb_akan_nehir.png")),
              (10, lambda: win.stack.grab().save(os.path.join(out, "05e_akkorgb_listeler.png"))),
              (10, lambda: held.update(dlg=_open_color_dialog(win))),
              (500, lambda: (held["dlg"].grab().save(os.path.join(out, "05f_renk_secici.png")), held["dlg"].close())),
              (10, lambda: win.tabs.setCurrentIndex(1)), (10, lambda: win.settings_tabs.setCurrentIndex(1)),
              (10, lambda: ctrl.start_experiment("hizli")), (7500, lambda: shot("06b_deneysel_hizli_renk.png")),
              (10, lambda: ctrl.stop_experiment()),
              (10, lambda: ctrl.start_experiment("kesisme")), (12000, lambda: shot("06c_deneysel_kesisme.png")),
              (10, lambda: ctrl.stop_experiment()),
              (10, lambda: ctrl.start_experiment("renk2")), (1500, lambda: shot("06d_deneysel_renk2.png")),
              (10, lambda: ctrl.stop_experiment()),
              (10, lambda: ctrl.start_experiment("ayri")), (1500, lambda: shot("06e_deneysel_ayri.png")),
              (10, lambda: ctrl.stop_experiment()),
              (10, lambda: win.settings_tabs.setCurrentIndex(0)), (10, lambda: win.tabs.setCurrentIndex(0)),
              (10, lambda: win.tabs.setCurrentIndex(1)), (500, lambda: shot("06_ayarlar_sekmesi.png")),
              (10, lambda: win.side_light.grab().save(os.path.join(out, "06f_yan_isik.png"))),
              (10, lambda: win.tabs.setCurrentIndex(0)),
              (10, lambda: ctrl.reset_all()), (800, lambda: shot("07_tumu_varsayilan.png")),
              (10, lambda: ctrl.update({"enabled": False})),
              (400, lambda: shot("08_durduruldu.png")),
              (10, lambda: app.quit())]
    # Adımlar sırayla zincirlenir: uzun tek atımlık zamanlayıcılar kaba (±%5) olduğundan
    # hepsini baştan kurmak sıralarını karıştırıyordu.
    def run(i):
        if i >= len(steps):
            return
        delay, fn = steps[i]

        def fire():
            try:
                fn()
            except Exception:
                with open(os.path.join(out, "hata.txt"), "a", encoding="utf-8") as f:
                    f.write(traceback.format_exc())
            run(i + 1)
        QTimer.singleShot(delay, fire)

    run(0)


def _install_turkish(app):
    """Qt'nin kendi pencereleri (renk seçici, sorular) Türkçe görünsün; çeviri dosyası yoksa İngilizce kalır."""
    try:
        from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
        tr = QTranslator(app)
        if tr.load(QLocale("tr_TR"), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(tr)
            app._tr = tr
    except Exception:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--gizli", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--ekran-goruntusu", metavar="KLASOR")
    a = ap.parse_args(argv)
    shots = a.ekran_goruntusu

    d = S.app_dir() if not shots else os.path.abspath(shots)
    os.makedirs(d, exist_ok=True)
    # Kayıt dosyası en fazla 1 MB; dolunca log.txt.1 olarak saklanır, daha eskisi silinir
    handler = logging.handlers.RotatingFileHandler(os.path.join(d, "log.txt"), maxBytes=1_000_000,
                                                   backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[handler])
    log.info("başlıyor v%s", __version__)

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv if argv is None else [sys.argv[0]] + list(argv))
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setWindowIcon(theme.app_icon())
    app.setStyleSheet(theme.QSS)
    _install_turkish(app)
    app.setQuitOnLastWindowClosed(False)

    def excepthook(t, v, tb):
        msg = "".join(traceback.format_exception(t, v, tb))
        log.error("yakalanmayan hata:\n%s", msg)
        if shots:
            with open(os.path.join(d, "hata.txt"), "a", encoding="utf-8") as f:
                f.write(msg)
    sys.excepthook = excepthook

    # Tek kopya: zaten çalışıyorsa ona "göster" de ve çık
    if not shots and _signal_running(b"gizli" if a.gizli else b"goster"):
        return 0
    server = None
    if not shots:
        QLocalServer.removeServer(_server_name())
        server = QLocalServer()
        server.listen(_server_name())

    hid_module = None
    if not (a.demo or shots) and IS_WIN:
        try:
            import hid as hid_module
        except ImportError:
            QMessageBox.critical(None, APP_TITLE, "hidapi bulunamadı. Komut satırında şunu çalıştırın:\n\n"
                                                  "pip install hidapi")
            return 1

    settings_path = os.path.join(d, "ayarlar.json")
    cfg = S.clean({}) if shots else S.load(settings_path)
    engine = Engine(hid_module, cfg, demo=hid_module is None)
    ctrl = Controller(engine, settings_path)
    background = (not shots) and QSystemTrayIcon.isSystemTrayAvailable()
    win = MainWindow(ctrl, background=background)

    if hid_module is not None:
        def on_key(code, down):
            col = layout.key_column(code)
            if col is not None:
                engine.key_event(col, down)
        try:
            start_key_hook(on_key)
        except RuntimeError as e:
            log.error(str(e))
            QMessageBox.warning(None, APP_TITLE, "Tuş yakalama başlatılamadı. Efektler çalışır ama "
                                                 "tuşlara tepki vermez.\n\n" + str(e))

        try:                                # uykuda klavye eski ışığına döner, uyanınca efekt geri gelir
            start_power_watch(lambda: (log.info("uyku"), engine.suspend()),
                              lambda: (log.info("uyanış"), engine.resume()))
        except (RuntimeError, OSError, AttributeError) as e:
            log.error("uyku bildirimi: %s", e)

    quitting = {"done": False}

    def quit_app():
        if quitting["done"]:
            return
        quitting["done"] = True
        log.info("kapanıyor")
        win.timer.stop()
        ctrl.shutdown()                     # motoru durdurur, klavyeyi eski ışığına döndürür
        if PREVIEW and not shots:
            _signal_running(b"devam", MAIN_APP_NAME)     # asıl uygulama klavyeyi geri alsın
        if hasattr(win, "tray"):
            win.tray.hide()
        app.quit()

    win.quit_requested.connect(quit_app)
    app.aboutToQuit.connect(lambda: ctrl.shutdown() if not quitting["done"] else None)
    app.commitDataRequest.connect(lambda _m: quit_app())       # Windows oturumu kapanırken

    if server is not None:
        def on_conn():
            sock = server.nextPendingConnection()
            sock.waitForReadyRead(300)
            msg = bytes(sock.readAll())
            if msg == b"duraklat":          # önizleme sürümü açıldı: klavyeyi bırak
                engine.paused = True
            elif msg == b"devam":           # önizleme kapandı: devam et
                engine.paused = False
            elif msg != b"gizli":
                win.show_and_raise()
        server.newConnection.connect(on_conn)

    if PREVIEW and not shots and _signal_running(b"duraklat", MAIN_APP_NAME):
        log.info("asıl uygulama duraklatıldı")
    if background:
        win.tray = _build_tray(app, win, ctrl)
    engine.start()
    if not (a.gizli and background):
        win.show()
    if shots:
        _screenshots(app, win, ctrl, shots)
    code = app.exec()
    if not quitting["done"]:
        ctrl.shutdown()
    log.info("kapandı")
    return code
