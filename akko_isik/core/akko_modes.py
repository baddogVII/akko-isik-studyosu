"""AkkoRGB: klavyenin kendi (firmware) ışık modları.

Numaralar Cloud Driver kayıtlarından çıkarıldı (Aralık 2026). Klavyeye SET_LEDPARAM (0x07) ile gider:
  [mod, hız, parlaklık, seçenek, R, G, B]
  - hız: Cloud Driver'daki 0..4 çubuğunun TERSİ gider (ekranda 4 = klavyeye 0, en hızlı)
  - parlaklık: 0..4
  - seçenek: üst yarı alt mod, alt yarı 7 = Işıltı (klavyenin renkleri) / 8 = seçilen tek renk
Listede olmayanlar: 13 Kullanıcı Profili, 20/22 müzik takibi (CustomRGB bunları kullanır),
21 Işık Gölgesi (ekran rengi, 0x0E canlı renk akışı). 25 ve üstü firmware'de yok (klavye karanlık kalır), gönderilmez.
"""
from .protocol import parse_hex

ISILTI, SINGLE = 7, 8
DEFAULT = {"speed": 2, "bright": 4, "isilti": True, "color": "#ff2a2a"}

# numara, ad, açıklama, alt modlar [(değer, ad)], grup ("tepki" / "kendi"), özellikler
_T, _K = "tepki", "kendi"
MODES = [
    (1, "Her Zaman Açık", "Bütün tuşlar sürekli yanar. Işıltı açıkken soldan sağa gökkuşağı renkleri.", [], _K,
     {"speed": False}),
    (2, "Nefes", "Bütün tuşlar yavaşça yanıp söner. Işıltı açıkken her nefeste renk değişir.", [], _K, {}),
    (3, "Neon", "Bütün klavye renkten renge yumuşakça geçer.", [], _K, {"color": False}),
    (4, "Dalga", "Klavye boyunca akan renk dalgası.",
     [(2, "Aşağı"), (3, "Yukarı"), (0, "Soldan sağa"), (1, "Sağdan sola")], _K, {}),   # 0 ve 1 Cloud Driver'da yok
    (5, "Dalgalanma", "Bastığın tuştan yayılan halka.", [], _T, {}),
    (6, "Yıldız Parıltısı", "Rastgele tuşlar yıldız gibi parlayıp söner.", [], _K, {}),
    (7, "Sabit Akış", "Renkler tuşların üzerinden akar.", [(0, "Zikzak"), (1, "Geri dön")], _K, {}),
    (8, "Gölgeler Gibi", "Bastığın tuş yanar ve yavaşça söner.", [], _T, {}),
    (9, "Yakınlaşma", "Işık ortaya doğru toplanır.", [], _K, {}),
    (10, "Sinüs Dalgası", "Klavyede kıvrılarak ilerleyen dalga.", [], _K, {}),
    (11, "Akan Nehir", "Merkezden kenarlara ya da kenarlardan merkeze akan ışık. Klavyenin fabrika ayarı.",
     [(0, "Dış"), (1, "İç")], _K, {}),
    (12, "Güne Açan Çiçekler", "Klavyede açılıp kapanan ışık çiçekleri.", [(0, "Sağa doğru"), (1, "Sola doğru")], _K,
     {}),   # alt modlar klavyenin listesinde yok; Cloud Driver kodunda right 0 / left 1
    (14, "Lazer", "Bastığın tuştan çıkan ışık çizgisi.", [], _T, {}),
    (15, "Zirve Dönüşü", "Klavyenin etrafında dönen ışık.", [(0, "Saat yönünün tersine"), (1, "Saat yönünde")], _K,
     {}),
    (16, "Eğimli Yağmur", "Çapraz yağan ışık damlaları.", [], _K, {}),
    (17, "Yağmur Damlası", "Yukarıdan düşen ışık damlaları.", [], _K, {}),
    (18, "Meteor", "Klavyede kayan meteorlar.", [], _K, {}),
    (19, "Işık İzi", "Bütün tuşlar yanar; bastığın tuş kısa süre söner, yazdıkça arkanda iz kalır.", [], _T, {}),
    # 19: başka bir modelin belgelerinde "Reactive Off"; kullanıcı Cloud Driver'da kendi kendine sanmıştı
    (23, "Kuzey Işıkları", "Kuzey ışıkları gibi dalgalanan renkler.", [], _K, {}),
    (24, "Sonsuz", "Sonsuzluk işareti çizerek dönen ışık.", [(0, "Sağ"), (1, "Sol")], _K, {}),
]


def key_of(num):
    return "akko_%d" % num


AKKO = {key_of(m[0]): {"num": m[0], "name": m[1], "desc": m[2], "subs": m[3], "group": m[4],
                       "speed": m[5].get("speed", True), "color": m[5].get("color", True),
                       "off": m[5].get("off", False)} for m in MODES}
AKKO_KEYS = [k for k, m in AKKO.items() if not m["off"]]      # seçilebilenler ("off": şimdilik kapalı)
AKKO_NAMES = {k: v["name"] for k, v in AKKO.items()}


def clean_item(d):
    """Bir AkkoRGB modunun ayarlarını doğrular; eksikler varsayılan olur."""
    d = d if isinstance(d, dict) else {}
    out = dict(DEFAULT)
    for k in ("speed", "bright"):
        try:
            out[k] = max(0, min(4, int(d[k])))
        except (KeyError, TypeError, ValueError):
            pass
    if isinstance(d.get("isilti"), bool):
        out["isilti"] = d["isilti"]
    rgb = parse_hex(d.get("color"))
    if rgb is not None:
        out["color"] = "#%02x%02x%02x" % rgb
    if isinstance(d.get("sub"), int):
        out["sub"] = d["sub"]
    return out


def item(settings, key):
    """Ayarlardan bir modun (doğrulanmış) ayarı; alt mod yoksa ilk alt mod."""
    it = clean_item((settings.get("akko") or {}).get(key))
    subs = [v for v, _ in AKKO[key]["subs"]]
    if subs and it.get("sub") not in subs:
        it["sub"] = subs[0]
    if not subs:
        it.pop("sub", None)
    return it


def params(key, it):
    """Klavyeye gidecek SET_LEDPARAM değerleri."""
    m = AKKO[key]
    isilti = it["isilti"] or not m["color"]
    rgb = parse_hex(it["color"]) or (255, 42, 42)
    opt = ((it.get("sub") or 0) << 4) | (ISILTI if isilti else SINGLE)
    speed = 4 - it["speed"] if m["speed"] else 2
    return [m["num"], speed, it["bright"], opt] + list(rgb)
