"""Efektler. frame(t, dt) 16 sütun için 0..6 arası yükseklik döndürür (ondalıklı olabilir).
"Tuşa basınca" efektleri tuş basışlarına press/release ile tepki verir;
"kendi kendine" efektler tuşlara tepki vermez. Qt kullanmaz."""
import colorsys
import math
import random

COLS, MAXLV = 16, 6


def hsv(h, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1.0, max(0.0, min(1.0, v)))
    return (r * 255, g * 255, b * 255)


class Effect:
    ANIMS = []          # [(anahtar, ad)] — birden çok animasyonu olan efektler için; ilki varsayılan
    LIVE = False        # True: bütün klavye tek renk, hızlı renk komutuyla (0x0E) çizilir; live() kullanılır
    COLORS = "all"      # renk seçenekleri: "all", "live" (renk döngüsü + tek renk), "none"
    cfg = {}            # motor her karede efektin ayarlarını (hız, yoğunluk, anim) buraya koyar

    def __init__(self):
        self.reset()

    def color_override(self, t):
        """Efekt geçici olarak klavye rengini değiştirmek isterse '#rrggbb' döndürür (ör. kırmızı uyarı)."""
        return None

    def live(self, t, color):
        """LIVE efektler: bütün klavyenin rengi (R, G, B). color: None / "dongu" / (R, G, B)."""
        return None

    def firmware(self):
        """Efekt klavyenin kendi bir modunu kullanıyorsa (mod, alt mod) döndürür; klavye kendisi çizer."""
        return None

    def bands(self):
        """Satır efektleri: Kesişme alt modunun 12 bandı (6 satır × 2, üst satır önce, 0..6) ya da None (sütunlar)."""
        return None

    def live_override(self, t):
        """Efekt bir süreliğine bütün klavyeyi tek renge almak isterse (R, G, B) döndürür (ör. kırmızı uyarı)."""
        return None

    def anim(self):
        return self.cfg.get("anim") or (self.ANIMS[0][0] if self.ANIMS else None)

    def reset(self):
        pass

    def press(self, col, t):
        pass

    def release(self, col, t):
        pass

    def frame(self, t, dt):
        return [0.0] * COLS


def ring_wave(h, col, age, life, speed, width, amp):
    """Bir sütundan yayılan halka; bittiyse False döner."""
    if age > life:
        return False
    fade = (1 - age / life) ** 0.8
    radius = speed * age
    ra = MAXLV * amp * fade / (1 + 0.03 * radius)
    for i in range(COLS):
        d = abs(i - col)
        ring = math.exp(-((d - radius) / width) ** 2)
        flash = math.exp(-(d / 0.6) ** 2) * math.exp(-age / 0.12)
        h[i] += max(ra * ring, MAXLV * amp * flash)
    return True


class Dalga(Effect):
    def reset(self):
        self.waves = []

    def press(self, col, t):
        self.waves = (self.waves + [(col, t)])[-40:]

    def frame(self, t, dt):
        h = [0.0] * COLS
        self.waves = [(c, t0) for c, t0 in self.waves if ring_wave(h, c, t - t0, 1.1, 16, 0.9, 1.0)]
        return h


class IsiHaritasi(Effect):
    def reset(self):
        self.heat = [0.0] * COLS

    def press(self, col, t):
        for d, w in ((0, 1.1), (1, 0.5), (2, 0.15)):
            for c in {col - d, col + d}:
                if 0 <= c < COLS:
                    self.heat[c] = min(8.0, self.heat[c] + w)

    def frame(self, t, dt):
        k = math.exp(-dt / 7.0)
        self.heat = [v * k for v in self.heat]
        return list(self.heat)


class HavaiFisek(Effect):
    RISE = 0.32

    def reset(self):
        self.rockets, self.sparks, self.flashes = [], [], []

    def press(self, col, t):
        self.rockets = (self.rockets + [(col, t)])[-12:]

    def frame(self, t, dt):
        h = [0.0] * COLS
        keep = []
        for col, t0 in self.rockets:
            age = t - t0
            if age < self.RISE:
                h[col] = max(h[col], MAXLV * age / self.RISE)
                keep.append((col, t0))
            else:
                for _ in range(random.randint(6, 9)):
                    self.sparks.append([float(col), random.choice((-1, 1)) * random.uniform(2, 9),
                                        float(MAXLV), random.uniform(-1, 5)])
                self.flashes.append((col, t))
        self.rockets = keep
        alive = []
        for s in self.sparks:
            s[3] -= 24 * dt
            s[2] += s[3] * dt
            s[0] += s[1] * dt
            s[1] *= max(0.0, 1 - 0.6 * dt)
            if s[2] > 0 and -0.5 <= s[0] <= COLS - 0.5:
                i = int(round(s[0]))
                h[i] = max(h[i], s[2])
                alive.append(s)
        self.sparks = alive[-150:]
        fl = []
        for col, t0 in self.flashes:
            age = t - t0
            if age < 0.25:
                fl.append((col, t0))
                for i in range(COLS):
                    h[i] = max(h[i], MAXLV * math.exp(-((i - col) / 1.2) ** 2) * (1 - age / 0.25))
        self.flashes = fl
        return h


class SarjPatlat(Effect):
    CHARGE = 1.2        # tam dolma süresi
    OVER = 2.4          # bundan uzun basılı tutulursa taşar: kendiliğinden patlar
    # Taşmada 3 kez kırmızı yanıp sönme kaldırıldı: her uyarı klavyenin kalıcı belleğine 2 ayar yazması gerektiriyordu.

    def reset(self):
        self.charging, self.waves = {}, []

    def press(self, col, t):
        self.charging[col] = t

    def release(self, col, t):
        t0 = self.charging.pop(col, None)
        if t0 is None:
            return
        p = min(1.0, (t - t0) / self.CHARGE)
        self.waves = (self.waves + [(col, t, 0.3 + 0.7 * p, 10 + 12 * p)])[-20:]

    def frame(self, t, dt):
        h = [0.0] * COLS
        for col, t0 in list(self.charging.items()):
            age = t - t0
            if age > self.OVER:
                self.release(col, t)                # taştı: kendiliğinden patla
                self.charging.pop(col, None)
                continue
            p = min(1.0, age / self.CHARGE)
            lv = 0.6 + 5.4 * p
            if p >= 1:
                lv = MAXLV if int(t * 14) % 2 else 4.6
            h[col] = max(h[col], lv)
            for c in (col - 1, col + 1):
                if 0 <= c < COLS:
                    h[c] = max(h[c], lv * 0.35)
        self.waves = [(c, t0, a, s) for c, t0, a, s in self.waves
                      if ring_wave(h, c, t - t0, 0.6 + 0.8 * a, s, 0.9 + 0.6 * a, a)]
        return h


class Fiskiye(Effect):
    def reset(self):
        self.drops = []

    def press(self, col, t):
        for _ in range(3):
            self.drops.append([col + random.uniform(-0.2, 0.2), random.uniform(-1.5, 1.5),
                               0.0, random.uniform(12, 17)])
        self.drops = self.drops[-120:]

    def frame(self, t, dt):
        h = [0.0] * COLS
        alive = []
        for d in self.drops:
            d[3] -= 26 * dt
            d[2] += d[3] * dt
            d[0] += d[1] * dt
            if d[2] > 0 and -0.5 <= d[0] <= COLS - 0.5:
                i = int(round(d[0]))
                h[i] = max(h[i], d[2])
                alive.append(d)
        self.drops = alive
        return h


class Ates(Effect):
    def reset(self):
        self.h = [0.0] * COLS
        self.flare = [0.0] * COLS
        self.base = [1.8 + 2.0 * math.exp(-((i - 7.5) / 5) ** 2) for i in range(COLS)]

    def frame(self, t, dt):
        if random.random() < dt * 1.5:
            self.flare[random.randrange(COLS)] += 2
        k = math.exp(-dt / 0.5)
        a = min(1.0, dt * 9)
        for i in range(COLS):
            target = self.base[i] + random.gauss(0, 1.1) + self.flare[i]
            self.h[i] += (target - self.h[i]) * a
            self.flare[i] = min(6.0, self.flare[i] * k)
        return list(self.h)


class Okyanus(Effect):
    def reset(self):
        self.big = []
        self.next_big = None

    def frame(self, t, dt):
        if self.next_big is None:
            self.next_big = t + 2
        if t >= self.next_big:
            self.big.append((-2, t, 1, 2.6))
            self.next_big = t + random.uniform(6, 10)
        h = []
        for i in range(COLS):
            v = 2.0 + 1.1 * math.sin(0.75 * i - 2.0 * t) + 0.7 * math.sin(1.35 * i + 1.3 * t + 1.0)
            for x0, t0, d, amp in self.big:
                x = x0 + d * 7 * (t - t0)
                v += amp * math.exp(-((i - x) / 1.6) ** 2)
            h.append(v)
        self.big = [b for b in self.big if -4 < b[0] + b[2] * 7 * (t - b[1]) < COLS + 4]
        return h


class Bloklar(Effect):
    FALL, STEP = 0.28, 0.5

    def reset(self):
        self.hts = [0] * COLS
        self.piece = None
        self.t_next = None
        self.state, self.t_state = "play", 0.0

    def _spawn(self, t, col=None):
        w = random.choice((1, 1, 2, 2, 3, 4))
        x = random.randint(0, COLS - w) if col is None else max(0, min(COLS - w, col - w // 2))
        self.piece = (x, w, max(self.hts[x:x + w]) + 1, t)

    def frame(self, t, dt):
        if self.t_next is None:
            self.t_next = t
        if self.state == "play":
            if self.piece is None and t >= self.t_next:
                self._spawn(t)
            if self.piece is not None:
                x, w, top, t0 = self.piece
                if top > MAXLV:
                    self.piece = None
                    self.state, self.t_state = "collapse", t
                elif t - t0 >= self.FALL:
                    for i in range(x, x + w):
                        self.hts[i] = top
                    self.piece = None
                    self.t_next = t + self.STEP
                    if min(self.hts) >= 1:
                        self.state, self.t_state = "clear", t
        elif self.state == "clear" and t - self.t_state >= 0.7:
            self.hts = [v - 1 for v in self.hts]
            self.state, self.t_next = "play", t + self.STEP
        elif self.state == "collapse" and t - self.t_state >= 1.2:
            self.reset()
            self.t_next = t + 0.5

        out = [float(v) for v in self.hts]
        if self.state == "play" and self.piece is not None:
            x, w, top, t0 = self.piece
            lv = MAXLV - (MAXLV - top) * min(1.0, (t - t0) / self.FALL)
            for i in range(x, x + w):
                out[i] = max(out[i], lv)
        elif self.state == "clear":
            if int((t - self.t_state) * 10) % 2 == 0:
                out = [float(MAXLV)] * COLS
        elif self.state == "collapse":
            k = max(0.0, 1 - (t - self.t_state) / 1.2)
            out = [v * k for v in out]
        return out


class Cylon(Effect):
    def reset(self):
        self.trail = [0.0] * COLS

    def frame(self, t, dt):
        span = COLS - 1
        period = 2 * span / 9.0
        ph = (t % period) / period
        p = span * (2 * ph if ph < 0.5 else 2 - 2 * ph)
        k = math.exp(-dt / 0.28)
        for i in range(COLS):
            self.trail[i] = max(self.trail[i] * k, MAXLV * math.exp(-((i - p) / 0.7) ** 2))
        return list(self.trail)


class Matrix(Effect):
    """Matrix yağmuru. Klavye havada düşen bir nokta çizemez (sütunlar hep alttan dolar); bu yüzden bir akış
    sütunu bir anda tepeye kadar yakar, sonra ışığın üst ucu aşağı inerek söner: ışık akıp düşüyormuş gibi görünür."""
    RATE = 4.0            # saniyede yeni akış (ortalama)
    HOLD = 0.06           # tepede bekleme

    def reset(self):
        self.streams = []     # (sütun, başlangıç, düşüş süresi)
        self.last = [-9.0] * COLS
        self.next_t = None

    def frame(self, t, dt):
        if self.next_t is None:
            self.next_t = t
        while t >= self.next_t:
            lit = {c for c, _, _ in self.streams}                            # yan yana iki sütun yanmasın
            free = [c for c in range(COLS) if t - self.last[c] > 0.35       # aynı sütun hemen tekrarlanmasın
                    and not lit & {c - 1, c, c + 1}]
            if free:
                c = random.choice(free)
                self.last[c] = t
                self.streams.append((c, t, random.uniform(0.6, 1.6)))
            self.next_t += random.expovariate(self.RATE)
        h = [0.0] * COLS
        alive = []
        for c, t0, fall in self.streams:
            age = t - t0
            if age < self.HOLD:
                v = float(MAXLV)
            else:
                v = MAXLV * (1 - (age - self.HOLD) / fall)
            if v <= 0:
                continue
            alive.append((c, t0, fall))
            h[c] = max(h[c], v)
        self.streams = alive
        return h


class KumSaati(Effect):
    """Kum saati yatırılmış gibi: sol yarıdaki ışık ortadan akıp sağ yarıda yığılır, sonra tersine döner."""
    FLOW = 6.0            # bir yönde akış süresi (saniye, hız 1'de)
    HOLD = 0.8            # dolunca bekleme
    HALF = COLS // 2

    def reset(self):
        # Hücre sırası: sağda yığın boğazdan (ortadan) başlayıp üçgen şeklinde büyür; solda yüzey boğazın
        # yanından çöker. (uzaklık, seviye) çiftleri; her sütun tutarlı kalır (üstteki önce gider, alttaki önce gelir).
        cells = [(d, lv) for d in range(self.HALF) for lv in range(1, MAXLV + 1)]
        self.fill = sorted(cells, key=lambda c: (c[0] + c[1], c[1]))
        self.drain = sorted(cells, key=lambda c: (c[0] + (MAXLV - c[1]), -c[1]))

    def _side(self, order, n):
        h = [0] * self.HALF
        for d, lv in order[:n]:
            h[d] = max(h[d], lv)
        return h

    def frame(self, t, dt):
        cycle = self.FLOW + self.HOLD
        phase, left_to_right = t % cycle, int(t // cycle) % 2 == 0
        n = len(self.fill)
        moved = min(n, int(n * phase / self.FLOW))
        src = self._side(self.drain, n)                                # kaynak: önce dolu, sonra boşalır
        for d, lv in self.drain[:moved]:
            if src[d] >= lv:
                src[d] = lv - 1
        dst = self._side(self.fill, moved)
        if left_to_right:
            left, right = src, dst
        else:
            left, right = dst, src
        cols = [float(v) for v in reversed(left)] + [float(v) for v in right]   # d=0 boğaz, ortadaki sütunlar
        return cols


class RenkDongusu(Effect):
    """Bütün klavye yumuşakça renkten renge geçer. Klavyenin kendi Neon modu (3) çizer: mod 21 + 0x0E akışı
    gerçek klavyede titredi ve tuş basımından etkilendi (Aralık 2026)."""
    COLORS = "none"

    def firmware(self):
        return (3, 0)

    def frame(self, t, dt):
        return [float(MAXLV)] * COLS

    def live(self, t, color):
        return hsv(t * 0.07)


class Gokkusagi(Effect):
    """Klavyenin kendi gökkuşağı renkleri. Renkler sütunlara sabit olduğundan hareket ışığın yüksekliğiyle verilir."""
    ANIMS = [("tum", "Bütün tuşlar"), ("sinus", "Sinüs dalgası"),
             ("yatay_sag", "Yatay akış: soldan sağa"), ("yatay_sol", "Yatay akış: sağdan sola")]

    def firmware(self):
        # Klavyenin Dalga modunun (4) Cloud Driver'da olmayan alt modları: 0 soldan sağa, 1 sağdan sola (doğrulandı)
        return {"yatay_sag": (4, 0), "yatay_sol": (4, 1)}.get(self.anim())

    def frame(self, t, dt):
        if self.anim() == "sinus":                  # soldan sağa akan dalga: tepe noktaları sağa kayar
            return [3.6 + 2.4 * math.sin(2 * math.pi * (i / COLS - 0.45 * t)) for i in range(COLS)]
        return [float(MAXLV)] * COLS


class Nefes(Effect):
    """Bütün klavye yavaşça aydınlanıp kararır. Klavyenin kendi Breath modu (2) çizer (seçilen renk ya da Işıltı:
    her nefeste başka renk); mod 21 + 0x0E akışı gerçek klavyede titredi ve tuş basımından etkilendi (Aralık 2026)."""
    COLORS = "live"

    def firmware(self):
        return (2, 0)
    PERIOD = 4.0

    def frame(self, t, dt):
        return [float(MAXLV)] * COLS

    def live(self, t, color):
        v = (0.5 - 0.5 * math.cos(2 * math.pi * t / self.PERIOD)) ** 1.6
        v = 0.03 + 0.97 * v
        if isinstance(color, tuple):
            return tuple(c * v for c in color)
        return hsv(int(t / self.PERIOD) * 0.17 + 0.5, v)          # her nefeste başka renk


class Muzik(Effect):
    """Bilgisayarın çaldığı sese göre (core/audio.py). Ekolayzır: 16 sütun, solda bas sağda tiz; "bas vuruşu"
    alt modunda davul/bas vurunca bütün sütunlar bir an tepeye çıkar. Seviye göstergesi: her satır soldan sağa
    dolar (Kesişme alt modu), alt satırlar bas, üst satırlar tiz. Ses yokken hafif bir bekleme dalgası."""
    ANIMS = [("ekolayzir", "Ekolayzır"), ("ekolayzir_bas", "Ekolayzır + bas vuruşu"), ("seviye", "Seviye göstergesi")]
    FALL = 9.0               # sütunların düşme hızı (seviye/sn, hız ayarıyla çarpılır)
    BEAT = 0.22              # bas vuruşu parlamasının süresi (sn)

    def reset(self):
        self.h = [0.0] * COLS
        self.rows = [0.0] * 6
        self.t = 0.0
        self.beat_seen = -1.0
        self.flash = 0.0

    def _meter(self):
        from .audio import METER            # efekt yalnızca seçilince ses dinlemeyi başlatır
        METER.want()
        return METER

    def frame(self, t, dt):
        self.t = t
        m = self._meter()
        live = m.active()
        lv = list(m.levels) if live else None
        if self.anim() == "seviye":
            groups = [lv[i * 16 // 6:(i + 1) * 16 // 6] for i in range(6)] if lv else None
            for r in range(6):                                  # r: 0 üst satır (tiz) .. 5 alt satır (bas)
                g = groups[5 - r] if groups else None
                want = max(g) * 12 if g else 1.2 + 1.2 * math.sin(t * 1.4 + r * 0.7)
                self.rows[r] = want if want > self.rows[r] else max(want, self.rows[r] - self.FALL * 2 * dt)
            return [0.0] * COLS
        for i in range(COLS):
            want = lv[i] * MAXLV if lv else 0.8 + 0.8 * math.sin(t * 1.6 - i * 0.45)
            self.h[i] = want if want > self.h[i] else max(want, self.h[i] - self.FALL * dt)
        if self.anim() == "ekolayzir_bas":
            if live and m.last_beat > self.beat_seen:
                self.beat_seen = m.last_beat
                self.flash = 1.0
            self.flash = max(0.0, self.flash - dt / self.BEAT)
            if self.flash > 0:
                return [max(v, MAXLV * self.flash ** 0.7) for v in self.h]
        return list(self.h)

    def bands(self):
        if self.anim() != "seviye":
            return None
        out = []
        for v in self.rows:
            v = max(0.0, min(12.0, v))
            out += [int(round(min(6.0, v))), int(round(max(0.0, v - 6.0)))]
        return out


# anahtar, ad, açıklama, sınıf, grup
EFFECTS = [
    ("dalga", "Dalga", "Bastığın tuştan iki yana yayılan halka.", Dalga, "tepki"),
    ("isi", "Isı haritası", "Çok kullandığın bölgeler ısınıp yükselir, sonra yavaşça soğur.", IsiHaritasi, "tepki"),
    ("fisek", "Havai fişek", "Tuş roket gibi yükselir, tepede patlar, kıvılcımlar düşer.", HavaiFisek, "tepki"),
    ("sarj", "Şarj et ve patlat", "Basılı tut, sütun dolsun. Bırakınca ya da fazla tutunca şok dalgası çıkar.", SarjPatlat, "tepki"),
    ("fiskiye", "Fıskiye", "Her vuruş su fışkırtır, su yerçekimiyle geri düşer.", Fiskiye, "tepki"),
    ("gokkusagi", "Gökkuşağı", "Klavyenin gökkuşağı renkleri: bütün tuşlar yanık, sinüs dalgası ya da yatay akış.", Gokkusagi, "kendi"),
    ("renk_dongusu", "Renk döngüsü", "Bütün klavye yanar, renkten renge yumuşakça geçer.",
     RenkDongusu, "kendi"),
    ("nefes", "Nefes", "Bütün klavye yavaşça aydınlanıp kararır, nefes alıp verir gibi.", Nefes, "kendi"),
    ("ates", "Ateş", "Alttan titreyen, arada bir harlanan alevler.", Ates, "kendi"),
    ("okyanus", "Okyanus", "Üst üste binen dalgalar, arada bir büyük dalga.", Okyanus, "kendi"),
    ("bloklar", "Yığılan bloklar", "Bloklar düşüp birikir, dolan satır silinir.",
     Bloklar, "kendi"),
    ("cylon", "Tarayıcı", "Sağa sola gidip gelen ışık ve arkasında sönen iz.", Cylon, "kendi"),
    ("kum_saati", "Kum saati", "Işık sol yarıdan ortadan akıp sağda yığılır, dolunca tersine döner.", KumSaati, "kendi"),
    ("muzik", "Müzik", "Bilgisayarın çaldığı sese göre: ekolayzır, bas vuruşu ya da seviye göstergesi.", Muzik, "ses"),
    ("matrix", "Matrix yağmuru", "Sütunlar bir anda yanar, ışık yukarıdan aşağı akarak söner; yeşil kod yağmuru gibi.",
     Matrix, "kendi"),
]
EFFECT_KEYS = [e[0] for e in EFFECTS]
AMBIENT_KEYS = [e[0] for e in EFFECTS if e[4] == "kendi"]
EFFECT_NAMES = {e[0]: e[1] for e in EFFECTS}
EFFECT_ANIMS = {e[0]: e[3].ANIMS for e in EFFECTS}
EFFECT_COLORS = {e[0]: e[3].COLORS for e in EFFECTS}
