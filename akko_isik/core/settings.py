"""Ayarlar: varsayılanlar, doğrulama, kaydet/yükle.

Efekt ayarları efekt başına tutulur:
  per[efekt]    = {"speed": 0.3..2.5, "intensity": 0.4..1.5}  (yoksa 1.0 / 1.0)
  colors[efekt] = "#rrggbb" (tek renk) | "dongu" (klavyenin renk döngüsü) | yok (klavyenin renkleri)
"""
import copy
import json
import os
import shutil

from . import paint
from .. import APP_NAME, LEGACY_APP_NAME, MAIN_APP_NAME
from .akko_modes import AKKO_KEYS, clean_item as _clean_akko
from .effects import AMBIENT_KEYS, EFFECT_ANIMS, EFFECT_KEYS
from .protocol import parse_hex

CYCLE = "dongu"
ALL_KEYS = EFFECT_KEYS + AKKO_KEYS                    # CustomRGB efektleri + AkkoRGB (klavyenin modları)
SIM_KEYS = ("effect", "per", "colors", "akko")                 # simülasyonda denenen ayarlar
EFFECT_DEFAULT = {"speed": 1.0, "intensity": 1.0}
LIMITS = {"speed": (0.3, 2.5), "intensity": (0.4, 1.5)}
DEFAULT_COLORS = {"renk_dongusu": CYCLE, "nefes": "#18d6e0", "ates": "#ff4a1c", "okyanus": "#2f7bff",
                  "matrix": "#00ff41", "kum_saati": "#ffb03a"}
SCHEMA = 4              # ayar dosyası biçimi: 1 = 0.0.1a, (yok) = 0.0.2a, 2 = 0.0.3a, 3 = 0.0.5a (Matrix yağmuru),
                        # 4 = kum saati'nin varsayılan rengi

DEFAULTS = {
    "schema": SCHEMA, "effect": "gokkusagi", "enabled": True,
    "idle_on": False, "idle_min": 5, "idle_effect": "ates", "sim_on": False,
    "auto_update": True,
    "audio_device": "default",   # Müzik efektinin dinlediği ses çıkışı: "default" (Windows'ta seçili) ya da cihaz adı
    "per": {},
    "colors": dict(DEFAULT_COLORS),
    "akko": {},           # AkkoRGB modlarının ayarları: {"akko_7": {speed, bright, isilti, color, sub}}
}


# Profiller (uygulamanın kendi ışık profilleri; klavyenin belleğine yazılmaz): bir profilin sakladığı ayarlar
PROFILE_KEYS = ("effect", "per", "colors", "akko", "idle_on", "idle_min", "idle_effect", "paint")
DEFAULT_PROFILE = "Default"
MAX_PROFILES = 20
MAX_NAME = 32


def snapshot(s):
    """Ayarlardan profilin sakladığı kısım (kopya)."""
    return {k: copy.deepcopy(s.get(k, {} if k == "paint" else None)) for k in PROFILE_KEYS}


def clean_name(name):
    """Profil adı: baştaki/sondaki boşluklar atılır, en fazla MAX_NAME karakter; geçersizse None."""
    if not isinstance(name, str):
        return None
    name = " ".join(name.split())[:MAX_NAME]
    return name or None


def _clean_profiles(d):
    out = {}
    for name, snap in d.items():
        name = clean_name(name)
        if name is None or name in out or not isinstance(snap, dict) or len(out) >= MAX_PROFILES:
            continue
        base = defaults(profiles=False)
        base["paint"] = {}
        out[name] = snapshot(clean(snap, base))
    return out


def defaults(profiles=True):
    s = copy.deepcopy(DEFAULTS)
    if profiles:
        s["profiles"] = {DEFAULT_PROFILE: snapshot(s)}
        s["profile"] = DEFAULT_PROFILE
    return s


def _clean_color(v):
    if v == CYCLE:
        return CYCLE
    rgb = parse_hex(v)
    return None if rgb is None else "#%02x%02x%02x" % rgb


def _clean_per(d):
    out = {}
    for k, cfg in (d or {}).items():
        if k not in EFFECT_KEYS or not isinstance(cfg, dict):
            continue
        item = {}
        for name, (lo, hi) in LIMITS.items():
            try:
                item[name] = round(max(lo, min(hi, float(cfg[name]))), 2)
            except (KeyError, TypeError, ValueError):
                item[name] = EFFECT_DEFAULT[name]
        anims = [a for a, _ in EFFECT_ANIMS.get(k, [])]
        if cfg.get("anim") in anims[1:]:            # varsayılan (ilk) animasyon kaydedilmez
            item["anim"] = cfg["anim"]
        if item != EFFECT_DEFAULT:
            out[k] = item
    return out


def clean(d, base=None):
    """d içindeki geçerli alanları base'in üzerine yazar; geçersizleri yok sayar."""
    s = copy.deepcopy(base) if base is not None else defaults()
    s.setdefault("per", {})
    s.setdefault("colors", {})
    s.setdefault("akko", {})
    if not isinstance(d, dict):
        return s
    if isinstance(d.get("colors"), dict):
        s["colors"] = {k: c for k, c in ((k, _clean_color(v)) for k, v in d["colors"].items())
                       if k in EFFECT_KEYS and c is not None}
    if isinstance(d.get("per"), dict):
        s["per"] = _clean_per(d["per"])
    if isinstance(d.get("akko"), dict):
        s["akko"] = {k: _clean_akko(v) for k, v in d["akko"].items() if k in AKKO_KEYS}
    if d.get("effect") in ALL_KEYS or d.get("effect") == paint.PAINT_KEY:
        s["effect"] = d["effect"]
    for k in ("paint", "paint_applied"):          # Custom: boyanan desen ve klavyeye en son yüklenen desen
        if k in d:
            s[k] = paint.clean(d[k])
    if isinstance(d.get("profiles"), dict):
        profs = _clean_profiles(d["profiles"])
        if profs:
            s["profiles"] = profs
    if s.get("profiles") and s.get("profile") not in s["profiles"]:
        s["profile"] = next(iter(s["profiles"]))
    if clean_name(d.get("profile")) in (s.get("profiles") or {}):
        s["profile"] = clean_name(d["profile"])
    if d.get("idle_effect") in AMBIENT_KEYS:
        s["idle_effect"] = d["idle_effect"]
    try:
        s["idle_min"] = int(max(1, min(60, int(d["idle_min"]))))
    except (KeyError, TypeError, ValueError):
        pass
    if isinstance(d.get("audio_device"), str) and 0 < len(d["audio_device"]) <= 200:
        s["audio_device"] = d["audio_device"]
    for k in ("enabled", "idle_on", "sim_on", "auto_update"):
        if isinstance(d.get(k), bool):
            s[k] = d[k]
    s.pop("speed", None)                 # 0.0.1a'daki ortak hız/yoğunluk artık kullanılmıyor
    s.pop("intensity", None)
    return s


def effect_cfg(s, key):
    """Bir efektin hız, yoğunluk ve animasyonu (ayarlanmamışsa varsayılan)."""
    cfg = dict(EFFECT_DEFAULT)
    anims = EFFECT_ANIMS.get(key) or []
    if anims:
        cfg["anim"] = anims[0][0]
    cfg.update((s.get("per") or {}).get(key, {}))
    return cfg


def sim_from(settings):
    return {k: copy.deepcopy(settings[k]) for k in SIM_KEYS}


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    p = os.path.join(base, APP_NAME)
    if not os.path.isdir(p):                # Eclypse adına geçiş: eski klasördeki ayarlar bir kez kopyalanır
        old = os.path.join(base, APP_NAME.replace(MAIN_APP_NAME, LEGACY_APP_NAME))
        os.makedirs(p, exist_ok=True)
        src = os.path.join(old, "ayarlar.json")
        if os.path.isfile(src):
            try:
                shutil.copyfile(src, os.path.join(p, "ayarlar.json"))
            except OSError:
                pass
    os.makedirs(p, exist_ok=True)
    return p


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return defaults()
    s = clean(raw)
    old = raw.get("schema", 1) if isinstance(raw, dict) else SCHEMA
    if old < 2:
        # 0.0.3a: renk döngüsü ayrı efekt oldu; Gökkuşağı klavyenin kendi renklerini kullanır
        if s["colors"].get("gokkusagi") == CYCLE:
            del s["colors"]["gokkusagi"]
        for k, v in DEFAULT_COLORS.items():
            s["colors"].setdefault(k, v)
    if old < 3:
        s["colors"].setdefault("matrix", DEFAULT_COLORS["matrix"])     # 0.0.5a: yeni efekt, varsayılan rengiyle
    if old < 4:
        s["colors"].setdefault("kum_saati", DEFAULT_COLORS["kum_saati"])   # yeni efekt, varsayılan rengiyle
    if not (isinstance(raw, dict) and isinstance(raw.get("profiles"), dict) and raw["profiles"]):
        s["profiles"] = {DEFAULT_PROFILE: snapshot(s)}            # profillerden önceki dosya: ayarlar "Default" olur
        s["profile"] = DEFAULT_PROFILE
    s["schema"] = SCHEMA
    return s


def save(path, settings):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
