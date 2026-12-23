"""GitHub sürümlerinden güncelleme denetimi ve indirme.

Sürüm biçimi: MAJOR.MINOR.PATCH + isteğe bağlı aşama (a = alfa, b = beta, rc) ve numara.
Örnek: 0.0.1a < 0.0.1a2 < 0.0.1b < 0.0.1rc1 < 0.0.1 < 0.0.2a
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import shutil
import urllib.parse
import urllib.request

from .. import REPO, REPOS, __version__

ASSET = "EclypseRGB.exe"
LEGACY_ASSET = "AkkoIsikStudyosu.exe"   # 0.0.6a ve öncesi bu adı arar; geçiş süresince yeni adla birlikte yayınlanır
ASSETS = (ASSET, LEGACY_ASSET)          # tercih sırası
SUM_ASSET = ASSET + ".sha256"         # parmak izi (SHA-256); CI sürümle birlikte yayınlar
_STAGES = {"a": 0, "b": 1, "rc": 2, "": 3}
_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(a|b|rc)?(\d*)$")
TMP_PREFIX = "EclypseRGB_"      # güncelleme dosyaları her seferinde bu adla başlayan yeni bir klasöre iner


def allowed_url(url):
    """Güncelleme yalnızca bu deponun GitHub sürümlerinden (HTTPS) indirilir."""
    u = str(url or "").lower()
    return any(u.startswith("https://github.com/%s/releases/download/" % r.lower()) for r in REPOS)


def _allowed_redirect(url):
    """GitHub indirmeyi kendi dosya sunucusuna yönlendirir; yalnızca HTTPS ve GitHub adreslerine izin verilir."""
    u = urllib.parse.urlsplit(str(url or ""))
    host = (u.hostname or "").lower()
    return u.scheme == "https" and (host == "github.com" or host.endswith(".githubusercontent.com"))


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed_redirect(newurl):
            raise OSError("Güncelleme beklenmeyen bir adrese yönlendirildi")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _safe_open(req, timeout=30):
    return urllib.request.build_opener(_SafeRedirect).open(req, timeout=timeout)


def parse(v):
    m = _RE.match(str(v).strip())
    if not m:
        return None
    major, minor, patch, stage, num = m.groups()
    return (int(major), int(minor), int(patch), _STAGES[stage or ""], int(num or 0))


def is_newer(candidate, current=__version__):
    a, b = parse(candidate), parse(current)
    return a is not None and b is not None and a > b


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "EclypseRGB/" + __version__,
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def latest_release(fetch=None):
    """En yüksek sürümlü (ön sürümler dahil) yayını döndürür: {version, url, asset_url, notes} ya da None."""
    fetch = fetch or (lambda u: json.loads(_get(u)))
    releases = fetch("https://api.github.com/repos/%s/releases?per_page=20" % REPO)
    best = None
    for rel in releases:
        if rel.get("draft"):
            continue
        ver = parse(rel.get("tag_name", ""))
        if ver is None:
            continue
        assets = rel.get("assets", [])
        by_name = {a.get("name"): a for a in assets}
        name = next((n for n in ASSETS if n in by_name), None)       # yeni ad, yoksa eski ad
        asset = by_name.get(name) if name else None
        sums = by_name.get(name + ".sha256") if name else None
        if best is None or ver > best[0]:
            best = (ver, {"version": rel["tag_name"].lstrip("v"), "url": rel.get("html_url"),
                          "asset_url": asset and asset.get("browser_download_url"),
                          "sha256_url": sums and sums.get("browser_download_url"),
                          "notes": rel.get("body") or ""})
    return best and best[1]


def check(fetch=None):
    """Yeni sürüm varsa bilgisini, yoksa None döndürür. Ağ hatasında istisna fırlatır."""
    rel = latest_release(fetch)
    return rel if rel and is_newer(rel["version"]) else None


def can_self_update():
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def parse_sum(text):
    """'<64 onaltılık> [dosya adı]' biçimindeki parmak izi dosyasından özeti döndürür; geçersizse None."""
    parts = (text.decode("utf-8", "replace") if isinstance(text, bytes) else str(text)).split()
    h = parts[0].lower() if parts else ""
    return h if re.fullmatch(r"[0-9a-f]{64}", h) else None


def _remove_old_folders():
    """Önceki indirmelerden kalan (kurulmamış) klasörleri siler."""
    tmp = tempfile.gettempdir()
    try:
        names = os.listdir(tmp)
    except OSError:
        return
    for name in names:
        path = os.path.join(tmp, name)
        if name.startswith(TMP_PREFIX) and os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)


def download(url, progress=None, sha256_url=None, opener=None):
    """Yeni exe'yi geçici klasöre indirir, denetler ve yolunu döndürür.

    Dosya önce '.part' adıyla iner; boyutu sunucunun bildirdiğinden farklıysa ya da parmak izi tutmazsa
    silinir ve hata verilir. Böylece yarım ya da bozuk bir exe asla kurulmaz."""
    if not allowed_url(url) or (sha256_url and not allowed_url(sha256_url)):
        raise OSError("Güncelleme adresi güvenilir değil, indirilmedi")
    opener = opener or _safe_open
    _remove_old_folders()
    folder = tempfile.mkdtemp(prefix=TMP_PREFIX, dir=tempfile.gettempdir())
    dest = os.path.join(folder, ASSET)
    part = dest + ".part"
    try:
        expected = None
        if sha256_url:
            req = urllib.request.Request(sha256_url, headers={"User-Agent": "EclypseRGB/" + __version__})
            with opener(req, timeout=15) as r:
                expected = parse_sum(r.read(4096))
            if expected is None:
                raise OSError("Güncellemenin parmak izi okunamadı")
        req = urllib.request.Request(url, headers={"User-Agent": "EclypseRGB/" + __version__})
        digest = hashlib.sha256()
        with opener(req, timeout=30) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = r.read(64 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done / total)
        if total and done != total:
            raise OSError("İndirme yarıda kesildi (%d / %d bayt)" % (done, total))
        if done < 1_000_000:
            raise OSError("İndirilen dosya eksik görünüyor")
        if expected and digest.hexdigest() != expected:
            raise OSError("İndirilen dosya bozuk (parmak izi tutmuyor)")
        os.replace(part, dest)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return dest


def clean_env(environ):
    """Yeni kopyayı bağımsız başlatmak için PyInstaller'ın iç değişkenlerini temizler.

    Bunlar aktarılırsa yeni exe kendini eskisinin alt süreci sanıp eskisinin geçici klasörünü
    (Temp\\_MEI...) kullanır; eski süreç kapanırken o klasörü silemez ve uyarı çıkar.
    """
    env = {k: v for k, v in environ.items() if not k.startswith("_PYI_") and k not in ("_MEIPASS2",)}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def install_and_restart(new_exe):
    """Uygulama (ve exe'yi açan başlatıcı süreç) kapanınca eski exe'yi yenisiyle değiştirip
    yeni sürümü temiz bir ortamla başlatan betiği çalıştırır."""
    target = sys.executable
    pids = [os.getpid()]
    parent = os.getppid()
    if parent and parent != pids[0]:
        pids.append(parent)            # tek dosyalık exe'nin başlatıcısı da kapanmalı
    bat = update_script(new_exe, target, pids)
    subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000,          # CREATE_NO_WINDOW
                     env=clean_env(os.environ), cwd=tempfile.gettempdir())


def _bat_path(p):
    return str(p).replace("%", "%%")          # toplu iş dosyasında % değişken başlatır


def update_script(new_exe, target, pids):
    """Değiştirme betiğini, yeni exe'nin indiği klasöre yazar ve yolunu döndürür.

    Betik eski süreçlerin kapanmasını bekler, exe'yi değiştirir, yeni sürümü başlatır ve en sonda
    kendisiyle birlikte o klasörü siler (klasör yalnızca TMP_PREFIX ile başlıyorsa)."""
    folder = os.path.dirname(os.path.abspath(new_exe))
    bat = os.path.join(folder, "guncelle.bat")
    waits = "".join(
        ':bekle%d\r\ntasklist /FI "PID eq %d" | find "%d" >nul && (timeout /t 1 /nobreak >nul & goto bekle%d)\r\n'
        % (i, pid, pid, i) for i, pid in enumerate(pids))
    cleanup = ('cd /d "%s"\r\nrmdir /s /q "%s"\r\n' % (_bat_path(tempfile.gettempdir()), _bat_path(folder))
               if os.path.basename(folder).startswith(TMP_PREFIX) else 'del "%~f0"\r\n')
    with open(bat, "w", encoding="utf-8") as f:
        f.write('@echo off\r\nchcp 65001 >nul\r\n' + waits +
                'timeout /t 1 /nobreak >nul\r\n'
                'move /y "%s" "%s" >nul\r\nstart "" "%s"\r\n' % (_bat_path(new_exe), _bat_path(target),
                                                                    _bat_path(target)) + cleanup)
    return bat
