"""Eclypse tasarım belirteçleri (DESIGN.md): renkler, yazı tipleri, ölçüler. Tek kaynak budur;
theme.qss içindeki @ad yer tutucuları bu değerlerle doldurulur."""

# Renk sistemi: Dark Corona / Amber
BG_CANVAS = "#08090A"        # tutulmanın koyu çekirdeği (saf siyah değil; kullanıcı isteğiyle maviliği alındı)
BG_SURFACE = "#0F1011"       # paneller, sol menü, sağ panel
BG_ELEVATED = "#18191B"      # giriş kutuları, üzerine gelme, etkin hap düğmeler
BORDER_SUBTLE = "#222326"
TEXT_PRIMARY = "#EEEEEF"
TEXT_SECONDARY = "#9D9DA3"
TEXT_DISABLED = "#5E5E64"
ACCENT_PRIMARY = "#F5B700"   # korona altını
ACCENT_SECONDARY = "#FF7A1A" # dış parıltı kehribarı
STATUS_OK = "#38D399"
STATUS_WARN = "#FBBF24"
STATUS_ERROR = "#F87171"

# Yazı tipleri (Windows'ta hazır gelenler)
DISPLAY_FONT = "Segoe UI Semibold"
BODY_FONT = "Segoe UI"

# Ölçüler (piksel)
RAIL_WIDTH = 200
INSPECTOR_WIDTH = 290
RADIUS = 10
RADIUS_SMALL = 7
RADIUS_PX, RADIUS_SMALL_PX = "%dpx" % RADIUS, "%dpx" % RADIUS_SMALL

# Hazır renk paleti (sağ paneldeki renk örnekleri)
SWATCHES = ["#F5B700", "#FF7A1A", "#FF3B30", "#FF4FA3", "#9B5CFF", "#2F7BFF", "#18D6E0", "#38D399", "#EDF1F7"]


def as_dict():
    """theme.qss yer tutucuları için: @bg_canvas -> #0B0D12 gibi."""
    return {k.lower(): v for k, v in globals().items()
            if k.isupper() and isinstance(v, (str, int)) and not k.startswith("_")}
