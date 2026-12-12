"""Ayarlar: varsayılanlar, doğrulama, kaydet/yükle."""
import json
import os

from .. import APP_NAME
from .effects import AMBIENT_KEYS, EFFECT_KEYS
from .protocol import parse_hex

SIM_KEYS = ("effect", "speed", "intensity", "colors")     # simülasyonda denenen ayarlar

DEFAULTS = {
    "effect": "dalga", "speed": 1.0, "intensity": 1.0, "enabled": True,
    "idle_on": False, "idle_min": 5, "idle_effect": "ates", "sim_on": False,
    "auto_update": True,
    # efekt -> "#rrggbb" (yoksa klavyenin kendi renkleri)
    "colors": {"ates": "#ff4a1c", "okyanus": "#2f7bff", "yagmur": "#59b8ff"},
}


def clean(d, base=None):
    """d içindeki geçerli alanları base'in üzerine yazar; geçersizleri yok sayar."""
    s = dict(base or DEFAULTS)
    s["colors"] = dict(s.get("colors") or {})
    if not isinstance(d, dict):
        return s
    if isinstance(d.get("colors"), dict):
        s["colors"] = {k: "#%02x%02x%02x" % parse_hex(v) for k, v in d["colors"].items()
                       if k in EFFECT_KEYS and parse_hex(v) is not None}
    if d.get("effect") in EFFECT_KEYS:
        s["effect"] = d["effect"]
    if d.get("idle_effect") in AMBIENT_KEYS:
        s["idle_effect"] = d["idle_effect"]
    for k, lo, hi in (("speed", 0.3, 2.5), ("intensity", 0.4, 1.5)):
        try:
            s[k] = round(max(lo, min(hi, float(d[k]))), 2)
        except (KeyError, TypeError, ValueError):
            pass
    try:
        s["idle_min"] = int(max(1, min(60, int(d["idle_min"]))))
    except (KeyError, TypeError, ValueError):
        pass
    for k in ("enabled", "idle_on", "sim_on", "auto_update"):
        if isinstance(d.get(k), bool):
            s[k] = d[k]
    return s


def sim_from(settings):
    return {k: (dict(settings[k]) if k == "colors" else settings[k]) for k in SIM_KEYS}


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    p = os.path.join(base, APP_NAME)
    os.makedirs(p, exist_ok=True)
    return p


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return clean(json.load(f))
    except (OSError, ValueError):
        return clean({})


def save(path, settings):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
