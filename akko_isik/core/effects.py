"""Efektler. frame(t, dt) 16 sütun için 0..6 arası yükseklik döndürür (ondalıklı olabilir).
Her efekt tuş basışlarına press/release ile tepki verebilir. Qt kullanmaz."""
import math
import random

COLS, MAXLV = 16, 6


class Effect:
    ANIMS = []          # [(anahtar, ad)] — birden çok animasyonu olan efektler için; ilki varsayılan
    cfg = {}            # motor her karede efektin ayarlarını (hız, yoğunluk, anim) buraya koyar

    def __init__(self):
        self.reset()

    def color_override(self, t):
        """Efekt geçici olarak klavye rengini değiştirmek isterse '#rrggbb' döndürür (ör. kırmızı uyarı)."""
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
    BLINK = 0.5         # yanık / sönük süre (renk değişimi klavyede yavaş, bu yüzden renk bir kez değişir)
    ALARM = 5 * BLINK   # taşma sonrası 3 kez kırmızı yanıp sönme süresi

    def reset(self):
        self.charging, self.waves = {}, []
        self.alarm = None

    def press(self, col, t):
        self.charging[col] = t

    def release(self, col, t):
        t0 = self.charging.pop(col, None)
        if t0 is None:
            return
        p = min(1.0, (t - t0) / self.CHARGE)
        self.waves = (self.waves + [(col, t, 0.3 + 0.7 * p, 10 + 12 * p)])[-20:]

    def color_override(self, t):
        # Yanıp sönme renkle yapılır (kırmızı / siyah): müzik modu düşen çubukları yavaş söndürdüğünden
        # yüksekliği 0 yapmak gerçek klavyede görünür bir sönme vermiyordu.
        if self.alarm is not None and t - self.alarm < self.ALARM:
            return "#ff0000"
        return None

    def frame(self, t, dt):
        h = [0.0] * COLS
        for col, t0 in list(self.charging.items()):
            age = t - t0
            if age > self.OVER:
                self.release(col, t)                # taştı: kendiliğinden patla
                self.charging.pop(col, None)
                self.alarm = t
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
        if self.alarm is not None:
            age = t - self.alarm
            if age < self.ALARM:                    # 3 kez: yarım saniye yanık, yarım saniye sönük
                return [float(MAXLV) if int(age / self.BLINK) % 2 == 0 else 0.0] * COLS
            self.alarm = None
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

    def press(self, col, t):
        self.flare[col] += 2.5
        for c in (col - 1, col + 1):
            if 0 <= c < COLS:
                self.flare[c] += 1.2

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

    def press(self, col, t):
        # tuş: o noktadan iki yana küçük dalgalar (en fazla 6 tane aynı anda)
        self.big = (self.big + [(col, t, 1, 1.4), (col, t, -1, 1.4)])[-8:]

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


class Yagmur(Effect):
    def reset(self):
        self.impacts = []

    def press(self, col, t):
        self.impacts.append((col, t, 5.5))

    def frame(self, t, dt):
        rate = 3 + 20 * max(0.0, math.sin(2 * math.pi * t / 24)) ** 3
        n = rate * dt
        while n > 0:
            if random.random() < min(1.0, n):
                self.impacts.append((random.randrange(COLS), t, random.uniform(2.5, 5)))
            n -= 1
        h = [0.0] * COLS
        keep = []
        for col, t0, amp in self.impacts:
            age = t - t0
            if age > 0.6:
                continue
            keep.append((col, t0, amp))
            h[col] += amp * math.exp(-age / 0.12)
            s = amp * 0.45 * math.exp(-((age - 0.09) / 0.06) ** 2)
            for c in (col - 1, col + 1):
                if 0 <= c < COLS:
                    h[c] += s
        self.impacts = keep[-200:]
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

    def press(self, col, t):
        if self.state == "play" and self.piece is None:
            self._spawn(t, col)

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


class RenkDongusu(Effect):
    """Bütün klavye yanık; renkleri klavyenin kendi döngüsü (renk 'Renk döngüsü') çevirir.
    Tuşa basınca o sütun kısa bir an söner ve yeniden dolar."""

    def reset(self):
        self.dips = []

    def press(self, col, t):
        self.dips = (self.dips + [(col, t)])[-30:]

    def frame(self, t, dt):
        h = [float(MAXLV)] * COLS
        keep = []
        for col, t0 in self.dips:
            age = t - t0
            if age > 0.6:
                continue
            keep.append((col, t0))
            for i in range(COLS):
                d = abs(i - col)
                h[i] = min(h[i], MAXLV - MAXLV * math.exp(-(d / 0.8) ** 2) * (1 - age / 0.6))
        self.dips = keep
        return h


class Gokkusagi(Effect):
    """Klavyenin kendi gökkuşağı renkleri üzerinde animasyonlar.
    Renkler sütunlara sabit olduğundan hareket, ışığın yüksekliğiyle verilir."""
    ANIMS = [("kayan", "Soldan sağa kayan")]

    def reset(self):
        self.pulses = []

    def press(self, col, t):
        self.pulses = (self.pulses + [(col, t)])[-12:]

    def frame(self, t, dt):
        # Soldan sağa akan dalga: tepe noktaları sağa doğru kayar
        h = [3.6 + 2.4 * math.sin(2 * math.pi * (i / COLS - 0.45 * t)) for i in range(COLS)]
        keep = []
        for col, t0 in self.pulses:                 # tuş: o noktadan sağa koşan parlak tepe
            age = t - t0
            if age > 1.6:
                continue
            keep.append((col, t0))
            x = col + 11 * age
            for i in range(COLS):
                h[i] = max(h[i], MAXLV * math.exp(-((i - x) / 1.1) ** 2) * (1 - age / 1.6))
        self.pulses = keep
        return h


class Nefes(Effect):
    """Klavye yavaşça alttan dolup boşalır (nefes alıp verme)."""

    def reset(self):
        self.kick = None

    def press(self, col, t):
        self.kick = t

    def frame(self, t, dt):
        phase = 0.5 - 0.5 * math.cos(2 * math.pi * t / 4.0)        # 4 sn'lik nefes
        lv = 0.4 + (MAXLV - 0.4) * phase ** 1.4
        if self.kick is not None and t - self.kick < 0.5:            # tuş: kısa derin nefes
            lv = max(lv, MAXLV * (1 - (t - self.kick) / 0.5))
        return [lv] * COLS


# anahtar, ad, açıklama, sınıf, grup
EFFECTS = [
    ("dalga", "Dalga", "Bastığın tuştan iki yana yayılan halka.", Dalga, "tepki"),
    ("isi", "Isı haritası", "Çok kullandığın bölgeler ısınıp yükselir, sonra yavaşça soğur.", IsiHaritasi, "tepki"),
    ("fisek", "Havai fişek", "Tuş roket gibi yükselir, tepede patlar, kıvılcımlar düşer.", HavaiFisek, "tepki"),
    ("sarj", "Şarj et ve patlat", "Basılı tut, sütun dolsun. Bırakınca şok dalgası çıkar.", SarjPatlat, "tepki"),
    ("fiskiye", "Fıskiye", "Her vuruş su fışkırtır, su yerçekimiyle geri düşer.", Fiskiye, "tepki"),
    ("gokkusagi", "Gökkuşağı", "Klavyenin gökkuşağı renkleri üzerinde soldan sağa akan ışık.", Gokkusagi, "kendi"),
    ("renk_dongusu", "Renk döngüsü", "Bütün klavye yanar, renkler sürekli döner. Tuşa basınca o sütun bir an söner.",
     RenkDongusu, "kendi"),
    ("nefes", "Nefes", "Klavye yavaşça alttan dolup boşalır, nefes alıp verir gibi.", Nefes, "kendi"),
    ("ates", "Ateş", "Alttan titreyen alevler. Yazdıkça alev harlanır.", Ates, "kendi"),
    ("okyanus", "Okyanus", "Üst üste binen dalgalar, arada bir büyük dalga.", Okyanus, "kendi"),
    ("yagmur", "Yağmur", "Rastgele damlalar ve ara sıra bastıran sağanak.", Yagmur, "kendi"),
    ("bloklar", "Yığılan bloklar", "Bloklar düşüp birikir, dolan satır silinir. Tuşla blok bırakabilirsin.",
     Bloklar, "kendi"),
    ("cylon", "Tarayıcı", "Sağa sola gidip gelen ışık ve arkasında sönen iz.", Cylon, "kendi"),
]
EFFECT_KEYS = [e[0] for e in EFFECTS]
AMBIENT_KEYS = [e[0] for e in EFFECTS if e[4] == "kendi"]
EFFECT_NAMES = {e[0]: e[1] for e in EFFECTS}
EFFECT_ANIMS = {e[0]: e[3].ANIMS for e in EFFECTS}
