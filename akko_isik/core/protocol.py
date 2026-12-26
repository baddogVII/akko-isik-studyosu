"""Akko 5075B Plus (VID 3151 / PID 4015, stok RongYuan firmware) USB HID protokolü.

Doğrulanmış kurallar:
- Vendor arayüzü usage_page 0xFFFF, usage 0x02. 64 bayt feature report, başa rapor kimliği 0x00.
- 0x0D canlı çerçeve flash'a yazmaz; seviyeler 0..6 (9+ firmware hatası).
- Müzik modu (20) opt alt yarısı renk bayrağı: 0 klavyenin renkleri, 1 dönen renk döngüsü,
  2 çubuk kırmızı + çubuk dışı bütün tuşlar yeşil, 3 hep kırmızı, 4 VERİLEN RGB, 5+ hiçbir şey çizmez.
- Müzik modu alt modları (opt üst yarısı): 0 Dik (16 sütun alttan dolar), 1 Ayrı (6 satır ortadan iki yana açılır),
  2 Kesişme (6 satır soldan sağa dolar). Ayrıntı: .claude/notlar/klavye_bulgulari.md
- Eski ayarın bayrağını taşımak çubukları görünmez yapar: music_params() kullan.
"""
import threading
import time

VID, PID = 0x3151, 0x4015
USAGE_PAGE, USAGE = 0xFFFF, 0x02
COLS, MAXLV = 16, 6
MODE_MUSIC1, MODE_MUSIC2, MODE_SPRING = 20, 22, 11
OPT_DIK, OPT_AYRI, OPT_KESISME = 0, 1, 2
FLAG_PALETTE, FLAG_CYCLE, FLAG_REDGREEN, FLAG_COLOR = 0, 1, 2, 4
CYCLE = "cycle"            # set_color(CYCLE): klavyenin kendi dönen renk döngüsü (bayrak 1)
FALLBACK_PARAMS = [MODE_SPRING, 3, 4, 0x17, 255, 255, 255]     # fabrika efekti (Spring)
# Klavyeye giden her paketin ilk baytı bu listedeyse gönderilmez (.claude/notlar/klavye_bulgulari.md, 23 Aralık 2026).
# 0x02 fabrika sıfırlama; 0x7F/0xAC/0x2C/0x30/0x12/0x0F tehlikeli ya da bilinmeyen; 0x0A/0x06/0x0B biçimi çözülmedi;
# 0x05/0x09/0x10/0x13/0x15/0x16 (profil, tuş ataması, makro) klavyede denenene kadar kapalı.
NEVER_SEND = frozenset({0x02, 0x05, 0x06, 0x09, 0x0A, 0x0B, 0x0F, 0x10, 0x12, 0x13, 0x15, 0x16,
                        0x2C, 0x30, 0x7F, 0xAC})
MODE_MIN, MODE_MAX = 1, 24     # firmware yalnızca 1..24'ü çizer; 0x07 numarayı denetlemeden kalıcı belleğe yazar


# Yan ışık (0x08 yaz / 0x88 oku; analiz, firmware ve Cloud Driver kodundan, klavyede denenmedi). 0x08 KALICI
# belleğe yazar: yalnızca Deneysel testte, kullanıcı başlatınca ve eski ayar okunup saklandıktan sonra kullanılır.
SLED_MODES = {0: "Off", 1: "Always On", 2: "Breathing", 3: "Neon", 4: "Wave", 5: "Steady Flow"}
SLED_FACTORY = [4, 3, 4, 0x07, 255, 255, 255]


def valid_sled(p):
    """Yan ışık ayarı geçerli mi: mod 0..5, hız 0..4, parlaklık 0..4, 7 bayt."""
    try:
        return len(p) == 7 and int(p[0]) in SLED_MODES and 0 <= int(p[1]) <= 4 and 0 <= int(p[2]) <= 4
    except (TypeError, ValueError):
        return False


def valid_mode(p):
    """Işık ayarının mod numarası klavyenin çizebildiği aralıkta mı (değilse klavye kalıcı olarak karanlık kalır)."""
    try:
        return MODE_MIN <= int(p[0]) <= MODE_MAX
    except (TypeError, ValueError, IndexError):
        return False


def music_params(color=None, mode=MODE_MUSIC1, option=OPT_DIK):
    """color: None = klavyenin renkleri, CYCLE = dönen renk döngüsü, (R,G,B) = tek renk."""
    if color is None:
        return [mode, 4, 4, (option << 4) | FLAG_PALETTE, 180, 180, 180]
    if color == CYCLE:
        return [mode, 4, 4, (option << 4) | FLAG_CYCLE, 180, 180, 180]
    r, g, b = (max(0, min(255, int(v))) for v in color)
    return [mode, 4, 4, (option << 4) | FLAG_COLOR, r, g, b]


def parse_hex(text):
    t = str(text or "").strip().lstrip("#")
    if len(t) != 6:
        return None
    try:
        return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def _checksum(b, idx):
    b[idx] = (0xFF - (sum(b[:idx]) & 0xFF)) & 0xFF


def cmd(op, args=(), bit8=False):
    b = [0] * 64
    b[0] = op
    for i, a in enumerate(args):
        b[1 + i] = a
    _checksum(b, 8 if bit8 else 7)
    return b


def viz_frame(cols):
    """Dik alt modu: 16 sütun yüksekliği -> 0x0D paketi (bant 1..16)."""
    b = [0] * 64
    b[0] = 0x0D
    _checksum(b, 7)
    for i, v in enumerate(list(cols)[:COLS]):
        b[9 + i] = max(0, min(MAXLV, int(v)))
    return b


def raw_bands(bands):
    """0x0D paketi, bantlar doğrudan (bant k = bayt 8+k). Kesişme alt modu için: bant 2r ve 2r+1 = satır r."""
    b = [0] * 64
    b[0] = 0x0D
    _checksum(b, 7)
    for k, v in enumerate(list(bands)[:32]):
        b[8 + k] = max(0, min(MAXLV, int(v)))
    return b


class Keyboard:
    # SET_LEDPARAM (0x07) klavyenin kalıcı belleğine yazar (kablo çıkarılıp takılınca ayar duruyor; Aralık 2026).
    # Belleği korumak için iki yazma arasında en az bu kadar beklenir; aradaki değişikliklerden yalnızca sonuncusu gider.
    MIN_WRITE_GAP = 1.0
    # İki rapor arasında en az bu kadar beklenir (sharkfin: RongYuan klavyeleri ~12 ms'den sık raporda takılabiliyor).
    MIN_SEND_GAP = 0.012

    """Bağlan (eski ayarı kaydet, müzik moduna geç), canlı çiz, eski ayarı geri yükle."""

    def __init__(self, hid_module):
        self.hid = hid_module
        self.dev = None
        self.saved = None
        self.params = music_params(None)       # klavyede olması istenen ışık ayarı (SET_LEDPARAM)
        self.sent = None                       # klavyeye en son yazılan ayar
        self.writes = 0
        self._last_write = -1e9
        self._last_send = -1e9
        self.closed = False
        self._hb = 0.0
        self.lock = threading.Lock()
        self.keep_on_exit = False              # boyanan desen gösteriliyorsa çıkışta eski ayara dönülmez
        self.info = None                       # klavyenin kimlik bilgisi: {"vid", "pid", "device_id", "usb_rev"}
        self._usb = {}

    def _open(self):
        for d in self.hid.enumerate(VID, PID):
            if d["usage_page"] == USAGE_PAGE and d["usage"] == USAGE:
                dev = self.hid.device()
                dev.open_path(d["path"])
                self._usb = d
                return dev
        return None

    def _drop(self):
        try:
            if self.dev is not None:
                self.dev.close()
        except Exception:
            pass
        self.dev = None
        self.sent = None

    def _send(self, buf):
        if buf[0] in NEVER_SEND:                       # kilit: yasak komut asla klavyeye gitmez
            return False
        left = self.MIN_SEND_GAP - (time.monotonic() - self._last_send)
        if left > 0:                                   # aynı karede ikinci paket: kısa bekle
            time.sleep(left)
        self._last_send = time.monotonic()
        try:
            ok = self.dev.send_feature_report(bytes([0x00] + buf)) >= 0
        except (OSError, ValueError, AttributeError):
            ok = False
        if not ok:
            self._drop()
        return ok

    def _read_ledparam(self, tries=5, wait=0.3, op=0x87):
        for _ in range(tries):
            if not self._send(cmd(op)):
                return None
            time.sleep(0.02)
            try:
                r = list(self.dev.get_feature_report(0x00, 65))
            except (OSError, ValueError):
                return None
            r = r[1:] if len(r) == 65 else r
            if r and r[0] == op:
                return list(r[1:8])
            time.sleep(wait)
        return None

    def connect(self):
        with self.lock:
            if self.closed:
                return False
            try:
                self.dev = self._open()
            except OSError:
                self.dev = None
            if self.dev is None:
                return False
            cur = self._read_ledparam()
            if cur is None:
                self._drop()
                return False
            if self.info is None:
                self.info = self._read_info()
            if self.saved is None:
                ours = cur[0] in (MODE_MUSIC1, MODE_MUSIC2) and list(cur[1:3]) == [4, 4]
                # bizim müzik ayarımız (önceki oturum çökmüş) ya da geçersiz bir mod (ör. eski mod 25 denemesi):
                # çıkışta fabrika efektine dön
                self.saved = list(FALLBACK_PARAMS) if ours or not valid_mode(cur) else list(cur)
            if list(cur) == self.params:            # klavyede zaten istenen ayar var: belleğe yazma
                self.sent = list(cur)
                return True
            if not self._gap_ok():                   # az önce yazıldı: set_params süre dolunca yazar
                return True
            ok = self._write(self.params)
            time.sleep(0.2)
            return ok

    def _read_info(self):
        """Kimlik bilgisi. 0x8F (GET_INFOR) yalnızca okuma: yanıt '8F 8D 04 …', cihaz kimliği küçük uçlu (1165)."""
        rev = self._usb.get("release_number")
        info = {"vid": VID, "pid": PID, "device_id": None,
                "usb_rev": rev if isinstance(rev, int) and rev > 0 else None}
        r = self._read_ledparam(tries=2, wait=0.1, op=0x8F)
        if r:
            info["device_id"] = r[0] | (r[1] << 8)
        return info

    def _gap_ok(self):
        return time.monotonic() - self._last_write >= self.MIN_WRITE_GAP

    @property
    def music(self):
        return self.params[0] in (MODE_MUSIC1, MODE_MUSIC2)

    def _write(self, p):
        if not valid_mode(p):                          # kilit: 1..24 dışı mod asla klavyeye gitmez
            return False
        ok = self._send(cmd(0x07, p, bit8=True))
        if ok:
            self.sent = list(p)
            self.writes += 1
            self._last_write = time.monotonic()
        return ok

    def set_params(self, p):
        """İstenen ışık ayarı. Klavyeye yalnızca farklıysa ve son yazmadan beri MIN_WRITE_GAP geçtiyse yazılır;
        motor her karede çağırdığı için bekleyen son değer süre dolunca gider."""
        p = [max(0, min(255, int(v))) for v in p]
        if not valid_mode(p):                          # kilit: geçersiz modu yok say, önceki ayar kalsın
            return True
        with self.lock:
            self.params = p
            if self.closed or self.dev is None:
                return False
            if p == self.sent or not self._gap_ok():
                return True
            return self._write(p)

    def set_color(self, color):
        """Müzik modu çubuk rengi (None = klavyenin renkleri, CYCLE, (R,G,B))."""
        return self.set_params(music_params(color))

    def show_bands(self, bands):
        with self.lock:
            if self.closed or self.dev is None:
                return False
            return self._send(raw_bands(bands))

    def live_color(self, rgb):
        """0x0E: bütün klavyenin rengi, canlı (Işık Gölgesi / mod 21'de). Belleğe yazmaz."""
        r, g, b = (max(0, min(255, int(v))) for v in rgb)
        with self.lock:
            if self.closed or self.dev is None:
                return False
            return self._send(cmd(0x0E, [r, g, b, 0xFF]))

    def heartbeat(self, now, every=2.0):
        """Çizim gönderilmeyen modlarda bağlantıyı denetler (ayarı okuyarak)."""
        if now - self._hb < every:
            return True
        self._hb = now
        with self.lock:
            if self.closed or self.dev is None:
                return False
            # Kısa deneme: klavye yavaşsa animasyon uzun süre donmasın (bağlantı kopmuşsa motor yeniden bağlanır)
            return self._read_ledparam(tries=3, wait=0.05) is not None

    def show(self, cols):
        with self.lock:
            if self.closed or self.dev is None:
                return False
            return self._send(viz_frame(cols))

    def can_write(self):
        """Kalıcı yazma için en kısa süre (MIN_WRITE_GAP) geçti mi."""
        return time.monotonic() - self._last_write >= self.MIN_WRITE_GAP

    def read_sled(self):
        """Yan ışık ayarı (0x88): [mod, hız, parlaklık, seçenek, R, G, B] ya da None. Belleğe yazmaz."""
        with self.lock:
            if self.closed or self.dev is None:
                return None
            return self._read_ledparam(tries=3, wait=0.05, op=0x88)

    def write_sled(self, p):
        """Yan ışık ayarı (0x08). KALICI belleğe yazar. Geçersiz ayar asla gönderilmez."""
        p = [max(0, min(255, int(v))) for v in p]
        if not valid_sled(p):
            return False
        with self.lock:
            if self.closed or self.dev is None:
                return False
            left = self.MIN_WRITE_GAP - (time.monotonic() - self._last_write)
            if left > 0:
                time.sleep(left)
            ok = self._send(cmd(0x08, p, bit8=True))
            if ok:
                self.writes += 1
                self._last_write = time.monotonic()
            return ok

    def upload_userpic(self, packets, page_gap=0.1):
        """Tuş tuş renk deseni (0x0C, 7 sayfa). KALICI belleğe yazar; yalnızca kullanıcı "Apply" deyince,
        paint.py'deki kurallarla çağrılır. Sayfa sayısı ve biçimi burada da denetlenir."""
        if len(packets) != 7 or any(len(b) != 64 or b[0] != 0x0C or b[4] != n for n, b in enumerate(packets)):
            return False
        with self.lock:
            if self.closed or self.dev is None:
                return False
            for n, b in enumerate(packets):
                if n:
                    time.sleep(page_gap)
                if not self._send(b):
                    return False              # bir sayfa gitmediyse sonrakiler (ve yazma sayfası 6) gönderilmez
            self.writes += 1
            self._last_write = time.monotonic()
            return True

    def release(self, final=False):
        with self.lock:
            if self.closed:
                return
            if self.dev is None and self.saved is not None:
                try:
                    self.dev = self._open()
                except OSError:
                    self.dev = None
            if self.dev is not None:
                self._send(viz_frame([0] * COLS))
                if self.saved is not None and self.dev is not None and not self.keep_on_exit:
                    current = self.sent if self.sent is not None else self._read_ledparam(tries=2, wait=0.05)
                    if current != self.saved:            # eski ayar zaten klavyedeyse belleğe yeniden yazma
                        left = self.MIN_WRITE_GAP - (time.monotonic() - self._last_write)
                        if left > 0:                     # yazmalar arasındaki en kısa süreye uy
                            time.sleep(left)
                        self._write(self.saved)
            self._drop()
            self.saved = None
            if final:
                self.closed = True


class FakeHid:
    """Testler için sahte hid modülü."""

    def __init__(self, ledparam=(1, 3, 4, 0x07, 255, 0, 128)):
        self.ledparam = list(ledparam)
        self.sledparam = list(SLED_FACTORY)
        self.query = 0x87
        self.frames, self.commands, self.live, self.bands = [], [], [], []
        self.userpic = []                      # 0x0C sayfaları (tam 64 bayt)
        self.plugged = True
        fake = self

        class _Dev:
            def open_path(self, path):
                pass

            def send_feature_report(self, data):
                if not fake.plugged:
                    return -1
                b = list(data[1:])
                fake.commands.append(b[:9])
                if b[0] == 0x07:
                    fake.ledparam = b[1:8]
                elif b[0] == 0x08:
                    fake.sledparam = b[1:8]
                elif b[0] in (0x87, 0x88, 0x8F):
                    fake.query = b[0]
                elif b[0] == 0x0D:
                    fake.frames.append(b[9:25])
                    fake.bands.append(b[8:20])
                elif b[0] == 0x0E:
                    fake.live.append(tuple(b[1:4]))
                elif b[0] == 0x0C:
                    fake.userpic.append(b)
                return len(data)

            def get_feature_report(self, rid, n):
                if fake.query == 0x88:
                    return [0, 0x88] + fake.sledparam + [0] * 56
                if fake.query == 0x8F:
                    return [0, 0x8F, 0x8D, 0x04] + [0] * 61
                return [0, 0x87] + fake.ledparam + [0] * 56

            def close(self):
                pass

        self._Dev = _Dev

    def enumerate(self, vid=0, pid=0):
        return [{"usage_page": USAGE_PAGE, "usage": USAGE, "path": b"fake"}] if self.plugged else []

    def device(self):
        return self._Dev()
