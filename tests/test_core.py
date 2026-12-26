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
    s = S.clean({"effect": "yok", "speed": 9, "idle_min": 0, "per": {"dalga": {"speed": 9, "intensity": "x"},
                 "yok": {"speed": 1}}, "colors": {"ates": "#zzzzzz", "dalga": "ABCDEF", "yok": "#ffffff",
                                                 "cylon": "dongu"}})
    assert s["effect"] == "gokkusagi" and s["idle_min"] == 1 and "speed" not in s
    assert s["per"] == {"dalga": {"speed": 2.5, "intensity": 1.0}}
    assert s["colors"] == {"dalga": "#abcdef", "cylon": "dongu"}


def test_old_settings_file_migrates(tmp_path):
    p = tmp_path / "ayarlar.json"
    p.write_text(json.dumps({"effect": "ates", "speed": 1.5, "intensity": 0.8,
                             "colors": {"ates": "#ff4a1c"}}), encoding="utf-8")
    s = S.load(str(p))
    assert s["effect"] == "ates" and s["per"] == {} and s["colors"]["renk_dongusu"] == "dongu"
    assert "gokkusagi" not in s["colors"] and s["schema"] == S.SCHEMA
    # 0.0.2a dosyası: gökkuşağı döngüdeydi -> artık klavyenin kendi renkleri
    p.write_text(json.dumps({"effect": "gokkusagi", "per": {}, "colors": {"gokkusagi": "dongu"}}), encoding="utf-8")
    s = S.load(str(p))
    assert "gokkusagi" not in s["colors"] and s["colors"]["nefes"] == "#18d6e0"


def test_per_effect_speed_and_resets(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    c = Controller(e, str(tmp_path / "a.json"))
    e.start()
    time.sleep(0.6)
    assert e.active_effect == "gokkusagi" and fake.ledparam == [20, 4, 4, 0, 180, 180, 180]   # klavyenin renkleri
    assert all(v == 6 for v in fake.frames[-1])                                                # bütün tuşlar yanık
    c.update({"effect": "renk_dongusu"})
    time.sleep(0.3)
    assert fake.ledparam[:4] == [3, 2, 4, 7] and not fake.live     # klavyenin Neon modu (mod 21 akışı titriyordu)
    c.update({"effect": "dalga"})
    c.change({"per": {"dalga": {"speed": 2.0, "intensity": 0.5}}})
    c.update({"effect": "ates"})
    assert c.effect_cfg("ates") == {"speed": 1.0, "intensity": 1.0}
    assert c.effect_cfg("dalga") == {"speed": 2.0, "intensity": 0.5}
    c.change({"colors": dict(c.settings["colors"], ates="#00ff00")})
    c.reset_effect("ates")
    assert c.settings["colors"]["ates"] == "#ff4a1c"
    c.reset_effect("dalga")
    assert "dalga" not in c.settings["per"]
    c.update({"idle_on": True, "effect": "cylon"})
    c.reset_all()
    assert c.settings == S.defaults()
    time.sleep(0.3)
    assert e.active_effect == "gokkusagi" and fake.ledparam[3] == 0
    c.shutdown()


def test_simulation_flow(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({"effect": "dalga"}), idle_fn=lambda: 0)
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
    data = [{"tag_name": "v0.0.1a", "assets": [{"name": "EclypseRGB.exe", "browser_download_url": "u1"}]},
            {"tag_name": "v0.0.2a", "assets": [{"name": "EclypseRGB.exe", "browser_download_url": "u2"}]},
            {"tag_name": "v0.0.3a", "draft": True, "assets": []},
            {"tag_name": "deneme", "assets": []}]
    rel = updater.latest_release(lambda u: data)
    assert rel["version"] == "0.0.2a" and rel["asset_url"] == "u2"


def test_update_env_is_clean():
    env = updater.clean_env({"PATH": "x", "_PYI_APPLICATION_HOME_DIR": "C:/t/_MEI1", "_PYI_PARENT_PROCESS_LEVEL": "1",
                             "_MEIPASS2": "C:/t/_MEI1", "APPDATA": "y"})
    assert env == {"PATH": "x", "APPDATA": "y", "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def test_preview_releases_are_not_updates():
    data = [{"tag_name": "onizleme", "prerelease": True,
             "assets": [{"name": "EclypseRGB-Onizleme.exe", "browser_download_url": "p"}]},
            {"tag_name": "v0.0.2a1", "assets": [{"name": "EclypseRGB.exe", "browser_download_url": "u"}]}]
    rel = updater.latest_release(lambda u: data)
    assert rel["version"] == "0.0.2a1"


def test_paused_engine_releases_keyboard():
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.5)
    assert e.status == "bagli"
    e.paused = True
    time.sleep(0.3)
    assert e.status == "duraklatildi" and fake.ledparam == [1, 3, 4, 7, 255, 0, 128]
    e.paused = False
    time.sleep(2.5)
    assert e.status == "bagli"
    e.stop()


def test_ambient_effects_ignore_keys():
    import random
    from akko_isik.core.effects import AMBIENT_KEYS, EFFECTS
    for key, _, _, cls, _ in EFFECTS:
        if key not in AMBIENT_KEYS:
            continue
        random.seed(5)
        a, t = cls(), 0.0
        for _ in range(60):
            fa = a.frame(t, 1 / 30)
            t += 1 / 30
        random.seed(5)
        b, t = cls(), 0.0
        for n in range(60):
            if n % 7 == 0:
                b.press(n % 16, t)
                b.release(n % 16, t)
            fb = b.frame(t, 1 / 30)
            t += 1 / 30
        assert fa == fb, key                                  # tuşa basmak hiçbir şeyi değiştirmez


def test_rainbow_lights_all_keys_and_rain_removed(tmp_path):
    from akko_isik.core.effects import EFFECT_KEYS, Gokkusagi
    assert Gokkusagi().frame(1.0, 0) == [6.0] * 16              # varsayılan: bütün tuşlar
    g = Gokkusagi()
    g.cfg = {"anim": "sinus"}
    a, b = g.frame(0.0, 0), g.frame(0.2, 0)
    peak = lambda f: max(range(16), key=lambda i: f[i])
    assert (peak(b) - peak(a)) % 16 in (1, 2, 3, 4)          # sinüs dalgası sağa kayar
    assert S.clean({"per": {"gokkusagi": {"anim": "sinus"}}})["per"]["gokkusagi"]["anim"] == "sinus"
    assert "yagmur" not in EFFECT_KEYS
    assert S.clean({"per": {"gokkusagi": {"anim": "kayan"}}})["per"] == {}
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"schema": 2, "effect": "yagmur", "idle_effect": "yagmur",
                             "colors": {"yagmur": "#59b8ff"}}), encoding="utf-8")
    s = S.load(str(p))
    assert s["effect"] == "gokkusagi" and s["idle_effect"] == "ates" and "yagmur" not in s["colors"]


def test_overcharge_bursts_without_writing_settings(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({"effect": "sarj"}), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.5)
    e.key_event(5, True)                     # basılı tut, bırakma
    time.sleep(3.2)
    assert [c[1] for c in fake.commands if c[0] == 0x07] == [20]     # taşma ayar yazmaz (kalıcı bellek)
    assert fake.live == [] and max(max(f) for f in fake.frames[-40:]) == 6   # şok dalgası çizildi
    e.key_event(5, False)
    e.stop()


def test_settings_writes_are_rate_limited():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    kb.MIN_WRITE_GAP = 1.0
    assert kb.connect()
    for n in range(10):                      # art arda 10 değişiklik
        kb.set_params([1, 2, 4, 7, n, 0, 0])
        time.sleep(0.03)
    assert kb.writes == 1                    # bağlanma yazması; diğerleri bekliyor
    time.sleep(1.0)
    kb.set_params([1, 2, 4, 7, 9, 0, 0])
    assert kb.writes == 2 and fake.ledparam[4] == 9           # yalnızca son değer yazıldı


def test_breathing_rises_and_falls():
    from akko_isik.core.effects import Nefes
    n = Nefes()
    lo, hi = n.live(0.0, (0, 200, 100)), n.live(2.0, (0, 200, 100))
    assert max(lo) < 10 and hi[1] > 190                       # bütün klavye kararıp aydınlanır
    assert n.live(2.0, None) != n.live(6.0, None)             # renk seçilmemişse her nefeste başka renk


def test_akko_params_from_captures():
    from akko_isik.core.akko_modes import AKKO_KEYS, item, params
    # Cloud Driver kayıtları: Sabit Akış geri dön, Işıltı kapalı, kırmızı -> 07 07 02 04 18 ff 00 00
    s = S.clean({"akko": {"akko_7": {"speed": 2, "bright": 4, "isilti": False, "color": "#ff0000", "sub": 1}}})
    assert params("akko_7", item(s, "akko_7")) == [7, 2, 4, 0x18, 255, 0, 0]
    # Dalga yukarı, Işıltı açık -> seçenek 0x37; hız ekranda 4 = klavyeye 0
    s = S.clean({"akko": {"akko_4": {"speed": 4, "isilti": True, "sub": 3}}})
    assert params("akko_4", item(s, "akko_4"))[:4] == [4, 0, 4, 0x37]
    assert item(S.defaults(), "akko_4")["sub"] == 2                   # geçersiz/eksik alt mod -> ilk alt mod
    assert params("akko_3", item(S.defaults(), "akko_3"))[3] == 0x07   # Neon: hep Işıltı
    assert len(AKKO_KEYS) == 20 and "akko_13" not in AKKO_KEYS and "akko_20" not in AKKO_KEYS
    bad = S.clean({"effect": "akko_99", "akko": {"akko_99": {}, "akko_1": {"bright": 9, "color": "x"}}})
    assert bad["effect"] == "gokkusagi" and list(bad["akko"]) == ["akko_1"] and bad["akko"]["akko_1"]["bright"] == 4


def test_akko_mode_drawn_by_keyboard_and_restored(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({"effect": "akko_11"}), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.6)
    assert fake.ledparam == [11, 2, 4, 0x07, 255, 42, 42] and fake.frames == [] and e.status == "bagli"
    c = Controller(e, str(tmp_path / "a.json"))
    c.set_akko({"sub": 1, "speed": 0})
    time.sleep(0.2)
    assert fake.ledparam[:4] == [11, 4, 4, 0x17]
    e.stop()
    assert fake.ledparam == [1, 3, 4, 0x07, 255, 0, 128]                # kapanınca eski ayar, belleğe kayıt yok


def test_fast_color_experiment():
    from akko_isik.core.engine import fast_test_color
    assert fast_test_color(1) == (255, 0, 0) and fast_test_color(5) == (0, 0, 255) and fast_test_color(25) is None
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    e.start_experiment("hizli")
    time.sleep(0.5)
    assert fake.ledparam[0] == 21 and fake.live[-1] == (255, 0, 0)
    pkt = [c for c in fake.commands if c[0] == 0x0E][-1]
    assert pkt[:5] == [0x0E, 255, 0, 0, 0xFF] and pkt[7] == (0xFF - sum(pkt[:7])) & 0xFF
    e.stop_experiment()
    time.sleep(0.3)
    assert fake.ledparam == [20, 4, 4, 0, 180, 180, 180]
    e.stop()


def test_akko_preview_and_live_breathing(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({"effect": "akko_7"}), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    assert e.pixels is not None and len(e.pixels) == len(__import__("akko_isik.core.layout", fromlist=["KEYS"]).KEYS)
    c = Controller(e, str(tmp_path / "a.json"))
    c.update({"effect": "nefes"})
    time.sleep(0.6)
    n = len(fake.live)
    assert e.pixels is not None and fake.ledparam == [2, 2, 4, 0x08, 0x18, 0xD6, 0xE0]   # klavyenin Breath modu
    time.sleep(0.3)
    assert len(fake.live) == n                                     # 0x0E akışı yok
    e.stop()


def test_kesisme_experiment():
    from akko_isik.core.engine import kesisme_bands, kesisme_pixels
    assert kesisme_bands(1) == [6, 0] * 6 and kesisme_bands(30) is None
    lit = sum(1 for p in kesisme_pixels([6, 6] * 6) if max(p) > 0)
    assert lit > 40                                           # 6 satır x en fazla 10 tuş
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    e.start_experiment("kesisme")
    time.sleep(0.4)
    assert fake.ledparam == [20, 4, 4, 0x24, 0, 255, 0] and fake.bands[-1] == [6, 0] * 6
    assert e.pixels is not None
    e.stop_experiment()
    time.sleep(0.3)
    assert fake.ledparam == [20, 4, 4, 0, 180, 180, 180]
    e.stop()


def test_dalga_direction_experiment():
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.3)
    e.start_experiment("dalga")
    time.sleep(0.3)
    assert fake.ledparam[:4] == [4, 2, 4, 0x07] and "sub-mode 0" in e.experiment_text
    e.experiment["t0"] -= 13                    # 3. adıma atla
    time.sleep(0.2)
    assert fake.ledparam[3] == 0x27
    e.stop_experiment()
    time.sleep(0.3)
    assert fake.ledparam[0] == 20
    e.stop()


def test_rainbow_horizontal_flow_uses_keyboard_wave(tmp_path):
    fake = protocol.FakeHid()
    e = Engine(fake, S.clean({"effect": "gokkusagi", "per": {"gokkusagi": {"anim": "yatay_sol"}}}), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    assert fake.ledparam[:4] == [4, 2, 4, 0x17] and fake.frames == [] and e.pixels is not None
    c = Controller(e, str(tmp_path / "a.json"))
    c.update({"colors": {"gokkusagi": "#00ff00"}, "per": {"gokkusagi": {"anim": "yatay_sag", "speed": 2.5}}})
    time.sleep(0.3)
    assert fake.ledparam == [4, 0, 4, 0x08, 0, 255, 0]
    e.stop()


def test_keyboard_memory_writes_only_when_needed():
    """Klavyede zaten istenen ayar varsa bağlanırken, eski ayar zaten oradaysa bırakırken belleğe yazılmaz."""
    fake = protocol.FakeHid(ledparam=protocol.music_params(None))      # önceki oturumdan kalmış: bizim mod
    kb = protocol.Keyboard(fake)
    assert kb.connect() and kb.writes == 0
    kb.release()
    assert fake.ledparam == protocol.FALLBACK_PARAMS and kb.writes == 1
    w = kb.writes
    assert kb.connect()
    kb.set_params(protocol.FALLBACK_PARAMS)    # klavyede istenen ayar zaten eski ayar
    time.sleep(0.1)
    kb.set_params(protocol.FALLBACK_PARAMS)
    kb.release(final=True)
    assert kb.writes == w + 1                  # yalnızca bağlanma yazması; bırakırken yazma yok


def test_release_waits_write_gap():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    kb.MIN_WRITE_GAP = 0.5
    assert kb.connect()
    t0 = time.monotonic()
    kb.release()
    assert time.monotonic() - t0 >= 0.25 and fake.ledparam == [1, 3, 4, 7, 255, 0, 128]
    t0 = time.monotonic()
    assert kb.connect()                        # az önce yazıldı: bağlanma beklemez, yazma sonra gider
    assert time.monotonic() - t0 < 0.3 and fake.ledparam == [1, 3, 4, 7, 255, 0, 128]
    time.sleep(0.5)
    kb.set_params(kb.params)
    assert fake.ledparam == protocol.music_params(None)
    kb.release(final=True)


def test_idle_checked_once_per_second():
    calls = []
    e = Engine(None, S.clean({"idle_on": True}), idle_fn=lambda: calls.append(1) or 0, demo=True)
    for n in range(30):
        e._idle(100.0 + n / 30)
    assert len(calls) == 1
    e._idle(101.1)
    assert len(calls) == 2


class _Resp:
    def __init__(self, data, length=None):
        import io
        self._b = io.BytesIO(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def read(self, n=-1):
        return self._b.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_update_download_checks(tmp_path, monkeypatch):
    import hashlib
    import pytest
    monkeypatch.setattr(updater.tempfile, "gettempdir", lambda: str(tmp_path))
    exe = b"x" * 1_200_000
    good = hashlib.sha256(exe).hexdigest()
    base = "https://github.com/%s/releases/download/v0.0.5a/" % updater.REPO
    E, H = base + "EclypseRGB.exe", base + "EclypseRGB.exe.sha256"

    def opener(files):
        return lambda req, timeout=0: files[req.full_url]

    path = updater.download(E, sha256_url=H,
                            opener=opener({E: _Resp(exe), H: _Resp((good + "  a.exe\n").encode())}))
    assert open(path, "rb").read() == exe
    folder = os.path.dirname(path)
    assert os.path.basename(folder).startswith(updater.TMP_PREFIX) and os.path.dirname(folder) == str(tmp_path)
    with pytest.raises(OSError, match="bozuk"):
        updater.download(E, sha256_url=H, opener=opener({E: _Resp(exe), H: _Resp(("0" * 64).encode())}))
    with pytest.raises(OSError, match="yarıda"):
        updater.download(E, opener=opener({E: _Resp(exe, length=2_000_000)}))
    # başarısız indirmeler ve önceki indirmenin klasörü geride kalmaz
    assert [n for n in os.listdir(tmp_path) if n.startswith(updater.TMP_PREFIX)] == []
    assert updater.parse_sum(b"zz") is None
    data = [{"tag_name": "v0.0.5a", "assets": [{"name": "EclypseRGB.exe", "browser_download_url": "e"},
                                               {"name": "EclypseRGB.exe.sha256", "browser_download_url": "s"}]}]
    assert updater.latest_release(lambda u: data)["sha256_url"] == "s"


def test_update_only_from_this_repo(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(updater.tempfile, "gettempdir", lambda: str(tmp_path))
    good = "https://github.com/%s/releases/download/v1/EclypseRGB.exe" % updater.REPO
    for bad in ["http://github.com/%s/releases/download/v1/a.exe" % updater.REPO,
                "https://github.com/baskasi/akko-isik-studyosu/releases/download/v1/a.exe",
                "https://github.com.kotu.example/%s/releases/download/v1/a.exe" % updater.REPO,
                "https://kotu.example/a.exe", "", None]:
        assert not updater.allowed_url(bad)
        with pytest.raises(OSError, match="güvenilir"):
            updater.download(bad, opener=lambda *a, **k: pytest.fail("indirmeye başlamamalı"))
    assert updater.allowed_url(good)
    assert updater.allowed_url("https://github.com/%s/releases/download/v1/EclypseRGB.exe" % updater.REPOS[1])
    with pytest.raises(OSError, match="güvenilir"):
        updater.download(good, sha256_url="https://kotu.example/s", opener=lambda *a, **k: pytest.fail("x"))
    assert os.listdir(tmp_path) == []
    # yönlendirmeler: yalnızca HTTPS ve GitHub
    assert updater._allowed_redirect("https://release-assets.githubusercontent.com/x")
    assert updater._allowed_redirect("https://objects.githubusercontent.com/x")
    assert not updater._allowed_redirect("http://objects.githubusercontent.com/x")
    assert not updater._allowed_redirect("https://githubusercontent.com.kotu.example/x")
    assert not updater._allowed_redirect("https://kotu.example/x")
    import urllib.request
    req = urllib.request.Request(good)
    with pytest.raises(OSError, match="yönlendirildi"):
        updater._SafeRedirect().redirect_request(req, None, 302, "Found", {}, "https://kotu.example/a.exe")
    assert updater._SafeRedirect().redirect_request(req, None, 302, "Found", {},
                                                     "https://release-assets.githubusercontent.com/a") is not None


def test_update_script(tmp_path, monkeypatch):
    monkeypatch.setattr(updater.tempfile, "gettempdir", lambda: str(tmp_path))
    folder = tmp_path / (updater.TMP_PREFIX + "abc")
    folder.mkdir()
    new_exe = folder / "EclypseRGB.exe"
    bat = updater.update_script(str(new_exe), r"C:\Uygulama %USERNAME%\Akko.exe", [11, 22])
    assert os.path.dirname(bat) == str(folder)
    text = open(bat, encoding="utf-8").read()
    assert "%%USERNAME%%" in text and "%USERNAME%" not in text.replace("%%USERNAME%%", "")
    assert 'PID eq 11' in text and 'PID eq 22' in text
    assert text.rstrip().endswith('rmdir /s /q "%s"' % folder)
    # beklenmeyen bir klasörde yalnızca betiğin kendisi silinir
    other = tmp_path / "baska"
    other.mkdir()
    text = open(updater.update_script(str(other / "a.exe"), r"C:\a.exe", [1]), encoding="utf-8").read()
    assert "rmdir" not in text and text.rstrip().endswith('del "%~f0"')


def test_tests_leave_no_files_behind():
    root = os.path.join(os.path.dirname(__file__), "..")
    assert not os.path.exists(os.path.join(root, "unused.json"))


def test_matrix_rain_falls_from_top():
    import random
    from akko_isik.core.effects import Matrix
    random.seed(1)
    m, t = Matrix(), 0.0
    seen_full, falling = False, False
    prev = None
    for _ in range(120):
        f = m.frame(t, 1 / 30)
        assert len(f) == 16 and all(0 <= v <= 6 for v in f)
        assert not any(f[i] > 0 and f[i + 1] > 0 for i in range(15))    # yan yana iki sütun yanmaz
        seen_full |= max(f) == 6
        if prev is not None:
            falling |= any(0 < f[i] < prev[i] for i in range(16))       # üst uç aşağı iniyor
        prev, t = f, t + 1 / 30
    assert seen_full and falling
    assert S.defaults()["colors"]["matrix"] == "#00ff41"


def test_schema2_file_gets_matrix_color_only(tmp_path):
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"schema": 2, "effect": "ates", "colors": {"ates": "#ff4a1c"}}), encoding="utf-8")
    s = S.load(str(p))
    assert s["colors"] == {"ates": "#ff4a1c", "matrix": "#00ff41", "kum_saati": "#ffb03a"}
    assert s["schema"] == 4                                                     # nefes geri eklenmez


def test_renk2_and_ayri_experiments():
    from akko_isik.core.engine import ayri_bands, renk2_cols
    assert renk2_cols(1)[:7] == [1, 2, 3, 4, 5, 6, 1] and renk2_cols(25) is None
    assert ayri_bands(7) == [0, 6] * 6 and ayri_bands(30) is None
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    e.start_experiment("renk2")
    time.sleep(1.2)
    assert fake.ledparam == [20, 4, 4, 0x02, 180, 180, 180] and fake.frames[-1][:6] == [1, 2, 3, 4, 5, 6]
    e.stop_experiment()
    time.sleep(1.2)
    e.start_experiment("ayri")
    time.sleep(1.2)
    assert fake.ledparam == [20, 4, 4, 0x14, 0, 255, 0] and fake.bands[-1] == [6, 0] * 6
    e.stop_experiment()
    time.sleep(1.2)
    assert fake.ledparam == [20, 4, 4, 0, 180, 180, 180]
    e.stop()


def test_reports_spaced_by_min_gap():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    kb.MIN_SEND_GAP = 0.05
    assert kb.connect()
    t0 = time.monotonic()
    kb.show([3] * 16)
    kb.show([4] * 16)
    kb.show([5] * 16)
    assert time.monotonic() - t0 >= 0.09                 # üç paket, aralarında en az iki bekleme
    kb.release(final=True)


def test_sleep_restores_and_resume_reconnects():
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.5)
    assert e.status == "bagli" and fake.ledparam[0] == 20
    e.suspend()
    assert e.status == "uyku" and fake.ledparam == [1, 3, 4, 7, 255, 0, 128]     # uykuya eski ışıkla gir
    e.resume()
    time.sleep(2.6)
    assert e.status == "bagli" and fake.ledparam[0] == 20 and max(fake.frames[-1]) == 6   # tam kare yeniden
    e.stop()


def test_mode_lock_never_writes_invalid_mode():
    for bad in ([0, 2, 4, 7, 0, 0, 0], [25, 2, 4, 7, 0, 0, 0], [66, 2, 4, 7, 0, 0, 0]):
        assert not protocol.valid_mode(bad)
    assert protocol.valid_mode([1, 0, 0, 0, 0, 0, 0]) and protocol.valid_mode([24, 0, 0, 0, 0, 0, 0])
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    assert kb.connect()
    time.sleep(0.1)
    kb.set_params([25, 2, 4, 7, 0, 0, 0])
    time.sleep(0.1)
    kb.set_params([25, 2, 4, 7, 0, 0, 0])
    assert all(c[1] != 25 for c in fake.commands if c[0] == 0x07) and kb.params[0] == 20
    kb.release(final=True)
    # klavye eski mod 25 denemesinden karanlık kalmışsa çıkışta fabrika efektine dönülür
    dark = protocol.FakeHid(ledparam=[25, 2, 4, 7, 0, 0, 0])
    k2 = protocol.Keyboard(dark)
    assert k2.connect()
    k2.release(final=True)
    assert dark.ledparam == protocol.FALLBACK_PARAMS


def test_side_light_experiment_restores_old_setting():
    assert not protocol.valid_sled([6, 0, 0, 7, 0, 0, 0]) and not protocol.valid_sled([1, 5, 0, 7, 0, 0, 0])
    fake = protocol.FakeHid()
    fake.sledparam = [2, 1, 3, 0x08, 10, 20, 30]           # kullanıcının ayarı: Nefes, tek renk
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    e.start()
    time.sleep(0.4)
    main = list(fake.ledparam)
    e.start_experiment("yan")
    time.sleep(0.6)
    assert fake.sledparam == [1, 2, 4, 0x08, 0, 0, 255] and "Breathing" in e.experiment_text
    assert fake.ledparam == main                              # ana ışık değişmedi
    e.experiment["t_show"] -= 20                              # süreyi atla
    time.sleep(0.4)
    assert fake.sledparam == [2, 1, 3, 0x08, 10, 20, 30] and e.experiment is None
    assert sum(1 for c in fake.commands if c[0] == 0x08) == 2                     # toplam 2 yazma
    # erken durdurma da geri yükler
    e.start_experiment("yan")
    time.sleep(0.6)
    e.stop_experiment()
    time.sleep(0.4)
    assert fake.sledparam == [2, 1, 3, 0x08, 10, 20, 30]
    e.stop()


def test_side_light_never_writes_invalid():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    assert kb.connect()
    assert not kb.write_sled([9, 0, 0, 7, 0, 0, 0])
    assert all(c[0] != 0x08 for c in fake.commands)
    kb.release(final=True)


def test_side_light_settings_read_and_single_write(tmp_path):
    fake = protocol.FakeHid()
    fake.sledparam = [4, 3, 4, 0x07, 255, 255, 255]
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    c = Controller(e, str(tmp_path / "a.json"))
    e.start()
    time.sleep(0.5)
    assert e.sled == [4, 3, 4, 0x07, 255, 255, 255]                  # bağlanınca okundu, yazma yok
    assert all(cmd[0] != 0x08 for cmd in fake.commands)
    e.kb.MIN_WRITE_GAP = 0.3
    for b in range(5):                                                # kullanıcı hızlıca birkaç kez değiştiriyor
        c.set_sled([2, 1, b, 0x08, 255, 0, 0])
        time.sleep(0.02)
    c.set_sled([9, 0, 0, 7, 0, 0, 0])                                  # geçersiz: yok sayılır
    time.sleep(0.6)
    assert fake.sledparam == [2, 1, 4, 0x08, 255, 0, 0] and e.sled == fake.sledparam
    n = sum(1 for cmd in fake.commands if cmd[0] == 0x08)
    assert n <= 2                                                      # ara değerler birleşir; en fazla aralıkta bir
    c.set_sled([2, 1, 4, 0x08, 255, 0, 0])                             # aynı ayar: yazma yok
    time.sleep(0.3)
    assert sum(1 for cmd in fake.commands if cmd[0] == 0x08) == n
    e.stop()
    assert fake.sledparam == [2, 1, 4, 0x08, 255, 0, 0]               # kapanınca da kalır (kalıcı ayar)


def test_light_trail_is_reactive():
    from akko_isik.core.akko_modes import AKKO, AKKO_KEYS
    assert "akko_19" in AKKO_KEYS and AKKO["akko_19"]["group"] == "tepki"


def test_flowers_have_direction_sub_modes():
    from akko_isik.core.akko_modes import params, item
    s = S.defaults()
    s["akko"]["akko_12"] = {"sub": 1, "isilti": False, "color": "#ff0000"}
    assert params("akko_12", item(s, "akko_12")) == [12, 2, 4, 0x18, 255, 0, 0]   # sola doğru, tek renk
    assert item(S.defaults(), "akko_12")["sub"] == 0                               # varsayılan: sağa doğru


def test_hourglass_moves_sand_and_turns():
    from akko_isik.core.effects import KumSaati
    k = KumSaati()
    start = k.frame(0.0, 0.03)
    assert start == [6.0] * 8 + [0.0] * 8                       # sol dolu, sağ boş
    mid = k.frame(3.0, 0.03)
    assert 0 < sum(mid[8:]) < 48 and sum(mid[:8]) + sum(mid[8:]) in (47.0, 48.0, 49.0)
    assert mid[8] >= mid[15] and mid[7] <= mid[0]                # yığın ortada, çukur ortada
    assert k.frame(6.5, 0.03) == [0.0] * 8 + [6.0] * 8           # doldu, bekliyor
    assert k.frame(6.8 + 3.0, 0.03)[:8] != [0.0] * 8             # tersine akıyor



def test_ui_command_queue_coalesces_and_applies(tmp_path):
    from akko_isik.ui import state as UI
    from akko_isik.core.engine import Controller
    e = Engine(protocol.FakeHid(), S.defaults(), demo=True)
    c = Controller(e, str(tmp_path / "s.json"))
    q = UI.CommandQueue(c)
    q.push(UI.SelectEffect("ates"))
    for v in (1, 4, 3):                                 # sürgü sürüklenirken yalnızca son değer gider
        q.push(UI.SetSpeed(v))
    q.push(UI.SetColor("#f5b700"))
    assert len(q) == 3 and q.flush() == 3
    st = UI.inspector_state(c)
    assert st.effect == "ates" and st.name == "Fire" and st.speed.value == 3 and st.speed.text == "3 / 4" and st.color == "#f5b700"
    q.push(UI.SelectEffect("akko_4"))
    q.push(UI.SetSubMode(3))
    q.push(UI.SetColor(None))
    q.flush()
    st = UI.inspector_state(c)
    assert st.section == "akko" and st.sub == 3 and st.color is None and st.speed.hi == 4
    assert dict(st.subs)[3] == "Up"


def test_theme_qss_uses_design_tokens():
    from akko_isik.ui import theme, tokens
    qss = theme.load_qss()
    assert tokens.ACCENT_PRIMARY in qss and tokens.BG_CANVAS in qss and "@bg_" not in qss and "@accent" not in qss


def test_every_effect_has_english_name():
    from akko_isik.ui import strings_en as EN
    from akko_isik.core.akko_modes import AKKO
    for k in EN.ALL_KEYS:
        assert EN.effect_name(k) != k and EN.effect_desc(k)
        if k in AKKO:
            assert len(EN.akko_subs(k)) == len(AKKO[k]["subs"])


def test_layout_json_matrix_slots():
    from akko_isik.core import layout as L
    k = {x["label"]: x for x in L.KEYS}
    assert k["W"]["slot"] == 14 and k["#"]["slot"] == 81 and k["→"]["slot"] == 89    # analiz: W ve # klavyede
    assert len({x["slot"] for x in L.KEYS}) == len(L.KEYS) and max(x["slot"] for x in L.KEYS) < L.SLOTS
    assert k["↵"]["shape"] == "iso_enter" and k["↵"]["matrix"] == (2, 13)


def test_paint_pages_format():
    from akko_isik.core import paint as P
    pat = P.clean({"14": "#ff0000", "89": "#0000ff", "999": "#ffffff", "15": "#000000", "x": "#fff"})
    assert pat == {"14": "#ff0000", "89": "#0000ff"}                # geçersiz yuva ve siyah atılır
    pages = P.pages(pat)
    assert len(pages) == 7 and all(len(b) == 64 for b in pages)
    for n, b in enumerate(pages):
        assert b[:7] == [0x0C, 0x00, 0x80, 0x01, n, 0x00, 0x00] and b[7] == (0xFF - sum(b[:7])) & 0xFF
    data = sum((b[8:] for b in pages), [])
    assert data[14 * 3:14 * 3 + 3] == [255, 0, 0] and data[89 * 3:89 * 3 + 3] == [0, 0, 255]
    assert sum(data) == 255 * 2 and pages[6][8 + 48:] == [0] * 8


def test_paint_apply_uploads_once_after_mode13(tmp_path, monkeypatch):
    from akko_isik.core import paint as P
    monkeypatch.setattr(protocol.Keyboard, "MIN_WRITE_GAP", 0.0)
    monkeypatch.setattr(P, "SETTLE", 0.05)
    monkeypatch.setattr(P, "PAGE_GAP", 0.0)
    fake = protocol.FakeHid()
    e = Engine(fake, S.defaults(), idle_fn=lambda: 0)
    c = Controller(e, str(tmp_path / "s.json"))
    c.update({"paint": {"14": "#ff8800"}})
    e.start()
    try:
        c.apply_paint()
        t0 = time.monotonic()
        while e.paint_state != "applied" and time.monotonic() - t0 < 5:
            time.sleep(0.05)
        assert e.paint_state == "applied" and len(fake.userpic) == 7
        assert fake.ledparam[:4] == [13, 2, 4, 0]                     # klavye deseni mod 13 ile gösterir
        c.apply_paint()                                              # aynı desen: yeniden yüklenmez
        time.sleep(0.4)
        assert len(fake.userpic) == 7 and e.paint_state == "applied"
        c.sync_paint()
        assert c.settings["paint_applied"] == {"14": "#ff8800"}
    finally:
        e.stop()
    assert fake.ledparam[:4] == [13, 2, 4, 0]                         # çıkışta eski ayara dönülmez: desen kalır


def test_never_send_guard():
    fake = protocol.FakeHid()
    kb = protocol.Keyboard(fake)
    assert kb.connect()
    n = len(fake.commands)
    for op in (0x02, 0x05, 0x13, 0x7F, 0x0A):
        assert not kb._send(protocol.cmd(op))
    assert len(fake.commands) == n
    kb.release(final=True)


def test_profiles_save_load_delete(tmp_path):
    e = Engine(protocol.FakeHid(), S.defaults(), demo=True)
    p = str(tmp_path / "s.json")
    c = Controller(e, p)
    assert c.profile_names() == ["Default"] and not c.profile_dirty()
    c.update({"effect": "ates", "colors": dict(c.settings["colors"], ates="#123456")})
    assert c.profile_dirty()                                     # kaydedilmemiş değişiklik işareti
    assert c.profile_new("  Oyun   gecesi ") and c.settings["profile"] == "Oyun gecesi" and not c.profile_dirty()
    assert not c.profile_new("Oyun gecesi") and not c.profile_new("   ")
    assert c.profile_load("Default") and c.settings["effect"] == "gokkusagi"
    assert c.profile_load("Oyun gecesi") and c.settings["colors"]["ates"] == "#123456"
    c.update({"paint": {"14": "#ff0000"}, "effect": "boyama"})
    c.profile_save()
    assert not c.profile_dirty()
    s2 = S.load(p)                                               # dosyadan geri okununca aynı
    assert s2["profile"] == "Oyun gecesi" and s2["profiles"]["Oyun gecesi"]["paint"] == {"14": "#ff0000"}
    c.profile_load("Default")
    c.profile_load("Oyun gecesi")
    assert e.paint_request == {"14": "#ff0000"}                  # desenli profil: Apply kurallarıyla gönderilir
    assert c.profile_rename("Oyun gecesi", "Oyun") and c.settings["profile"] == "Oyun"
    assert c.profile_delete("Oyun") and c.profile_names() == ["Default"] and c.settings["profile"] == "Default"
    assert not c.profile_delete("Default")                       # son profil silinmez
    c.reset_all()
    assert c.profile_names() == ["Default"]


def test_old_settings_become_default_profile(tmp_path):
    p = tmp_path / "ayarlar.json"
    p.write_text(json.dumps({"schema": 4, "effect": "ates"}), encoding="utf-8")
    s = S.load(str(p))
    assert s["profile"] == "Default" and s["profiles"]["Default"]["effect"] == "ates"


def test_custom_effect_levels_match_keyboard(tmp_path):
    from akko_isik.ui import state as UI
    e = Engine(protocol.FakeHid(), S.defaults(), demo=True)
    c = Controller(e, str(tmp_path / "s.json"))
    q = UI.CommandQueue(c)
    q.push(UI.SelectEffect("nefes"))
    q.flush()
    st = UI.inspector_state(c)
    assert (st.speed.value, st.brightness.value) == (2, 4)               # varsayılanlar
    for lv in (1, 2, 3, 4):                                              # kademe = klavyenin hızı/parlaklığı
        q.push(UI.SetSpeed(lv))
        q.push(UI.SetBrightness(lv))
        q.flush()
        _, _, _, params, _, _ = e._compute(e.kb_lane, e.kb_akko, c.settings, "nefes", 0.03, [], 0.0)
        assert params[0] == 2 and params[1] == 4 - lv and params[2] == lv
    c.update({"per": {"ates": {"speed": 1.3, "intensity": 0.75}}})        # eski serbest değer: en yakın kademe
    q.push(UI.SelectEffect("ates"))
    q.flush()
    st = UI.inspector_state(c)
    assert (st.speed.value, st.brightness.value) == (2, 3)


def test_audio_analyzer_bands_and_beat():
    from akko_isik.core import audio as A
    e = A.band_edges(48000, 1024)
    assert len(e) == 17 and all(b > a for a, b in zip(e, e[1:])) and e[-1] <= 512
    an = A.Analyzer()
    quiet = [0.01] * 513
    for i in range(20):
        assert not an.feed(quiet, 48000, 1024, i * 0.02)
    loud = list(quiet)
    loud[2] = 5.0                                     # ~94 Hz: bas vuruşu
    assert an.feed(loud, 48000, 1024, 1.0)
    assert max(an.levels[:3]) > 0.9 and max(an.levels[8:]) < 0.3
    assert not an.feed(loud, 48000, 1024, 1.05)       # vuruşlar arası en az 0.18 sn


def test_music_effect_idle_and_level_meter(tmp_path, monkeypatch):
    from akko_isik.core import audio as A
    from akko_isik.core.effects import Muzik
    monkeypatch.setattr(A.METER, "want", lambda: None)
    m = Muzik()
    m.cfg = {"anim": "ekolayzir"}
    h = m.frame(0.5, 0.03)
    assert len(h) == 16 and 0 < max(h) <= 1.7         # ses yok: hafif bekleme dalgası
    monkeypatch.setattr(A.METER, "last_signal", __import__("time").monotonic())
    monkeypatch.setattr(A.METER, "levels", [1.0] * 8 + [0.0] * 8)
    h = m.frame(0.6, 0.03)
    assert h[0] == 6 and h[15] < 1
    m.cfg = {"anim": "seviye"}
    m.frame(0.7, 0.03)
    b = m.bands()
    assert len(b) == 12 and b[10:] == [6, 6] and b[0] == 0   # alt satır bas (dolu), üst satır tiz (boş)
    e = Engine(protocol.FakeHid(), S.clean({"effect": "muzik", "per": {"muzik": {"anim": "seviye"}}}), demo=True)
    *_, params, live, bands = e._compute(e.kb_lane, e.kb_akko, e.settings, "muzik", 0.03, [], 0.0)
    assert params[0] == 20 and params[3] >> 4 == 2 and len(bands) == 12


def test_update_finds_new_or_legacy_asset_name():
    def rel(names):
        return [{"tag_name": "v9.0.0", "assets": [{"name": n, "browser_download_url": "u:" + n} for n in names]}]
    r = updater.latest_release(lambda u: rel(["AkkoIsikStudyosu.exe", "AkkoIsikStudyosu.exe.sha256"]))
    assert r["asset_url"] == "u:AkkoIsikStudyosu.exe" and r["sha256_url"] == "u:AkkoIsikStudyosu.exe.sha256"
    r = updater.latest_release(lambda u: rel(["AkkoIsikStudyosu.exe", "EclypseRGB.exe", "EclypseRGB.exe.sha256",
                                              "AkkoIsikStudyosu.exe.sha256"]))
    assert r["asset_url"] == "u:EclypseRGB.exe" and r["sha256_url"] == "u:EclypseRGB.exe.sha256"


def test_ci_publishes_both_exe_names():
    import akko_isik
    if updater.parse(akko_isik.__version__) >= updater.parse("0.0.9a"):
        return                                         # eski ad desteği 0.0.8'de biter
    y = open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "derle.yml"), encoding="utf-8").read()
    for n in ("EclypseRGB.exe", "EclypseRGB.exe.sha256", "AkkoIsikStudyosu.exe", "AkkoIsikStudyosu.exe.sha256"):
        assert "dist/" + n in y


def test_settings_copied_from_legacy_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    legacy = tmp_path / S.APP_NAME.replace("EclypseRGB", "AkkoIsikStudyosu")   # önizlemede ikisi de -Onizleme
    legacy.mkdir()
    (legacy / "ayarlar.json").write_text('{"effect": "ates"}', encoding="utf-8")
    d = S.app_dir()
    assert os.path.basename(d) == S.APP_NAME and S.APP_NAME.startswith("EclypseRGB")
    assert '"ates"' in open(os.path.join(d, "ayarlar.json"), encoding="utf-8").read()
    assert (legacy / "ayarlar.json").exists()      # eski klasör silinmez


def test_device_ids_read_on_connect():
    hid = protocol.FakeHid()
    kb = protocol.Keyboard(hid)
    assert kb.connect()
    assert kb.info["device_id"] == 1165 and (kb.info["vid"], kb.info["pid"]) == (0x3151, 0x4015)
    assert 0x8F in [c[0] for c in hid.commands]
    assert not any(c[0] in protocol.NEVER_SEND for c in hid.commands)


def test_legacy_support_ends_after_0_0_8():
    """Eski sürüm (Akko Işık Stüdyosu adı) desteği 0.0.8'de biter; 0.0.9 ve sonrasında geçiş kodu kaldırılmalı."""
    import akko_isik
    if updater.parse(akko_isik.__version__) < updater.parse("0.0.9a"):
        return
    root = os.path.join(os.path.dirname(__file__), "..")
    assert not hasattr(akko_isik, "LEGACY_APP_NAME") and not hasattr(updater, "LEGACY_ASSET")
    assert "AkkoIsikStudyosu" not in open(os.path.join(root, ".github", "workflows", "derle.yml"), encoding="utf-8").read()
