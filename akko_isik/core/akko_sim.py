"""AkkoRGB modlarının ekrandaki TEMSİLİ canlandırması (klavyenin kendi çizimi taklit edilir, birebir değildir).

frame() tuş başına (R, G, B) döndürür (layout.KEYS sırasıyla, 0..255); siyah = sönük.
Qt kullanmaz; motor her karede çağırır.
"""
import colorsys
import math
import random

from . import layout as L

KEYS = L.KEYS
POS = [((k["x"] + k["w"] / 2), k["r"] + 0.5) for k in KEYS]     # tuş merkezleri (u)
CX, CY = 8.0, 3.0


def _hsv(h, v=1.0, s=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, max(0.0, min(1.0, v)))
    return (r * 255, g * 255, b * 255)


class AkkoSim:
    def __init__(self):
        self.num = None
        self.reset()

    def reset(self):
        self.presses = []          # (x, y, t)
        self.items = []            # mod içi parçacıklar (damla, yıldız, çiçek, meteor)
        self.trail = [0.0] * len(KEYS)
        self.seed = random.Random(7)

    def press(self, col, t):
        """Tuşa basma: sütun biliniyor, satır bilinmiyor (orta satır varsayılır)."""
        self.presses = (self.presses + [(col + 0.5, 3.5, t)])[-12:]

    def frame(self, num, it, t, dt):
        if num != self.num:
            self.num = num
            self.reset()
        rate = 0.35 + 0.4 * it.get("speed", 2)                # ekranda 4 en hızlı
        bright = it.get("bright", 4) / 4.0
        isilti = it.get("isilti", True) or num == 3
        c = it.get("color", "#ff2a2a").lstrip("#")
        single = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        sub = it.get("sub", 0)
        T = t * rate
        out = []
        fn = getattr(self, "_m%d" % num, self._m1)
        vals = fn(T, dt * rate, sub)                           # tuş başına (ton, parlaklık)
        for h, v in vals:
            v = max(0.0, min(1.0, v)) * bright
            if v <= 0.02:
                out.append((0, 0, 0))
            elif isilti:
                out.append(_hsv(h, v))
            else:
                out.append(tuple(ch * v for ch in single))
        return out

    # -- yardımcılar
    def _fade_trail(self, dt, k=0.35):
        f = math.exp(-dt / k)
        self.trail = [v * f for v in self.trail]

    def _light_near(self, x, y, r=0.7, v=1.0):
        for i, (kx, ky) in enumerate(POS):
            d = math.hypot(kx - x, (ky - y) * 1.1)
            if d < r:
                self.trail[i] = max(self.trail[i], v * (1 - d / r * 0.5))

    # -- modlar: (ton, parlaklık) listesi
    def _m1(self, T, dt, sub):                     # Her Zaman Açık: soldan sağa gökkuşağı
        return [(x / 16 * 0.75, 1) for x, y in POS]

    def _m2(self, T, dt, sub):                     # Nefes
        v = 0.5 - 0.5 * math.cos(2 * math.pi * T / 3)
        h = int(T / 3) * 0.17
        return [(h, v)] * len(POS)

    def _m3(self, T, dt, sub):                     # Neon: bütün klavye renk değiştirir
        return [(T * 0.08, 1)] * len(POS)

    def _m4(self, T, dt, sub):                     # Dalga: aşağı (2) / yukarı (3) / soldan sağa (0) / sağdan sola (1)
        if sub in (0, 1):
            d = 1 if sub == 0 else -1
            return [(x / 16 - d * T * 0.25, 1) for x, y in POS]
        d = 1 if sub == 2 else -1
        return [(y / 6 - d * T * 0.25, 1) for x, y in POS]

    def _m5(self, T, dt, sub):                     # Dalgalanma: bastığın tuştan halka
        return self._rings(T, ring=True)

    def _m6(self, T, dt, sub):                     # Yıldız Parıltısı
        self._fade_trail(dt, 0.5)
        for _ in range(2):
            if self.seed.random() < dt * 12:
                i = self.seed.randrange(len(POS))
                self.trail[i] = 1.0
        return [(POS[i][0] / 16 + T * 0.05, v) for i, v in enumerate(self.trail)]

    def _m7(self, T, dt, sub):                     # Sabit Akış: zikzak (0) / geri dön (1)
        if sub == 1:
            return [(x / 16 - T * 0.2, 1) for x, y in POS]
        return [((x if int(y) % 2 == 0 else 16 - x) / 16 - T * 0.2, 1) for x, y in POS]

    def _m8(self, T, dt, sub):                     # Gölgeler Gibi: bastığın yer yanıp söner
        return self._rings(T, ring=False)

    def _m9(self, T, dt, sub):                     # Yakınlaşma: ışık ortaya toplanır
        return [(math.hypot(x - CX, (y - CY) * 2) / 10 + T * 0.25,
                 0.55 + 0.45 * math.sin(math.hypot(x - CX, (y - CY) * 2) * 0.9 + T * 3)) for x, y in POS]

    def _m10(self, T, dt, sub):                    # Sinüs Dalgası
        out = []
        for x, y in POS:
            wy = 3 + 2.4 * math.sin(x * 0.55 - T * 2.2)
            out.append((x / 16 + T * 0.05, max(0.0, 1 - abs(y - wy) / 1.3)))
        return out

    def _m11(self, T, dt, sub):                    # Akan Nehir: dış (0) / iç (1)
        d = -1 if sub == 0 else 1
        return [(math.hypot(x - CX, (y - CY) * 2) / 9 + d * T * 0.25, 1) for x, y in POS]

    def _m12(self, T, dt, sub):                    # Güne Açan Çiçekler
        if self.seed.random() < dt * 1.6:
            self.items.append((self.seed.uniform(1, 15), self.seed.uniform(0.5, 5.5), T, self.seed.random()))
        self.items = [f for f in self.items if T - f[2] < 2.2][-8:]
        out = []
        drift = 2.0 if sub != 1 else -2.0          # alt mod 0 sağa, 1 sola kayar
        for x, y in POS:
            h, v = 0.0, 0.0
            for fx, fy, t0, fh in self.items:
                a = T - t0
                r = a * 1.6
                d = math.hypot(x - fx - a * drift, (y - fy) * 1.2)
                w = max(0.0, 1 - abs(d - r) / 0.9) * (1 - a / 2.2)
                if w > v:
                    h, v = fh + d * 0.05, w
            out.append((h, v))
        return out

    def _m14(self, T, dt, sub):                    # Lazer: bastığın satırda iki yana çizgi
        out = []
        for x, y in POS:
            v = 0.0
            for px, py, t0 in self.presses:
                age = self._age(t0)
                if age > 1.0:
                    continue
                if abs(y - py) < 0.6 and abs(x - px) < age * 22:
                    v = max(v, 1 - age)
            out.append((x / 16, v))
        return out

    def _m15(self, T, dt, sub):                    # Zirve Dönüşü: merkez etrafında dönen ton
        d = -1 if sub == 1 else 1
        return [(math.atan2((y - CY) * 2, x - CX) / (2 * math.pi) + d * T * 0.25, 1) for x, y in POS]

    def _drops(self, T, dt, slant):
        if self.seed.random() < dt * 9:
            self.items.append([self.seed.uniform(-2 if slant else 0, 16), -0.5, self.seed.random()])
        self._fade_trail(dt, 0.18)
        keep = []
        for d in self.items:
            d[1] += dt * 7
            d[0] += dt * 7 * slant
            if d[1] < 6.5:
                self._light_near(d[0], d[1], 0.75)
                keep.append(d)
        self.items = keep[-60:]
        return [(POS[i][0] / 16, v) for i, v in enumerate(self.trail)]

    def _m16(self, T, dt, sub):                    # Eğimli Yağmur
        return self._drops(T, dt, 0.6)

    def _m17(self, T, dt, sub):                    # Yağmur Damlası
        return self._drops(T, dt, 0.0)

    def _m18(self, T, dt, sub):                    # Meteor: soldan sağa kayan izler
        if self.seed.random() < dt * 2.5:
            self.items.append([-1.0, float(self.seed.randrange(6)) + 0.5])
        self._fade_trail(dt, 0.25)
        keep = []
        for m in self.items:
            m[0] += dt * 14
            if m[0] < 17:
                self._light_near(m[0], m[1], 0.7)
                keep.append(m)
        self.items = keep[-10:]
        return [(POS[i][0] / 16, v) for i, v in enumerate(self.trail)]

    def _m19(self, T, dt, sub):                    # Işık İzi: hepsi yanık, bastığın yer söner ve yavaşça geri yanar
        out = []
        for x, y in POS:
            dark = 0.0
            for px, py, t0 in self.presses:
                age = self._age(t0)
                if age < 1.0:
                    dark = max(dark, max(0.0, 1 - math.hypot(x - px, (y - py) * 1.2) / 1.0) * (1 - age))
            out.append((x / 16 * 0.75, 1 - dark))
        self.presses = [p for p in self.presses if self._age(p[2]) < 1.0]
        return out

    def _m23(self, T, dt, sub):                    # Kuzey Işıkları: yeşil-mavi-mor dalgalanma
        out = []
        for x, y in POS:
            n = math.sin(x * 0.45 + T * 0.9) + math.sin(y * 0.9 - T * 0.6 + x * 0.2) + math.sin((x + y) * 0.3 + T * 0.4)
            out.append((0.33 + 0.18 * (n / 3), 0.55 + 0.45 * math.sin(n + T)))
        return out

    def _m24(self, T, dt, sub):                    # Sonsuz: sonsuzluk işareti çizen ışık
        self._fade_trail(dt, 0.4)
        d = 1 if sub == 0 else -1
        a = d * T * 1.8
        s = math.sin(a)
        x = CX + 6.5 * math.cos(a) / (1 + s * s)
        y = CY + 4.2 * s * math.cos(a) / (1 + s * s)
        self._light_near(x, y, 0.85)
        return [(POS[i][0] / 16, v) for i, v in enumerate(self.trail)]

    # -- tuşa tepki verenler için
    def _age(self, t0):
        return self._now - t0

    def _rings(self, T, ring):
        out = []
        for x, y in POS:
            v = 0.0
            for px, py, t0 in self.presses:
                age = self._age(t0)
                if age > 1.2:
                    continue
                d = math.hypot(x - px, (y - py) * 1.2)
                if ring:
                    v = max(v, max(0.0, 1 - abs(d - age * 9) / 1.0) * (1 - age / 1.2))
                else:
                    v = max(v, max(0.0, 1 - d / 1.2) * (1 - age / 1.2))
            out.append((x / 16, v))
        self.presses = [p for p in self.presses if self._age(p[2]) < 1.2]
        return out

    def step(self, num, it, t, dt, events):
        """Motor için: tuş olaylarını işler ve bir kare döndürür (t gerçek saniye)."""
        self._now = t
        for col, down in events:
            if down:
                self.press(col, t)
        return self.frame(num, it, t, dt)
