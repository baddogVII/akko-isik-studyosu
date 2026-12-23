"""Motor (efekti hesaplar, klavyeye gönderir) ve Denetleyici (ayarlar, simülasyon, kayıt)."""
import collections
import colorsys
import logging
import math
import threading
import time

from . import settings as S
from .akko_modes import AKKO, item as akko_item, params as akko_params
from .akko_sim import AkkoSim
from .effects import EFFECTS, MAXLV
from .protocol import COLS, CYCLE, OPT_AYRI, SLED_FACTORY, SLED_MODES, Keyboard, music_params, parse_hex, valid_sled
from .winsys import get_autostart, idle_seconds, set_autostart

log = logging.getLogger("akko")
FPS = 30


def color_mode(value):
    """Ayardaki renk değerinden klavye renk kipi: None / CYCLE / (R,G,B)."""
    if value == S.CYCLE:
        return CYCLE
    return parse_hex(value) if value else None


class Lane:
    """Bir efekt hattı: kendi efekt örnekleri ve sanal saati (klavye ve simülasyon ayrı)."""

    def __init__(self):
        self.effects = {k: cls() for k, _, _, cls, _ in EFFECTS}
        self.vt = 0.0
        self.current = None

    def step(self, key, cfg, dt, events):
        if key != self.current:
            self.effects[key].reset()
            self.current = key
        eff = self.effects[key]
        eff.cfg = cfg
        self.vt += dt * cfg["speed"]
        for col, down in events:
            (eff.press if down else eff.release)(col, self.vt)
        raw = eff.frame(self.vt, dt * cfg["speed"])
        return [max(0, min(MAXLV, int(round(v * cfg["intensity"])))) for v in raw]

    def override(self):
        """Etkin efekt geçici bir renk istiyorsa onu döndürür."""
        return self.effects[self.current].color_override(self.vt) if self.current else None

    def live(self, color_value, intensity):
        """Bütün klavye tek renkte çizilecekse (R, G, B): efektin uyarısı ya da LIVE efektin rengi."""
        eff = self.effects[self.current]
        o = eff.live_override(self.vt)
        if o is not None:
            return o
        if not eff.LIVE:
            return None
        c = parse_hex(color_value) if color_value and color_value != S.CYCLE else color_value
        k = min(1.0, intensity)
        return tuple(v * k for v in eff.live(self.vt, c))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in rgb)


# Işık Gölgesi (mod 21): bütün klavyenin rengi 0x0E ile canlı gönderilir (Cloud Driver'ın değerleri)
LIVE_PARAMS = [21, 4, 4, 0x07, 0, 0, 0]

# Deneysel: hızlı renk komutu (0x0E) testi. (bitiş saniyesi, yazı)
FAST_STEPS = [(6.0, "1/4: kırmızı, yeşil, mavi (ikişer saniye)"), (12.0, "2/4: yumuşak renk geçişi"),
              (18.0, "3/4: beyaz nefes (3 kez)"), (20.4, "4/4: 3 kez kırmızı yanıp sönme")]


# Deneysel: Kesişme alt modu (müzik modu, seçenek 0x2_): 6 satır, satır başına 2 bant, satırlar soldan dolar.
KESISME_PARAMS = music_params((0, 255, 0), option=2)
KESISME_STEPS = [(5.0, "1/4: her satırda yalnızca ilk bant dolu. Satır başına 5 tuş bekleniyor (Esc–F4 genişliği)."),
                 (10.0, "2/4: her satırda iki bant dolu. Satır başına 10 tuş bekleniyor (Esc–F9 genişliği)."),
                 (16.0, "3/4: merdiven. Üst satır boş, aşağı indikçe birer tuş artar (en alt satırda 5 tuş)."),
                 (24.0, "4/4: bütün satırlar soldan sağa yavaşça dolup boşalır.")]


# Deneysel: AkkoRGB Dalga'nın (mod 4) alt mod değerleri. Cloud Driver yalnızca 2 (aşağı) ve 3 (yukarı) kullanıyor;
# 0 ve 1'in yatay (soldan sağa / sağdan sola) olup olmadığı denenir.
DALGA_STEPS = [(s * 6.0 + 6.0, s, "%d/4: Dalga, alt mod %d. Dalga hangi yöne akıyor? (%s)" % (s + 1, s, note))
               for s, note in enumerate(("bilinmiyor", "bilinmiyor", "Cloud Driver'da Aşağı", "Cloud Driver'da Yukarı"))]


# Deneysel: müzik modunun renk ayarı 2 ("kırmızı-yeşil karışık"). Renk çubuğun yüksekliğine mi bağlı?
RENK2_PARAMS = [20, 4, 4, 0x02, 180, 180, 180]
RENK2_STEPS = [(8.0, "1/3: merdiven. Sütunlar soldan sağa 1, 2, 3, 4, 5, 6 yükseklikte tekrar eder. Renk yüksekliğe "
                     "göre mi değişiyor (örneğin altta yeşil, üstte kırmızı)?"),
               (14.0, "2/3: bütün sütunlar tam dolu. Hangi renkleri görüyorsun? Satıra göre mi, sütuna göre mi değişiyor?"),
               (20.0, "3/3: bütün sütunlar alçak (2 seviye). Çubukların dışındaki tuşlar da yanıyor mu?")]


def renk2_cols(t):
    """Renk 2 testinde t saniyedeki 16 sütun yüksekliği; test bittiyse None."""
    if t < 8:
        return [float(i % 6 + 1) for i in range(COLS)]
    if t < 14:
        return [float(MAXLV)] * COLS
    if t < 20:
        return [2.0] * COLS
    return None


# Deneysel: müzik modunun Ayrı alt modu (seçenek 0x1_), Kesişme testi gibi tuş tuş ölçmek için. Yeşil.
AYRI_PARAMS = music_params((0, 255, 0), option=1)
AYRI_STEPS = [(6.0, "1/4: her satırda yalnızca ilk bant dolu. Her satırda yanan ilk ve son tuşu not et."),
              (12.0, "2/4: her satırda yalnızca ikinci bant dolu. Yanan bölge birinciden farklı mı?"),
              (18.0, "3/4: her satırda iki bant da dolu."),
              (26.0, "4/4: merdiven. İlk bant en üst satırda 1, her satır aşağı indikçe 1 artar. Her satırda kaç tuş "
                     "yanıyor?")]


def ayri_bands(t):
    """Ayrı testinde t saniyedeki 12 bant (satır başına 2); test bittiyse None."""
    if t < 6:
        return [6, 0] * 6
    if t < 12:
        return [0, 6] * 6
    if t < 18:
        return [6, 6] * 6
    if t < 26:
        out = []
        for r in range(6):
            out += [r + 1, 0]
        return out
    return None


# Deneysel: yan ışık (0x08). Eski ayar okunur ve saklanır, mavi "Her Zaman Açık" bir kez yazılır, süre bitince ya da
# test durdurulunca eski ayar geri yazılır (belleğe toplam 2 yazma).
SLED_TEST = [1, 2, 4, 0x08, 0, 0, 255]
SLED_SHOW = 10.0


def sled_text(p):
    """Yan ışık ayarının okunur hali."""
    color = "Işıltı" if p[3] & 0x0F == 0x07 else "#%02x%02x%02x" % tuple(p[4:7])
    return "%s, hız %d, parlaklık %d, renk %s" % (SLED_MODES.get(p[0], "bilinmeyen %d" % p[0]), p[1], p[2], color)


def kesisme_keys(level):
    """Bir bandın seviyesinden yanan tuş sayısı (protokol notları: seviye 2..6 birer tuş ekler)."""
    return max(0, int(level) - 1)


def kesisme_bands(t):
    """Kesişme testinde t saniyedeki 12 bant; test bittiyse None."""
    if t < 5:
        return [6, 0] * 6
    if t < 10:
        return [6, 6] * 6
    if t < 16:
        out = []
        for r in range(6):
            out += [r + 1, 0]
        return out
    if t < 24:
        n = 10 * (0.5 - 0.5 * math.cos(2 * math.pi * (t - 16) / 8))      # 0 -> 10 -> 0 tuş
        a = min(5, round(n))
        b = max(0, round(n) - 5)
        return [a + 1 if a else 0, b + 1 if b else 0] * 6
    return None


def kesisme_pixels(bands, rgb=(0, 255, 0)):
    """Ekrandaki temsili görüntü: her satırda soldan bant seviyelerine göre tuş yakar."""
    from .layout import KEYS
    rows = {}
    for k in KEYS:
        rows.setdefault(k["r"], []).append(k)
    out = [(0, 0, 0)] * len(KEYS)
    for r, keys in rows.items():
        n = kesisme_keys(bands[2 * r]) + kesisme_keys(bands[2 * r + 1])
        for k in sorted(keys, key=lambda k: k["x"])[:n]:
            out[k["i"]] = rgb
    return out


def rows_to_bands(rows):
    """Ayrı alt modu için 6 satır seviyesi (0..6) -> 12 bant. Satırın yalnızca ilk bandı kullanılır: iki bant
    birden açılınca satırlar neredeyse uçtan uca yanıyor (gerçek klavye)."""
    out = []
    for w in list(rows)[:6]:
        out += [max(0, min(MAXLV, int(round(w)))), 0]
    return out


def ayri_pixels(bands, rgb):
    """Ekrandaki temsili görüntü (Ayrı): her satır ortadan iki yana, genişliğiyle orantılı açılır."""
    from .layout import KEYS
    rows = {}
    for k in KEYS:
        rows.setdefault(k["r"], []).append(k)
    out = [(0, 0, 0)] * len(KEYS)
    for r, keys in rows.items():
        if 2 * r + 1 >= len(bands):
            continue
        keys = sorted(keys, key=lambda k: k["x"])
        n = min(len(keys), 2 * max(0, bands[2 * r] - 1))          # seviye başına iki yana birer tuş (varsayım)
        start = (len(keys) - n) // 2
        for k in keys[start:start + n]:
            out[k["i"]] = rgb
    return out


def fast_test_color(t):
    """Hızlı renk testinde t saniyedeki renk; test bittiyse None."""
    if t < 6:
        return [(255, 0, 0), (0, 255, 0), (0, 0, 255)][int(t // 2)]
    if t < 12:
        r, g, b = colorsys.hsv_to_rgb(((t - 6) / 6) % 1.0, 1, 1)
        return (r * 255, g * 255, b * 255)
    if t < 18:
        v = 0.5 - 0.5 * math.cos(2 * math.pi * (t - 12) / 2)
        return (255 * v, 255 * v, 255 * v)
    if t < 20.4:
        return (255, 0, 0) if int((t - 18) / 0.4) % 2 == 0 else (0, 0, 0)
    return None


def hex_or_none(rgb):
    return _hex(rgb) if rgb else None


def akko_preview(settings, key):
    """AkkoRGB modu için ekrandaki temsili görüntü: bütün tuşlar, Işıltı ise klavyenin renkleri."""
    it = akko_item(settings, key)
    return None if it["isilti"] or not AKKO[key]["color"] else it["color"]


class Engine(threading.Thread):
    def __init__(self, hid_module, settings, demo=False, idle_fn=idle_seconds):
        super().__init__(daemon=True, name="motor")
        self.demo = demo or hid_module is None
        self.kb = None if self.demo else Keyboard(hid_module)
        self.settings = settings
        self.sim = S.sim_from(settings)
        self.idle_fn = idle_fn
        self._idle_secs, self._idle_checked = 0.0, -1e9     # boşta kalma süresi saniyede bir okunur
        self.kb_lane, self.sim_lane = Lane(), Lane()
        self.kb_akko, self.sim_akko = AkkoSim(), AkkoSim()
        self.pixels = None             # AkkoRGB önizlemesi: tuş başına renk (temsili)
        self.events = collections.deque()
        self.preview = [0] * COLS
        self.status = "demo" if self.demo else "araniyor"
        self.active_effect = settings["effect"]
        self.preview_effect = settings["effect"]
        self.color_hex = None
        self.idle_active = False
        self.paused = False            # önizleme sürümü çalışırken klavyeyi ona bırak
        self.sleeping = False          # bilgisayar uykuya geçiyor/uykuda: klavyeyi eski ışığına bırak
        self._asleep = threading.Event()
        self.experiment = None         # Deneysel: {"kind": "hizli" | "kesisme" | "dalga" | "renk2" | "ayri", "t0": ...}
        self.experiment_text = ""
        self.sled_restore = None       # yan ışık testinde geri yazılacak eski ayar
        self.sled = None               # klavyedeki yan ışık ayarı (bağlanınca okunur); kalıcı, uygulama geri almaz
        self.sled_want = None          # kullanıcının seçtiği, henüz yazılmamış yan ışık ayarı
        self._sled_read = True
        self._halt = threading.Event()
        self.stopped = threading.Event()

    def _idle(self, now):
        if now - self._idle_checked >= 1.0:
            self._idle_checked = now
            self._idle_secs = self.idle_fn()
        return self._idle_secs

    def key_event(self, col, down):
        if 0 <= col < COLS:
            self.events.append((col, bool(down)))

    def _compute(self, lane, akko_sim, s, key, dt, events, now):
        """Bir efekt için: (sütunlar, önizleme rengi, tuş renkleri, klavye ayarı, canlı renk, bantlar)."""
        if key in AKKO:                                     # AkkoRGB: klavye kendisi çizer
            it = akko_item(s, key)
            pixels = akko_sim.step(AKKO[key]["num"], it, now, dt, events)
            return [MAXLV] * COLS, akko_preview(s, key), pixels, akko_params(key, it), None, None
        cfg = S.effect_cfg(s, key)
        cols = lane.step(key, cfg, dt, events)
        stored = s.get("colors", {}).get(key)
        fw = lane.effects[key].firmware()
        if fw is not None:                                  # efekt klavyenin kendi modunu kullanıyor
            rgb = parse_hex(stored) if stored and stored != S.CYCLE else None
            sp = cfg["speed"]                               # 0.3..1..2.5 -> klavyenin 0..2..4 hızı
            ui = round((sp - 0.3) / 0.7 * 2) if sp < 1 else 2 + round((sp - 1) / 1.5 * 2)
            it = {"speed": max(0, min(4, ui)),
                  "bright": max(1, min(4, round(cfg["intensity"] * 4))),
                  "isilti": rgb is None, "color": _hex(rgb) if rgb else "#ffffff", "sub": fw[1]}
            pixels = akko_sim.step(fw[0], it, now, dt, [])
            opt = (fw[1] << 4) | (0x08 if rgb else 0x07)
            params = [fw[0], 4 - it["speed"], it["bright"], opt] + list(rgb or (0, 0, 0))
            return [MAXLV] * COLS, hex_or_none(rgb), pixels, params, None, None
        akko_sim.num = None
        rgb = lane.live(stored, cfg["intensity"])
        if rgb is not None:                                 # bütün klavye tek renk (0x0E)
            return [MAXLV] * COLS, _hex(rgb), None, LIVE_PARAMS, rgb, None
        hex_ = lane.override() or stored
        if lane.effects[key].ROWS:                          # ortalanmış şekil: müzik modu, Ayrı alt modu
            bands = rows_to_bands(cols)
            mode = color_mode(hex_)
            shown = mode if isinstance(mode, tuple) else (255, 60, 60)
            return ([MAXLV] * COLS, hex_, ayri_pixels(bands, shown), music_params(mode, option=OPT_AYRI), None,
                    bands)
        return cols, hex_, None, music_params(color_mode(hex_)), None, None

    def _sled_restore_now(self):
        if self.sled_restore is not None and self.kb is not None:
            self.kb.write_sled(self.sled_restore)
            self.sled_restore = None

    def _side_step(self, now):
        """Yan ışık testinin adımları (yalnızca klavye bağlıyken, motor iş parçacığında)."""
        exp = self.experiment
        if exp is None or exp["kind"] != "yan":
            if self.sled_restore is not None:
                self._sled_restore_now()              # test erken durduruldu: eski ayarı geri yaz
                self._sled_read = True
            self._sled_settings_step()
            return
        if exp.get("phase") is None:
            old = self.kb.read_sled()
            if old is None:
                self.stop_experiment("Yan ışık ayarı okunamadı; klavyeye hiçbir şey yazılmadı.")
                return
            exp["old"] = old
            self.sled_restore = list(old) if valid_sled(old) else list(SLED_FACTORY)
            if not self.kb.write_sled(SLED_TEST):
                self.sled_restore = None
                self.stop_experiment("Yan ışık ayarı yazılamadı. Okunan ayar: %s." % sled_text(old))
                return
            exp["phase"], exp["t_show"] = "show", time.monotonic()
            self.experiment_text = ("1/2: yan ışık MAVİ ve sürekli yanıyor olmalı (yaklaşık 10 sn). Okunan eski ayar: %s."
                                    % sled_text(old))
        elif exp["phase"] == "show" and now - exp["t_show"] >= SLED_SHOW:
            self.experiment_text = "2/2: eski yan ışık ayarı geri yükleniyor..."
            self._sled_restore_now()
            self._sled_read = True
            self.stop_experiment("Yan ışık testi bitti, eski ayar geri yüklendi (%s). Yan ışık eski haline döndü mü?"
                                 % sled_text(exp["old"]))

    def _sled_settings_step(self):
        """Ayarlar > Yan ışık: bağlanınca bir kez oku; kullanıcı bir şey seçince, son yazmadan 1 sn sonra tek yazma."""
        if self._sled_read:
            v = self.kb.read_sled()
            self._sled_read = False
            if v is not None:
                self.sled = v
        want = self.sled_want
        if want is not None and self.kb.can_write():
            self.sled_want = None
            if want != self.sled and self.kb.write_sled(want):
                self.sled = list(want)

    def start_experiment(self, kind="hizli"):
        self.experiment = {"kind": kind, "t0": time.monotonic()}

    def stop_experiment(self, text=""):
        self.experiment = None
        self.experiment_text = text

    def suspend(self, timeout=1.8):
        """Bilgisayar uykuya geçiyor: klavyeye eski ışığını geri yükler. Yükleme bitene dek (en fazla timeout) bekler."""
        self._asleep.clear()
        self.sleeping = True
        if self.is_alive() and not self.demo:
            self._asleep.wait(timeout)

    def resume(self):
        """Uyanış: motor klavyeye yeniden bağlanır ve tam kareyi baştan gönderir."""
        self.sleeping = False

    def stop(self):
        self._halt.set()
        if self.is_alive():
            self.stopped.wait(3)

    def run(self):
        last = time.monotonic()
        connected, next_try = False, 0.0
        tick = 1.0 / FPS
        next_t = last
        try:
            while not self._halt.is_set():
                now = time.monotonic()
                dt, last = min(0.1, now - last), now
                s, sim = self.settings, self.sim
                events = []
                while self.events:
                    events.append(self.events.popleft())

                key, idle = s["effect"], False
                if s["idle_on"] and self._idle(now) >= s["idle_min"] * 60:
                    key, idle = s["idle_effect"], True
                self.idle_active = idle
                self.active_effect = key
                live, pixels, bands = None, None, None
                exp = self.experiment
                if exp is not None and exp["kind"] == "yan":    # yan ışık testi ana ışığa dokunmaz
                    exp = None
                if exp is not None and exp["kind"] == "dalga":
                    t = now - exp["t0"]
                    step = next((st for st in DALGA_STEPS if t < st[0]), None)
                    if step is None:
                        self.stop_experiment("Dalga yön testi bitti.")
                    else:
                        want = [4, 2, 4, (step[1] << 4) | 0x07, 0, 0, 0]
                        self.experiment_text = step[2]
                        cols, kb_hex = [MAXLV] * COLS, None
                elif exp is not None and exp["kind"] == "kesisme":
                    t = now - exp["t0"]
                    bands = kesisme_bands(t)
                    if bands is None:
                        self.stop_experiment("Kesişme testi bitti.")
                    else:
                        want = KESISME_PARAMS
                        self.experiment_text = next(txt for end, txt in KESISME_STEPS if t < end)
                        cols, kb_hex, pixels = [MAXLV] * COLS, None, kesisme_pixels(bands)
                elif exp is not None and exp["kind"] == "renk2":
                    t = now - exp["t0"]
                    c2 = renk2_cols(t)
                    if c2 is None:
                        self.stop_experiment("Renk 2 testi bitti.")
                    else:
                        want = RENK2_PARAMS
                        self.experiment_text = next(txt for end, txt in RENK2_STEPS if t < end)
                        cols, kb_hex = c2, None
                elif exp is not None and exp["kind"] == "ayri":
                    t = now - exp["t0"]
                    bands = ayri_bands(t)
                    if bands is None:
                        self.stop_experiment("Ayrı alt mod testi bitti.")
                    else:
                        want = AYRI_PARAMS
                        self.experiment_text = next(txt for end, txt in AYRI_STEPS if t < end)
                        cols, kb_hex = [MAXLV] * COLS, "#00ff00"     # ekranda temsili: geometri bilinmiyor
                elif exp is not None:                       # Deneysel test her şeyin önüne geçer
                    t = now - exp["t0"]
                    rgb = fast_test_color(t)
                    if rgb is None:
                        self.stop_experiment("Hızlı renk testi bitti.")
                    else:
                        live, want = rgb, LIVE_PARAMS
                        self.experiment_text = next(txt for end, txt in FAST_STEPS if t < end)
                        cols, kb_hex = [MAXLV] * COLS, _hex(rgb)
                if exp is None or self.experiment is None:
                    cols, kb_hex, pixels, want, live, bands = self._compute(self.kb_lane, self.kb_akko, s, key, dt,
                                                                            events, now)
                if self.kb is not None:
                    self.kb.set_params(want)

                if s.get("sim_on") and self.experiment is None:
                    (self.preview, self.color_hex, self.pixels,
                     _w, _l, _b) = self._compute(self.sim_lane, self.sim_akko, sim, sim["effect"], dt, events, now)
                    self.preview_effect = sim["effect"]
                else:
                    self.sim_lane.current = None
                    self.preview = cols
                    self.preview_effect = key
                    self.color_hex = kb_hex
                    self.pixels = pixels

                if self.demo:
                    self.status = "demo"
                elif self.paused or self.sleeping or not s["enabled"]:
                    if connected:
                        self._sled_restore_now()
                        self.kb.release()
                        connected = False
                    if self.sleeping:
                        self._asleep.set()
                    self.status = ("uyku" if self.sleeping else "duraklatildi" if self.paused else "durduruldu")
                else:
                    if not connected and now >= next_try:
                        self.status = "araniyor"
                        try:
                            connected = self.kb.connect()
                            if connected:
                                self._sled_read = True        # Fn tuşlarıyla değişmiş olabilir: yeniden oku
                        except Exception:
                            log.exception("bağlantı hatası")
                            connected = False
                        next_try = time.monotonic() + 2
                    if connected:
                        if live is not None:
                            ok = self.kb.live_color(live)
                        elif bands is not None:
                            ok = self.kb.show_bands(bands)
                        elif self.kb.music:
                            ok = self.kb.show(cols)
                        else:
                            ok = self.kb.heartbeat(now)
                        if ok:
                            self.status = "bagli"
                            self._side_step(time.monotonic())
                        else:
                            connected = False
                            self.status = "araniyor"
                            next_try = time.monotonic() + 1

                next_t += tick
                delay = next_t - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_t = time.monotonic()
        except Exception:
            log.exception("motor hatası")
        finally:
            if self.kb is not None:
                self._sled_restore_now()
                self.kb.release(final=True)
            self.stopped.set()


class Controller:
    """Arayüzün ve tepsinin konuştuğu tek nokta. version her değişiklikte artar."""

    def __init__(self, engine, settings_path):
        self.engine = engine
        self.settings_path = settings_path
        self.version = 0
        self.listeners = []

    @property
    def settings(self):
        return self.engine.settings

    @property
    def sim(self):
        return self.engine.sim

    def _changed(self, save=True):
        self.version += 1
        if save:
            try:
                S.save(self.settings_path, self.engine.settings)
            except OSError:
                log.exception("ayarlar kaydedilemedi")
        for fn in list(self.listeners):
            try:
                fn()
            except Exception:
                log.exception("dinleyici hatası")

    def update(self, data):
        if isinstance(data, dict) and isinstance(data.get("autostart"), bool):
            set_autostart(data["autostart"])
        e = self.engine
        was_sim = e.settings.get("sim_on")
        e.settings = S.clean(data, e.settings)
        if e.settings.get("sim_on") and not was_sim:
            e.sim = S.sim_from(e.settings)
        self._changed()

    def change(self, patch):
        """Simülasyondayken efekt/renk/hız/yoğunluk yalnızca simülasyona gider."""
        if self.settings.get("sim_on") and all(k in S.SIM_KEYS for k in patch):
            merged = dict(self.settings)
            merged.update(self.sim)
            merged.update(patch)
            self.engine.sim = S.sim_from(S.clean(merged, merged))
            self._changed(save=False)
        else:
            self.update(patch)

    def view(self):
        """Arayüzde gösterilecek ayarlar (simülasyon açıksa denenenler)."""
        if self.settings.get("sim_on"):
            v = dict(self.settings)
            v.update(self.sim)
            return v
        return self.settings

    def sim_differs(self):
        return any(self.sim[k] != self.settings[k] for k in S.SIM_KEYS)

    def apply_sim(self):
        s = dict(self.settings)
        s.update(S.sim_from(self.sim))
        self.engine.settings = s
        self._changed()

    def reset_sim(self):
        self.engine.sim = S.sim_from(self.settings)
        self._changed(save=False)

    def effect_cfg(self, key=None):
        v = self.view()
        return S.effect_cfg(v, key or v["effect"])

    def reset_effect(self, key=None):
        """Bir efektin hız, yoğunluk ve rengini varsayılana döndürür (simülasyondaysa simülasyonda)."""
        v = self.view()
        key = key or v["effect"]
        per = {k: dict(c) for k, c in (v.get("per") or {}).items() if k != key}
        colors = {k: c for k, c in (v.get("colors") or {}).items() if k != key}
        if key in S.DEFAULT_COLORS:
            colors[key] = S.DEFAULT_COLORS[key]
        self.change({"per": per, "colors": colors})

    def reset_all(self):
        """Bütün ayarları varsayılana döndürür (Windows açılışında başlatma kaydına dokunmaz)."""
        self.engine.settings = S.defaults()
        self.engine.sim = S.sim_from(self.engine.settings)
        self._changed()

    def autostart(self):
        return get_autostart()

    def key_event(self, col, down):
        self.engine.key_event(col, down)

    def akko_item(self, key=None):
        v = self.view()
        return akko_item(v, key or v["effect"])

    def set_akko(self, patch, key=None):
        """Bir AkkoRGB modunun ayarını değiştirir (simülasyondaysa simülasyonda)."""
        v = self.view()
        key = key or v["effect"]
        akko = {k: dict(c) for k, c in (v.get("akko") or {}).items()}
        it = akko_item(v, key)
        it.update(patch)
        akko[key] = it
        self.change({"akko": akko})

    def reset_akko(self, key=None):
        v = self.view()
        key = key or v["effect"]
        self.change({"akko": {k: dict(c) for k, c in (v.get("akko") or {}).items() if k != key}})

    def set_sled(self, p):
        """Yan ışık ayarı (kalıcı). Motor bir sonraki uygun anda tek kez yazar."""
        from .protocol import valid_sled
        if valid_sled(list(p)):
            self.engine.sled_want = [int(v) for v in p]
            self._changed(save=False)

    def start_experiment(self, kind):
        self.engine.start_experiment(kind)
        self._changed(save=False)

    def stop_experiment(self):
        self.engine.stop_experiment("Durduruldu.")
        self._changed(save=False)

    def shutdown(self):
        self.engine.stop()
        try:
            S.save(self.settings_path, self.engine.settings)
        except OSError:
            pass
