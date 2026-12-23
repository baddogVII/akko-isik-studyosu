"""Akko 5075B Plus ISO düzeni (kullanıcının klavyesinden). Veriler layout_iso_uk.json dosyasında.

Birimler: 1u = bir tuş genişliği. Toplam 16u genişlik, 6 satır (0 = üst).
Kod = scan code (set 1), genişletilmiş tuşlarda | 0xE000. Klavye düzeninden (TR/EN) bağımsızdır.
Canlı kanalda (Dik) sütun = int(tuş merkezinin x'i): bant = sütun + 1.
Doğrulandı: D ve C -> bant 5, boşluk -> 7. sütun.
Tuş başına renk yuvası (userpic) = matris sütunu × 6 + matris satırı (W = 14, # = 81 klavyede doğrulandı).
"""
import json
import os

E = 0xE000
COLS = 16
SLOTS = 128            # tuş başına renk (userpic) yuvası: sütun×6 + satır
LAYOUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout_iso_uk.json")


def _code(text):
    return int(text, 16)


def load(path=LAYOUT_FILE):
    """Düzen dosyası (layout_iso_uk.json) -> (satırlar, düzen bilgileri). Satır girdisi:
    (kod, genişlik, ana yazı, üst yazı, koyu mu, (matris satırı, matris sütunu)); kod None = boşluk."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    rows = []
    for row in doc["rows"]:
        out = []
        for e in row:
            if "gap" in e:
                out.append((None, e["gap"], "", "", False, None))
            else:
                out.append((_code(e["code"]), e["w"], e.get("label", ""), e.get("shift", ""), bool(e.get("dark")),
                            tuple(e["matrix"])))
        rows.append(out)
    return rows, doc


ROWS, _DOC = load()
ALT_LEGENDS = {_code(k): v for k, v in _DOC.get("alt_legends", {}).items()}      # AltGr yazıları (Q, E)
KNOB = _DOC["knob"]                            # sağ üst topuz (u); LED'i yok
ISO_ENTER = _DOC["iso_enter"]
# Tuş kodu olmayan ama sütunu bilinen girdiler (sağ Win, Ins, PrtSc, topuz)
EXTRA_X = {_code(k): v for k, v in _DOC.get("extra_x", {}).items()}


def _col(x):
    return max(0, min(COLS - 1, int(x)))


def build():
    """(scan code -> x merkezi, çizim için tuş listesi)"""
    xs, keys = {}, []
    for r, row in enumerate(ROWS):
        x = 0.0
        for code, w, label, shift, dark, matrix in row:
            if code is not None:
                key = {"code": code, "x": x, "w": w, "r": r, "h": 1, "label": label, "shift": shift,
                       "alt": ALT_LEGENDS.get(code, ""), "dark": dark, "shape": "rect",
                       "matrix": matrix, "slot": matrix[1] * 6 + matrix[0]}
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
