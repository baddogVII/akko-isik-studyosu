import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from akko_isik.core import layout, protocol, settings as S, updater  # noqa: E402
from akko_isik.core.effects import EFFECTS  # noqa: E402
from akko_isik.core.engine import Controller, Engine  # noqa: E402


def test_layout_matches_verified_columns():
    assert [layout.key_column(c) + 1 for c in (0x20, 0x2E, 0x39)] == [5, 5, 7]   # D, C, boşluk
    for row in layout.ROWS[1:]:
        assert abs(sum(w for _, w, *_ in row) - 16) < 1e-9
    assert all(0 <= k["col"] < 16 for k in layout.KEYS)


def test_packets_match_driver_captures():
    assert bytes(protocol.cmd(0x07, protocol.music_params(), bit8=True)[:9]).hex() == "0714040400b4b4b4c0"
    assert bytes(protocol.cmd(0x07, protocol.music_params((0, 255, 0)), bit8=True)[:9]).hex() == "071404040400ff00d9"
    f = protocol.viz_frame([9] * 16)
    assert f[:8] == [0x0D, 0, 0, 0, 0, 0, 0, 0xF2] and f[8] == 0 and max(f[9:25]) == 6


def test_effects_stay_in_range():
    import math
    import random
    random.seed(3)
    for key, _, _, cls, _ in EFFECTS:
        e, t = cls(), 0.0
        for n in range(300):
            if random.random() < 0.1:
                c = random.randrange(16)
                e.press(c, t)
                e.release(c, t + 0.2)
            raw = e.frame(t, 1 / 30)
            assert len(raw) == 16 and all(math.isfinite(v) for v in raw), key
            t += 1 / 30


def test_keyboard_connect_color_restore():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    assert kb.connect() and fake.ledparam == [20, 4, 4, 0, 180, 180, 180]
    assert kb.set_color((0, 60, 255)) and fake.ledparam == [20, 4, 4, 4, 0, 60, 255]
    kb.release(final=True)
    assert fake.ledparam == [1, 3, 4, 7, 255, 0, 128]
    crashed = protocol.FakeHid(ledparam=[20, 4, 4, 4, 1, 2, 3])
    k2 = protocol.Keyboard(crashed)
    k2.connect()
    k2.release(final=True)
    assert crashed.ledparam == protocol.FALLBACK_PARAMS


def test_settings_clean():
    s = S.clean({"effect": "yok", "speed": 9, "intensity": "x", "idle_min": 0,
                 "colors": {"ates": "#zzzzzz", "dalga": "ABCDEF", "yok": "#ffffff"}})
    assert s["effect"] == "dalga" and s["speed"] == 2.5 and s["intensity"] == 1.0 and s["idle_min"] == 1
    assert s["colors"] == {"dalga": "#abcdef"}


def test_simulation_flow(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({}), idle_fn=lambda: 0)
    c = Controller(e, str(tmp_path / "a.json"))
    e.start()
    time.sleep(0.6)
    c.update({"sim_on": True})
    c.change({"effect": "cylon", "colors": {"cylon": "#00ff00"}})
    time.sleep(0.4)
    assert e.active_effect == "dalga" and e.preview_effect == "cylon" and e.color_hex == "#00ff00"
    assert fake.ledparam[3] == 0                      # klavyeye renk gitmedi
    assert c.sim_differs()
    c.apply_sim()
    time.sleep(0.3)
    assert e.active_effect == "cylon" and fake.ledparam == [20, 4, 4, 4, 0, 255, 0]
    assert json.load(open(tmp_path / "a.json"))["effect"] == "cylon"
    c.shutdown()
    assert fake.ledparam == [1, 3, 4, 7, 255, 0, 128]


def test_version_order():
    order = ["0.0.1a", "0.0.1a2", "0.0.1b", "0.0.1rc1", "0.0.1", "0.0.2a", "0.1.0", "1.0.0"]
    parsed = [updater.parse(v) for v in order]
    assert parsed == sorted(parsed)
    assert updater.is_newer("v0.0.2a", "0.0.1a") and not updater.is_newer("0.0.1a", "0.0.1a")


def test_latest_release_picks_highest_prerelease():
    data = [{"tag_name": "v0.0.1a", "assets": [{"name": "AkkoIsikStudyosu.exe", "browser_download_url": "u1"}]},
            {"tag_name": "v0.0.2a", "assets": [{"name": "AkkoIsikStudyosu.exe", "browser_download_url": "u2"}]},
            {"tag_name": "v0.0.3a", "draft": True, "assets": []},
            {"tag_name": "deneme", "assets": []}]
    rel = updater.latest_release(lambda u: data)
    assert rel["version"] == "0.0.2a" and rel["asset_url"] == "u2"
