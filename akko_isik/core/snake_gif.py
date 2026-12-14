"""DENEYSEL: klavyenin belleğine yüklenecek "yılan oynanıyormuş gibi" animasyon (25. mod oynatır).

Yuva numarası = matris sütunu * 6 + satır (satır 0 = en üst). Doğrulanan: W = 14 (Tab satırının 3. tuşu).
Matris sütunu burada satırdaki sıraya göre tahmin edilir; alt satır (boşluk) bu yüzden kullanılmaz.
"""
from . import layout as L

ROWS = (1, 2, 3)        # rakam, Tab ve Caps satırları
WIDTH = 13              # her satırın ilk 13 tuşu
DELAY = 120             # kare süresi (resmi sürücüde frameDelay; birimi büyük ihtimalle ms)


def slot_of(key):
    row = sorted((k for k in L.KEYS if k["r"] == key["r"]), key=lambda k: k["x"])
    return row.index(key) * 6 + key["r"]


def path():
    """Yılanın izlediği yol: 1. satır soldan sağa, 2. satır sağdan sola, 3. satır soldan sağa."""
    cells = []
    for n, r in enumerate(ROWS):
        row = sorted((k for k in L.KEYS if k["r"] == r), key=lambda k: k["x"])[:WIDTH]
        cells += row if n % 2 == 0 else row[::-1]
    return cells


def frames():
    """[(kare yuvaları: 128 x RGB), ...] ve aynı karelerin tuş listesi (ekran önizlemesi için)."""
    cells = path()
    n = len(cells)
    apples = [n // 2, n - 4, 6]
    length, apple_i = 4, 0
    out, keys_out = [], []
    for step in range(n):
        head = step
        if head == apples[apple_i % len(apples)]:
            length += 1
            apple_i += 1
        slots = [(0, 0, 0)] * 128
        lit = {}
        apple = cells[apples[apple_i % len(apples)]]
        lit[apple["i"]] = (255, 20, 20)
        for j in range(length):
            idx = head - j
            if idx < 0:
                break
            k = cells[idx]
            g = 255 if j == 0 else max(60, 200 - j * 25)
            lit[k["i"]] = (40, g, 40) if j else (180, 255, 120)
        for k in L.KEYS:
            if k["i"] in lit:
                s = slot_of(k)
                if s < 128:
                    slots[s] = lit[k["i"]]
        out.append(slots)
        keys_out.append(lit)
    return out, keys_out
