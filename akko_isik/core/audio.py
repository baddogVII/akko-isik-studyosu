"""Ses dinleyici: bilgisayarın çaldığı sesi (Windows ses çıkışının kopyası, WASAPI loopback) dinler ve
16 frekans bandının seviyesini (0..1) ve bas vuruşlarını çıkarır. Müzik efektleri bunu okur.

- Hoparlör, USB kulaklık, Bluetooth kulaklık, HDMI: Windows'ta ses çıkışı olarak görünen her cihaz dinlenebilir.
  "default" = Windows'ta o an seçili çıkış; cihaz değişince (kulaklık takılınca) kendiliğinden ona geçer.
- Sesi duymayı engellemez, yalnızca kopyasını okur. Kendi iş parçacığında çalışır (arayüz ve motor beklemez).
- Yalnızca bir müzik efekti çalışırken açılır (want()); 2 sn istenmezse akışı kapatır.
- pyaudiowpatch / numpy yoksa (Windows dışı, testler) sessiz kalır; efekt bekleme animasyonu çizer.
"""
import logging
import math
import threading
import time

log = logging.getLogger("akko")

BANDS = 16
DEFAULT = "default"
F_LO, F_HI = 40.0, 16000.0
BASS_HI = 150.0


def band_edges(rate, n_fft, bands=BANDS, lo=F_LO, hi=F_HI):
    """Logaritmik aralıklı bant sınırları (FFT kutusu indisleri); her bant en az bir kutu."""
    hi = min(hi, rate / 2 * 0.95)
    edges = [lo * (hi / lo) ** (i / bands) for i in range(bands + 1)]
    idx = [max(1, int(round(f * n_fft / rate))) for f in edges]
    for i in range(1, len(idx)):
        idx[i] = max(idx[i], idx[i - 1] + 1)
    return idx


class Analyzer:
    """Ses parçalarından bant seviyeleri (0..1) ve bas vuruşu. Uyarlanır kazanç: sessiz şarkıda da çubuklar oynar."""

    def __init__(self):
        self.peak = 1e-3
        self.bass_avg = 0.0
        self.last_beat = -1.0
        self.levels = [0.0] * BANDS
        self.bass = 0.0

    def feed(self, mags, rate, n_fft, now):
        """mags: FFT genlikleri (liste ya da dizi). Seviyeleri ve vuruşu günceller; vuruş olduysa True."""
        edges = band_edges(rate, n_fft)
        raw = []
        for i in range(BANDS):
            a, b = edges[i], min(edges[i + 1], len(mags))
            seg = mags[a:b] if b > a else mags[a:a + 1]
            e = max(seg) if len(seg) else 0.0
            raw.append(float(e) * (1.0 + i * 0.12))           # tizler doğal olarak zayıf: hafif eğim
        top = max(raw) if raw else 0.0
        self.peak = max(top, self.peak * 0.995, 1e-3)        # yavaş düşen tepe: uyarlanır kazanç
        self.levels = [min(1.0, math.sqrt(v / self.peak)) for v in raw]
        b_hi = max(2, int(BASS_HI * n_fft / rate))
        bass = float(max(mags[1:b_hi])) if len(mags) > 2 else 0.0
        self.bass = bass
        if self.bass_avg <= 0:                                # ilk parça: karşılaştıracak ortalama yok
            self.bass_avg = bass
        beat = (bass > self.bass_avg * 1.6 and bass > self.peak * 0.35 and now - self.last_beat > 0.18)
        self.bass_avg = self.bass_avg * 0.9 + bass * 0.1
        if beat:
            self.last_beat = now
        return beat


class AudioMeter:
    """Arka planda ses dinleyen tek nesne (METER). Değerler kilitsiz okunur (liste değişimi atomik)."""

    def __init__(self):
        self.device = DEFAULT
        self.levels = [0.0] * BANDS
        self.last_beat = -1.0
        self.last_signal = -1.0
        self.status = "off"                 # off, listening, no-device, unavailable, error
        self.device_name = ""
        self._wanted = -1.0
        self._thread = None
        self._lock = threading.Lock()

    # -- dışarıya
    def want(self):
        """Müzik efekti her karede çağırır: dinleme açık kalsın (gerekirse başlat)."""
        self._wanted = time.monotonic()
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, daemon=True, name="ses")
                self._thread.start()

    def set_device(self, name):
        self.device = name or DEFAULT

    def active(self, now=None):
        """Son 1 sn içinde ses geldi mi."""
        return (now or time.monotonic()) - self.last_signal < 1.0

    @staticmethod
    def devices():
        """Dinlenebilecek ses çıkışlarının adları (Windows). Kütüphane yoksa boş liste."""
        try:
            import pyaudiowpatch as pa
        except ImportError:
            return []
        p = pa.PyAudio()
        try:
            names = []
            for d in p.get_loopback_device_info_generator():
                n = d["name"].replace(" [Loopback]", "")
                if n not in names:
                    names.append(n)
            return names
        except Exception:
            log.exception("ses cihazları listelenemedi")
            return []
        finally:
            p.terminate()

    # -- iş parçacığı
    def _find(self, p, pa):
        """Seçili ayara göre loopback cihazı (bilgi sözlüğü) ya da None."""
        if self.device == DEFAULT:
            try:
                return p.get_default_wasapi_loopback()
            except Exception:
                return None
        for d in p.get_loopback_device_info_generator():
            if d["name"].replace(" [Loopback]", "") == self.device:
                return d
        return None

    def _run(self):
        try:
            import numpy as np
            import pyaudiowpatch as pa
        except ImportError:
            self.status = "unavailable"
            return
        p = pa.PyAudio()
        an = Analyzer()
        try:
            while time.monotonic() - self._wanted < 2.0:
                dev = self._find(p, pa)
                if dev is None:
                    self.status, self.device_name = "no-device", ""
                    self.levels = [0.0] * BANDS
                    time.sleep(1.0)
                    continue
                rate = int(dev["defaultSampleRate"])
                ch = max(1, int(dev["maxInputChannels"]))
                n_fft = 2048 if rate > 60000 else 1024
                hop = n_fft // 2
                win = np.hanning(n_fft).astype(np.float32)
                buf = np.zeros(n_fft, dtype=np.float32)
                try:
                    st = p.open(format=pa.paFloat32, channels=ch, rate=rate, input=True,
                                input_device_index=dev["index"], frames_per_buffer=hop)
                except Exception:
                    log.exception("ses akışı açılamadı: %s", dev.get("name"))
                    self.status = "error"
                    time.sleep(2.0)
                    continue
                self.status, self.device_name = "listening", dev["name"].replace(" [Loopback]", "")
                key, checked = (self.device, dev["name"]), time.monotonic()
                try:
                    while time.monotonic() - self._wanted < 2.0:
                        try:
                            data = st.read(hop, exception_on_overflow=False)
                        except Exception:
                            break                                   # cihaz çıkarıldı: yeniden ara
                        x = np.frombuffer(data, dtype=np.float32)
                        if ch > 1:
                            x = x.reshape(-1, ch).mean(axis=1)
                        buf = np.concatenate((buf[len(x):], x))[-n_fft:]
                        now = time.monotonic()
                        if float(np.abs(x).max(initial=0.0)) > 1e-4:
                            self.last_signal = now
                        mags = np.abs(np.fft.rfft(buf * win))
                        if an.feed(mags, rate, n_fft, now):
                            self.last_beat = now
                        self.levels = an.levels if self.active(now) else [0.0] * BANDS
                        if now - checked > 2.0:                    # Windows'ta çıkış değişti mi
                            checked = now
                            d2 = self._find(p, pa)
                            if d2 is None or (self.device, d2["name"]) != key:
                                break
                finally:
                    try:
                        st.stop_stream()
                        st.close()
                    except Exception:
                        pass
        except Exception:
            log.exception("ses dinleyici hatası")
            self.status = "error"
        finally:
            p.terminate()
            self.levels = [0.0] * BANDS
            if self.status == "listening":
                self.status = "off"


METER = AudioMeter()
