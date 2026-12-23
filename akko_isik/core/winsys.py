"""Windows yardımcıları: genel tuş kancası, boşta kalma süresi, Windows açılışında başlatma."""
import os
import sys
import threading

from .. import APP_NAME
from .layout import E

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
IS_WIN = sys.platform == "win32"


def launch_command(hidden=True):
    if getattr(sys, "frozen", False):
        c = '"%s"' % sys.executable
    else:
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        main = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "main.py"))
        c = '"%s" "%s"' % (pyw if os.path.exists(pyw) else exe, main)
    return c + (" --gizli" if hidden else "")


def get_autostart():
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def migrate_autostart(legacy_name):
    """Ad değişikliği: eski adlı Windows başlangıç kaydı (Run anahtarı) silinir; açıksa yeni adla yazılır.
    Kayıt taşındıysa True."""
    if not IS_WIN or not legacy_name or legacy_name == APP_NAME:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
            try:
                winreg.QueryValueEx(k, legacy_name)
            except OSError:
                return False
            winreg.DeleteValue(k, legacy_name)
    except OSError:
        return False
    return set_autostart(True)


def set_autostart(on):
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


_LII = None


def idle_seconds():
    global _LII
    if not IS_WIN:
        return 0.0
    import ctypes
    from ctypes import wintypes

    if _LII is None:                                  # yapı bir kez tanımlanır
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
        _LII = LASTINPUTINFO

    li = _LII(ctypes.sizeof(_LII), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
        return 0.0
    now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((now - li.dwTime) & 0xFFFFFFFF) / 1000.0


class SystemLoad:
    """İşlemci ve bellek kullanımı (yüzde), arayüzün alt köşesi için. Ek paket gerektirmez: Windows'ta
    GetSystemTimes / GlobalMemoryStatusEx, Linux'ta /proc. sample() iki çağrı arasındaki işlemci yükünü verir."""

    def __init__(self):
        self._prev = None

    def _cpu_times(self):
        if IS_WIN:
            import ctypes
            from ctypes import wintypes
            idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                return None
            v = lambda f: (f.dwHighDateTime << 32) | f.dwLowDateTime
            return v(idle), v(kernel) + v(user)          # kernel süresi boşta süreyi de içerir
        try:
            with open("/proc/stat") as f:
                parts = [int(x) for x in f.readline().split()[1:]]
            return parts[3] + parts[4], sum(parts)
        except (OSError, ValueError, IndexError):
            return None

    def _ram(self):
        if IS_WIN:
            import ctypes

            class MEM(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
                           [(n, ctypes.c_ulonglong) for n in ("total", "avail", "ptotal", "pavail", "vtotal",
                                                              "vavail", "xavail")]
            m = MEM()
            m.dwLength = ctypes.sizeof(MEM)
            return float(m.dwMemoryLoad) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
        try:
            info = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    k, v = line.split(":", 1)
                    info[k] = int(v.split()[0])
            return 100.0 * (1 - info["MemAvailable"] / info["MemTotal"])
        except (OSError, ValueError, KeyError, ZeroDivisionError):
            return None

    def sample(self):
        """(cpu %, ram %); bilinmeyen değer None. İlk çağrıda cpu None (karşılaştıracak örnek yok)."""
        cpu, now = None, self._cpu_times()
        if now and self._prev:
            idle, total = now[0] - self._prev[0], now[1] - self._prev[1]
            if total > 0:
                cpu = max(0.0, min(100.0, 100.0 * (1 - idle / total)))
        self._prev = now
        return cpu, self._ram()


def start_power_watch(on_suspend, on_resume):
    """Uyku/uyanma bildirimi (pencere gerektirmez). on_suspend Windows'un iş parçacığında çağrılır ve uyku,
    o dönene kadar (en fazla ~2 sn) bekler. Kayıt tanıtıcısı döner; başarısızsa RuntimeError."""
    import ctypes
    from ctypes import wintypes

    PBT_APMSUSPEND, PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC = 0x4, 0x7, 0x12
    DEVICE_NOTIFY_CALLBACK = 2
    CALLBACK = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p)

    class SUBSCRIBE(ctypes.Structure):
        _fields_ = [("Callback", CALLBACK), ("Context", ctypes.c_void_p)]

    state = {"asleep": False}

    def cb(_ctx, kind, _setting):
        try:
            if kind == PBT_APMSUSPEND and not state["asleep"]:
                state["asleep"] = True
                on_suspend()
            elif kind in (PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC) and state["asleep"]:
                state["asleep"] = False
                on_resume()
        except Exception:
            pass
        return 0

    powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
    fn = powrprof.PowerRegisterSuspendResumeNotification
    fn.argtypes = (wintypes.DWORD, ctypes.POINTER(SUBSCRIBE), ctypes.POINTER(ctypes.c_void_p))
    fn.restype = wintypes.DWORD
    params = SUBSCRIBE(CALLBACK(cb), None)
    handle = ctypes.c_void_p()
    err = fn(DEVICE_NOTIFY_CALLBACK, ctypes.byref(params), ctypes.byref(handle))
    if err:
        raise RuntimeError("Uyku bildirimi kaydedilemedi (hata %d)" % err)
    start_power_watch._keep = (params, handle)        # çöp toplayıcı geri çağrıyı silmesin
    return handle


REHOOK_MS = 10 * 60 * 1000


def start_key_hook(on_key):
    """Genel düşük seviye klavye kancası. on_key(scan_code, basildi_mi). Tuşlar kaydedilmez.

    Windows, yanıtı geciken bir kancayı haber vermeden kaldırabilir (bilgisayar çok yoğunken). Bu yüzden
    kanca REHOOK_MS'de bir yeniden kurulur: önce yenisi, sonra eskisi kaldırılır."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    WH_KEYBOARD_LL = 13
    DOWN, UP = (0x100, 0x104), (0x101, 0x105)

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_size_t)]

    LRESULT = ctypes.c_ssize_t
    HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = (wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallNextHookEx.restype = LRESULT
    user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
    user32.GetMessageW.restype = wintypes.BOOL
    kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.SetTimer.argtypes = (wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p)
    user32.SetTimer.restype = ctypes.c_size_t
    WM_TIMER = 0x0113

    held, ready, state = set(), threading.Event(), {}

    def proc(n_code, w_param, l_param):
        if n_code == 0:
            k = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if not (k.flags & 0x10):
                code = (k.scanCode & 0xFF) | (E if k.flags & 0x01 else 0)
                if w_param in DOWN and code not in held:
                    held.add(code)
                    on_key(code, True)
                elif w_param in UP and code in held:
                    held.discard(code)
                    on_key(code, False)
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    def install():
        return user32.SetWindowsHookExW(WH_KEYBOARD_LL, state["proc"], kernel32.GetModuleHandleW(None), 0)

    def loop():
        state["proc"] = HOOKPROC(proc)
        state["hook"] = install()
        ready.set()
        if not state["hook"]:
            return
        user32.SetTimer(None, 0, REHOOK_MS, None)          # bu iş parçacığına WM_TIMER gönderir
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_TIMER and msg.hWnd is None:
                new = install()
                if new:
                    old, state["hook"] = state["hook"], new
                    user32.UnhookWindowsHookEx(old)
                    held.clear()                            # kancasız kalınan sürede kaçan bırakmalar takılmasın
                continue
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    threading.Thread(target=loop, daemon=True, name="tus-kancasi").start()
    ready.wait(3)
    if not state.get("hook"):
        raise RuntimeError("Tuş kancası kurulamadı (hata %d)" % ctypes.get_last_error())
