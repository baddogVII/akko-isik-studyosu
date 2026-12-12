"""Ayarlar: varsayılanlar, doğrulama, kaydet/yükle.

Efekt ayarları efekt başına tutulur:
  per[efekt]    = {"speed": 0.3..2.5, "intensity": 0.4..1.5}  (yoksa 1.0 / 1.0)
  colors[efekt] = "#rrggbb" (tek renk) | "dongu" (klavyenin renk döngüsü) | yok (klavyenin renkleri)
"""
import copy
import json
import os

from .. import APP_NAME
from .effects import AMBIENT_KEYS, EFFECT_KEYS
from .protocol import parse_hex

CYCLE = "dongu"
SIM_KEYS = ("effect", "per", "colors")                 # simülasyonda denenen ayarlar
EFFECT_DEFAULT = {"speed": 1.0, "intensity": 1.0}
LIMITS = {"speed": (0.3, 2.5), "intensity": (0.4, 1.5)}
DEFAULT_COLORS = {"gokkusagi": CYCLE, "ates": "#ff4a1c", "okyanus": "#2f7bff", "yagmur": "#59b8ff"}

DEFAULTS = {
    "effect": "gokkusagi", "enabled": True,
    "idle_on": False, "idle_min": 5, "idle_effect": "ates", "sim_on": False,
    "auto_update": True,
    "per": {},
    "colors": dict(DEFAULT_COLORS),
}


def defaults():
    return copy.deepcopy(DEFAULTS)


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
        if item != EFFECT_DEFAULT:
            out[k] = item
    return out


def clean(d, base=None):
    """d içindeki geçerli alanları base'in üzerine yazar; geçersizleri yok sayar."""
    s = copy.deepcopy(base) if base is not None else defaults()
    s.setdefault("per", {})
    s.setdefault("colors", {})
    if not isinstance(d, dict):
        return s
    if isinstance(d.get("colors"), dict):
        s["colors"] = {k: c for k, c in ((k, _clean_color(v)) for k, v in d["colors"].items())
                       if k in EFFECT_KEYS and c is not None}
    if isinstance(d.get("per"), dict):
        s["per"] = _clean_per(d["per"])
    if d.get("effect") in EFFECT_KEYS:
        s["effect"] = d["effect"]
    if d.get("idle_effect") in AMBIENT_KEYS:
        s["idle_effect"] = d["idle_effect"]
    try:
        s["idle_min"] = int(max(1, min(60, int(d["idle_min"]))))
    except (KeyError, TypeError, ValueError):
        pass
    for k in ("enabled", "idle_on", "sim_on", "auto_update"):
        if isinstance(d.get(k), bool):
            s[k] = d[k]
    s.pop("speed", None)                 # 0.0.1a'daki ortak hız/yoğunluk artık kullanılmıyor
    s.pop("intensity", None)
    return s


def effect_cfg(s, key):
    """Bir efektin hız ve yoğunluğu (ayarlanmamışsa varsayılan)."""
    cfg = dict(EFFECT_DEFAULT)
    cfg.update((s.get("per") or {}).get(key, {}))
    return cfg


def sim_from(settings):
    return {k: copy.deepcopy(settings[k]) for k in SIM_KEYS}


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    p = os.path.join(base, APP_NAME)
    os.makedirs(p, exist_ok=True)
    return p


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return defaults()
    s = clean(raw)
    if isinstance(raw, dict) and "per" not in raw:          # 0.0.1a ayar dosyası
        s["colors"].setdefault("gokkusagi", CYCLE)
    return s


def save(path, settings):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
