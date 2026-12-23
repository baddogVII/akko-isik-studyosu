"""Tuş tuş boyama (Custom): desen uygulamada saklanır, klavyeye yalnızca "Apply" ile tek yükleme gider.

Userpic (0x0C, analiz oturumu 23 Aralık 2026; gerçek klavyede çalıştı ve kalıcı oldu):
  `0C 00 80 01 sayfa 00 00 ck7` + 56 bayt, sayfa 0..6; sayfa 6 gelince flash'a yazılır.
  128 yuva × RGB = 384 baytlık akış (yuva = matris sütunu × 6 + satır), 56'şar bölünür; son sayfada 48 bayt + 8 sıfır.
  Mod 13 (User Picture) ile gösterilir; seçenek üst yarısı 0 = desen yuvası 0.
Kurallar: yalnız kullanıcı "Apply" deyince, desen aynıysa gönderme, yüklemeler arası >= 10 sn, sayfalar arası ~100 ms.
Animasyon, önizleme ya da sürgü için ASLA kullanılmaz. 0x8C (geri okuma) güvenilmez: kullanılmaz.
"""
import random

from .layout import KEYS, SLOTS
from .protocol import cmd, parse_hex

PAINT_KEY = "boyama"                        # ayarlardaki efekt anahtarı: klavye boyanan deseni gösterir
PAINT_MODE = 13
PAINT_PARAMS = [PAINT_MODE, 2, 4, 0x00, 0, 0, 0]   # mod 13, desen yuvası 0
PAGES = 7
PAGE_BYTES = 56
UPLOAD_GAP = 10.0                           # iki yükleme arası en az (sn)
PAGE_GAP = 0.1                              # sayfalar arası (sn)
SETTLE = 1.0                                # mod 13'e geçtikten sonra yüklemeden önce bekleme (sn)
VALID_SLOTS = frozenset(k["slot"] for k in KEYS)


def clean(d):
    """Ayardaki desen: {"yuva": "#rrggbb"}; geçersiz yuva/renk ve siyah (kapalı) atılır."""
    out = {}
    if not isinstance(d, dict):
        return out
    for k, v in d.items():
        try:
            slot = int(k)
        except (TypeError, ValueError):
            continue
        rgb = parse_hex(v)
        if slot in VALID_SLOTS and rgb is not None and any(rgb):
            out[str(slot)] = "#%02x%02x%02x" % rgb
    return out


def stream(pattern):
    """Desen -> 384 baytlık akış (yuva sırasıyla R, G, B; tuşu olmayan yuvalar 0)."""
    data = [0] * (SLOTS * 3)
    for k, v in clean(pattern).items():
        slot = int(k)
        data[slot * 3:slot * 3 + 3] = parse_hex(v)
    return data


def pages(pattern):
    """Klavyeye gidecek 7 paket (64 bayt, sağlama dahil)."""
    data = stream(pattern)
    data += [0] * (PAGES * PAGE_BYTES - len(data))
    out = []
    for n in range(PAGES):
        b = cmd(0x0C, [0x00, 0x80, 0x01, n, 0x00, 0x00])
        b[8:8 + PAGE_BYTES] = data[n * PAGE_BYTES:(n + 1) * PAGE_BYTES]
        out.append(b)
    return out


def key_pixels(pattern):
    """Ekran önizlemesi: düzen sırasıyla her tuşun (R, G, B) rengi."""
    p = clean(pattern)
    return [parse_hex(p.get(str(k["slot"]), "#000000")) for k in KEYS]


def random_color():
    """Rastgele canlı renk (tam doygun, tam parlak)."""
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(random.random(), 1.0, 1.0)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
