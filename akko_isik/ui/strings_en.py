"""Arayüzün İngilizce adları. Çekirdek (core) anahtarlarla çalışır; görünen adlar yalnızca burada."""
from ..core.akko_modes import AKKO, MODES as AKKO_MODES, key_of as akko_key
from ..core.effects import EFFECTS

# CustomRGB efektleri: anahtar -> (ad, açıklama)
EFFECTS_EN = {
    "dalga": ("Ripple", "A ring spreads left and right from the key you press."),
    "isi": ("Heatmap", "The areas you type most warm up and rise, then slowly cool down."),
    "fisek": ("Fireworks", "A key launches like a rocket, bursts at the top and sparks fall back down."),
    "sarj": ("Charge & Burst", "Hold a key to fill its column. Release it, or hold too long, for a shock wave."),
    "fiskiye": ("Fountain", "Every keystroke shoots water up; gravity pulls it back down."),
    "gokkusagi": ("Rainbow", "The keyboard's rainbow colours: all keys lit, a sine wave or a horizontal flow."),
    "renk_dongusu": ("Color Cycle", "The whole keyboard glows and fades smoothly from colour to colour."),
    "nefes": ("Breathing", "The whole keyboard slowly brightens and dims, like breathing."),
    "ates": ("Fire", "Flickering flames rise from the bottom and flare up now and then."),
    "okyanus": ("Ocean", "Overlapping waves, with a big wave every so often."),
    "bloklar": ("Stacking Blocks", "Blocks fall and pile up; a full row is cleared."),
    "cylon": ("Scanner", "A light sweeps back and forth with a fading trail."),
    "muzik": ("Music", "Follows the sound your computer plays: equalizer, bass hits or a level meter."),
    "kum_saati": ("Hourglass", "Light drains from the left half through the middle and piles up on the right, "
                               "then flips."),
    "matrix": ("Matrix Rain", "Columns light up at once and the light trickles down, like green code rain."),
}

ANIMS_EN = {"ekolayzir": "Equalizer", "ekolayzir_bas": "Equalizer + bass hit", "seviye": "Level meter", "tum": "All keys", "sinus": "Sine wave", "yatay_sag": "Horizontal flow: left to right",
            "yatay_sol": "Horizontal flow: right to left"}

# AkkoRGB (klavyenin kendi animasyonları): numara -> (ad, açıklama, {alt mod değeri: ad})
AKKO_EN = {
    1: ("Always On", "All keys stay lit. With Dazzle on, rainbow colours from left to right.", {}),
    2: ("Breath", "All keys slowly fade in and out. With Dazzle on, each breath changes colour.", {}),
    3: ("Neon", "The whole keyboard blends smoothly from colour to colour.", {}),
    4: ("Wave", "A colour wave flowing across the keyboard.",
        {2: "Down", 3: "Up", 0: "Left to right", 1: "Right to left"}),
    5: ("Ripple", "A ring spreading out from the key you press.", {}),
    6: ("Stars Twinkle", "Random keys twinkle like stars and fade.", {}),
    7: ("Steady Stream", "Colours flow across the keys.", {0: "Zigzag", 1: "Bounce back"}),
    8: ("Like Shadows", "The key you press lights up and slowly fades.", {}),
    9: ("Converage", "Light gathers towards the centre.", {}),
    10: ("Sine Wave", "A wave curling its way across the keyboard.", {}),
    11: ("Flowing Spring", "Light flows from the centre to the edges or back. The keyboard's factory setting.",
         {0: "Outward", 1: "Inward"}),
    12: ("Flowers Blooming", "Flowers of light opening and closing across the keyboard.",
         {0: "To the right", 1: "To the left"}),
    14: ("Laser", "A line of light shoots out from the key you press.", {}),
    15: ("Peak Turn", "Light circling around the keyboard.", {0: "Counter-clockwise", 1: "Clockwise"}),
    16: ("Inclined Rain", "Drops of light falling diagonally.", {}),
    17: ("Raindrop", "Drops of light falling from the top.", {}),
    18: ("Meteor", "Meteors sliding across the keyboard.", {}),
    19: ("Light Trace", "All keys lit; the key you press goes dark briefly and you leave a trail as you type.", {}),
    23: ("Aurora", "Colours rippling like the aurora.", {}),
    24: ("Endless", "Light tracing an infinity sign.", {0: "Right", 1: "Left"}),
}

SLED_MODES_EN = {0: "Off", 1: "Always On", 2: "Breathing", 3: "Neon", 4: "Wave", 5: "Steady Flow"}
SLED_SUBS_EN = {4: [(0, "Right"), (1, "Left"), (2, "Down"), (3, "Up")],
                5: [(0, "Zigzag"), (1, "Bounce back")]}

GROUPS_EN = {"tepki": "Reactive", "kendi": "Ambient"}


# Cloud Driver'daki sıra (efekt listesi bu sırayla gösterilir)
CLOUD_ORDER = [1, 2, 18, 5, 23, 17, 9, 7, 3, 4, 6, 8, 10, 11, 12, 14, 15, 16, 19, 24, 13, 20, 22, 21]


def effect_name(key):
    if key == "boyama":
        return "Custom (per-key colour)"
    if key in EFFECTS_EN:
        return EFFECTS_EN[key][0]
    if key in AKKO:
        return AKKO_EN.get(AKKO[key]["num"], (AKKO[key]["name"],))[0]
    return key


def effect_desc(key):
    if key in EFFECTS_EN:
        return EFFECTS_EN[key][1]
    if key in AKKO:
        return AKKO_EN.get(AKKO[key]["num"], (None, AKKO[key]["desc"]))[1]
    return ""


def akko_subs(key):
    """[(değer, ad)] — alt modlar İngilizce, sıra çekirdekteki gibi."""
    names = AKKO_EN.get(AKKO[key]["num"], (None, None, {}))[2]
    return [(v, names.get(v, n)) for v, n in AKKO[key]["subs"]]


ALL_KEYS = [e[0] for e in EFFECTS] + [akko_key(m[0]) for m in AKKO_MODES]
