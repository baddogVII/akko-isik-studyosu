"""Arayüz sözleşmesi: arayüzün gösterdiği durum (dataclass) ve arka uca giden komutlar (kuyruk).

Arayüz klavyeye hiçbir zaman doğrudan dokunmaz. Kullanıcı bir şey değiştirince bir komut kuyruğa girer;
kuyruk kısa aralıklarla boşaltılır ve komutlar Controller'a (motorun tek giriş noktası) iletilir. Aynı türden
art arda gelen komutlar (ör. sürgü sürüklenirken) birleştirilir. Bu dosya Qt kullanmaz; Qt sinyalleri bridge.py'de.
"""
from dataclasses import dataclass, field

from ..core.akko_modes import AKKO
from ..core.effects import EFFECT_ANIMS, EFFECT_COLORS
from ..core.paint import PAINT_KEY
from ..core.settings import CYCLE
from . import strings_en as EN

# ---------------------------------------------------------------- komutlar


@dataclass(frozen=True)
class SelectEffect:
    key: str


@dataclass(frozen=True)
class SetSpeed:
    value: int          # CustomRGB: yüzde (30..250); AkkoRGB: 0..4


@dataclass(frozen=True)
class SetBrightness:
    value: int          # CustomRGB: yoğunluk yüzdesi (40..150); AkkoRGB: 0..4


@dataclass(frozen=True)
class SetColor:
    value: object       # None = klavyenin renkleri (Dazzle), CYCLE = renk döngüsü, "#rrggbb" = tek renk


@dataclass(frozen=True)
class SetAnim:
    value: str


@dataclass(frozen=True)
class SetSubMode:
    value: int


@dataclass(frozen=True)
class ResetEffect:
    pass


@dataclass(frozen=True)
class SetPower:
    on: bool


class CommandQueue:
    """Arayüz komutlarını toplar; flush() sırayla Controller'a uygular. Aynı türden son komut öncekilerin yerini
    alır (sürgü sürüklenirken yalnızca son değer gider), türler arası sıra korunur."""

    def __init__(self, controller):
        self.c = controller
        self.items = []

    def push(self, cmd):
        self.items = [x for x in self.items if type(x) is not type(cmd)] + [cmd]

    def __len__(self):
        return len(self.items)

    def flush(self):
        items, self.items = self.items, []
        for cmd in items:
            self._apply(cmd)
        return len(items)

    def _apply(self, cmd):
        c = self.c
        v = c.view()
        key = v["effect"]
        if isinstance(cmd, SelectEffect):
            c.change({"effect": cmd.key})
        elif isinstance(cmd, SetPower):
            c.update({"enabled": bool(cmd.on)})
        elif isinstance(cmd, ResetEffect):
            (c.reset_akko if key in AKKO else c.reset_effect)()
        elif key in AKKO:
            if isinstance(cmd, SetSpeed):
                c.set_akko({"speed": int(cmd.value)})
            elif isinstance(cmd, SetBrightness):
                c.set_akko({"bright": int(cmd.value)})
            elif isinstance(cmd, SetSubMode):
                c.set_akko({"sub": int(cmd.value)})
            elif isinstance(cmd, SetColor):
                if cmd.value is None or cmd.value == CYCLE:
                    c.set_akko({"isilti": True})
                else:
                    c.set_akko({"isilti": False, "color": cmd.value})
        else:
            if isinstance(cmd, (SetSpeed, SetBrightness, SetAnim)):
                per = {k: dict(x) for k, x in (v.get("per") or {}).items()}
                item = dict(per.get(key, {}))
                if isinstance(cmd, SetSpeed):
                    item["speed"] = SPEED_LEVELS[_level(cmd.value) - 1]
                elif isinstance(cmd, SetBrightness):
                    item["intensity"] = BRIGHT_LEVELS[_level(cmd.value) - 1]
                else:
                    item["anim"] = cmd.value
                per[key] = item
                c.change({"per": per})
            elif isinstance(cmd, SetColor):
                colors = dict(v.get("colors") or {})
                if cmd.value:
                    colors[key] = cmd.value
                else:
                    colors.pop(key, None)
                c.change({"colors": colors})


# ---------------------------------------------------------------- durum


@dataclass(frozen=True)
class Slider:
    value: int
    lo: int
    hi: int
    text: str
    visible: bool = True


@dataclass(frozen=True)
class InspectorState:
    """Sağ panelin gösterdiği her şey."""
    effect: str
    name: str
    desc: str
    section: str                    # "custom" (uygulamanın efektleri) / "akko" (klavyenin kendi animasyonları)
    speed: Slider
    brightness: Slider
    color_kinds: tuple              # görünen renk seçenekleri: "palette", "cycle", "single"
    color: object                   # None / CYCLE / "#rrggbb"
    color_note: str
    anims: tuple = ()               # ((anahtar, ad), ...)
    anim: str = ""
    subs: tuple = ()                # ((değer, ad), ...)
    sub: int = 0
    cycle_label: str = "Cycle"


# EclypseRGB efektlerinin hız ve parlaklığı AkkoRGB gibi 1..4 kademe. Motorun değerleri: hız çarpanı ve yoğunluk.
# Klavyenin kendi modunu kullanan efektlerde bu kademeler klavyenin 1..4 hız/parlaklığına denk gelir.
SPEED_LEVELS = (0.5, 1.0, 1.75, 2.5)          # 2 = varsayılan (1.0)
BRIGHT_LEVELS = (0.4, 0.6, 0.8, 1.0)          # 4 = varsayılan (1.0)


def _level(v):
    return max(1, min(4, int(v)))


def _nearest(levels, value):
    """Kayıtlı değere (eski sürümlerin serbest değerleri dahil) en yakın kademe (1..4)."""
    return 1 + min(range(4), key=lambda i: abs(levels[i] - float(value)))


def inspector_state(controller):
    v = controller.view()
    key = v["effect"]
    if key == PAINT_KEY:                           # Custom deseni gösteriliyor: ayarı Custom sayfasında
        off = Slider(0, 0, 4, "", visible=False)
        return InspectorState(effect=key, name=EN.effect_name(key), desc="", section="akko",
                              speed=off, brightness=off, color_kinds=(), color=None, color_note="")
    if key in AKKO:
        m, it = AKKO[key], controller.akko_item(key)
        kinds = ("palette", "single") if m["color"] else ()
        color = None if it["isilti"] else it["color"]
        return InspectorState(
            effect=key, name=EN.effect_name(key), desc=EN.effect_desc(key), section="akko",
            speed=Slider(it["speed"], 0, 4, "%d / 4" % it["speed"], visible=m["speed"]),
            brightness=Slider(it["bright"], 0, 4, "%d / 4" % it["bright"]),
            color_kinds=kinds, color=color,
            color_note="Drawn by the keyboard itself; the preview here is a representation.",
            subs=tuple(EN.akko_subs(key)), sub=it.get("sub") or 0)
    cfg = controller.effect_cfg()
    kind = EFFECT_COLORS.get(key, "all")
    kinds = {"all": ("palette", "cycle", "single"), "live": ("cycle", "single"), "none": ()}[kind]
    cur = (v.get("colors") or {}).get(key)
    note = ("Every breath shifts to a new colour." if kind == "live" and cur == CYCLE else
            "The whole keyboard glows and dims in this colour." if kind == "live" else
            "The keyboard cycles the colours itself; the preview cycle is a representation." if cur == CYCLE else
            "Bars are drawn in this single colour." if cur else
            "The keyboard picks its own colours; preview colours are a representation.")
    sp, it_ = _nearest(SPEED_LEVELS, cfg["speed"]), _nearest(BRIGHT_LEVELS, cfg["intensity"])
    anims = tuple((a, EN.ANIMS_EN.get(a, n)) for a, n in (EFFECT_ANIMS.get(key) or []))
    return InspectorState(
        effect=key, name=EN.effect_name(key), desc=EN.effect_desc(key), section="custom",
        speed=Slider(sp, 1, 4, "%d / 4" % sp), brightness=Slider(it_, 1, 4, "%d / 4" % it_),
        color_kinds=kinds, color=cur, color_note=note if kinds else "",
        anims=anims, anim=cfg.get("anim") or (anims[0][0] if anims else ""),
        cycle_label="New colour each breath" if kind == "live" else "Cycle")


@dataclass(frozen=True)
class ShellState:
    """Sol menünün ve üst satırın gösterdiği durum."""
    status: str
    status_text: str
    enabled: bool
    sim: bool
    cpu: object = None              # yüzde ya da None
    ram: object = None
    extra: dict = field(default_factory=dict)


STATUS_EN = {
    "bagli": "Connected",
    "araniyor": "Searching for the keyboard. The cable must be plugged in and Cloud Driver closed.",
    "durduruldu": "Stopped. The keyboard shows its own lighting.",
    "demo": "Demo mode. No keyboard connected.",
    "duraklatildi": "Paused. A preview build has the keyboard right now.",
    "uyku": "Computer is asleep. The keyboard shows its own lighting.",
}
