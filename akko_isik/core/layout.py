"""Akko 5075B Plus ISO düzeni (kullanıcının klavyesinden).

Birimler: 1u = bir tuş genişliği. Toplam 16u genişlik, 6 satır (0 = üst).
Kod = scan code (set 1), genişletilmiş tuşlarda | 0xE000. Klavye düzeninden (TR/EN) bağımsızdır.
Canlı kanalda (Dik) sütun = int(tuş merkezinin x'i): bant = sütun + 1.
Doğrulandı: D ve C -> bant 5, boşluk -> 7. sütun.
"""
E = 0xE000
COLS = 16

# (kod, genişlik, ana yazı, üst yazı, koyu tuş mu); kod None = boşluk, kod 0 = LED'li ama tuş kodu yok (Fn)
_F = [(0x3B + i if i < 10 else (0x57 if i == 10 else 0x58), 1, "F%d" % (i + 1), "", False) for i in range(12)]
ROWS = [
    [(0x01, 1, "Esc", "", True), (None, .25, "", "", False)] + _F[0:4] + [(None, .25, "", "", False)]
    + _F[4:8] + [(None, .25, "", "", False)] + _F[8:12] + [(None, .25, "", "", False), (E | 0x53, 1, "Del", "", False)],
    [(0x29, 1, "^", "°", False), (0x02, 1, "1", "!", False), (0x03, 1, "2", '"', False), (0x04, 1, "3", "#", False),
     (0x05, 1, "4", "$", False), (0x06, 1, "5", "%", False), (0x07, 1, "6", "^", False), (0x08, 1, "7", "&", False),
     (0x09, 1, "8", "*", False), (0x0A, 1, "9", "(", False), (0x0B, 1, "0", ")", False), (0x0C, 1, "-", "_", False),
     (0x0D, 1, "=", "+", False), (0x0E, 2, "Backspace", "", True), (E | 0x47, 1, "Home", "", False)],
    [(0x0F, 1.5, "Tab", "", False)] + [(sc, 1, l, "", False) for sc, l in zip(range(0x10, 0x1A), "QWERTYUIOP")]
    + [(0x1A, 1, "[", "{", False), (0x1B, 1, "]", "}", False), (0x1C, 1.5, "↵", "", False), (E | 0x49, 1, "PgUp", "", False)],
    [(0x3A, 1.75, "CapsLock", "", False)] + [(sc, 1, l, "", False) for sc, l in zip(range(0x1E, 0x27), "ASDFGHJKL")]
    + [(0x27, 1, ";", ":", False), (0x28, 1, "'", "@", False), (0x2B, 1, "#", "~", False),
       (None, 1.25, "", "", False), (E | 0x51, 1, "PgDn", "", False)],
    [(0x2A, 1.25, "Shift", "", False), (0x56, 1, "<", ">", False)]
    + [(sc, 1, l, "", False) for sc, l in zip(range(0x2C, 0x33), "ZXCVBNM")]
    + [(0x33, 1, ",", "<", False), (0x34, 1, ".", ">", False), (0x35, 1, "/", "?", False),
       (0x36, 1.75, "Shift", "", False), (E | 0x48, 1, "↑", "", True), (E | 0x4F, 1, "End", "", False)],
    [(0x1D, 1.25, "Ctrl", "", False), (E | 0x5B, 1.25, "Win", "", False), (0x38, 1.25, "Alt", "", False),
     (0x39, 6.25, "", "", True), (E | 0x38, 1, "Alt", "", False), (0, 1, "Fn", "", False), (E | 0x1D, 1, "Ctrl", "", False),
     (E | 0x4B, 1, "←", "", True), (E | 0x50, 1, "↓", "", True), (E | 0x4D, 1, "→", "", True)],
]
ALT_LEGENDS = {0x10: "@", 0x12: "€"}            # AltGr yazıları (Q, E)
KNOB = {"x": 15.12, "y": 0.06, "d": 0.82}       # sağ üst topuz (u)
ISO_ENTER = {"top_x": 13.5, "top_w": 1.5, "bottom_x": 13.75, "bottom_w": 1.25}

# Tuş kodu olmayan ama sütunu bilinen girdiler (sağ Win, Ins, PrtSc, topuz)
EXTRA_X = {E | 0x5C: 10.5, E | 0x52: 15.5, E | 0x37: 15.5, E | 0x30: 15.5, E | 0x2E: 15.5, E | 0x20: 15.5}


def _col(x):
    return max(0, min(COLS - 1, int(x)))


def build():
    """(scan code -> x merkezi, çizim için tuş listesi)"""
    xs, keys = {}, []
    for r, row in enumerate(ROWS):
        x = 0.0
        for code, w, label, shift, dark in row:
            if code is not None:
                key = {"code": code, "x": x, "w": w, "r": r, "h": 1, "label": label, "shift": shift,
                       "alt": ALT_LEGENDS.get(code, ""), "dark": dark, "shape": "rect"}
                cx = x + w / 2
                if code == 0x1C:                          # ISO Enter: iki satırı kaplar
                    key.update(h=2, shape="iso_enter")
                    cx = ISO_ENTER["bottom_x"] + ISO_ENTER["bottom_w"] / 2
                key["col"] = _col(cx)
                key["i"] = len(keys)
                key["led_row"] = r
                keys.append(key)
                if code:
                    xs[code] = cx
            x += w
    xs.update(EXTRA_X)
    return xs, keys


KEY_X, KEYS = build()


def key_column(code):
    """scan code -> sütun 0..15; bilinmiyorsa None."""
    x = KEY_X.get(code)
    return None if x is None else _col(x)
