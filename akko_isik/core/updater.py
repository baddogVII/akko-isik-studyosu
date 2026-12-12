"""GitHub sürümlerinden güncelleme denetimi ve indirme.

Sürüm biçimi: MAJOR.MINOR.PATCH + isteğe bağlı aşama (a = alfa, b = beta, rc) ve numara.
Örnek: 0.0.1a < 0.0.1a2 < 0.0.1b < 0.0.1rc1 < 0.0.1 < 0.0.2a
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

from .. import REPO, __version__

ASSET = "AkkoIsikStudyosu.exe"
_STAGES = {"a": 0, "b": 1, "rc": 2, "": 3}
_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(a|b|rc)?(\d*)$")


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
    req = urllib.request.Request(url, headers={"User-Agent": "AkkoIsikStudyosu/" + __version__,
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
        asset = next((a for a in rel.get("assets", []) if a.get("name") == ASSET), None)
        if best is None or ver > best[0]:
            best = (ver, {"version": rel["tag_name"].lstrip("v"), "url": rel.get("html_url"),
                          "asset_url": asset and asset.get("browser_download_url"),
                          "notes": rel.get("body") or ""})
    return best and best[1]


def check(fetch=None):
    """Yeni sürüm varsa bilgisini, yoksa None döndürür. Ağ hatasında istisna fırlatır."""
    rel = latest_release(fetch)
    return rel if rel and is_newer(rel["version"]) else None


def can_self_update():
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def download(url, progress=None):
    """Yeni exe'yi geçici klasöre indirir, yolunu döndürür."""
    dest = os.path.join(tempfile.gettempdir(), "AkkoIsikStudyosu_yeni.exe")
    req = urllib.request.Request(url, headers={"User-Agent": "AkkoIsikStudyosu/" + __version__})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(64 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    if os.path.getsize(dest) < 1_000_000:
        raise OSError("İndirilen dosya eksik görünüyor")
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
    bat = os.path.join(tempfile.gettempdir(), "akko_guncelle.bat")
    waits = "".join(
        ':bekle%d\r\ntasklist /FI "PID eq %d" | find "%d" >nul && (timeout /t 1 /nobreak >nul & goto bekle%d)\r\n'
        % (i, pid, pid, i) for i, pid in enumerate(pids))
    with open(bat, "w", encoding="utf-8") as f:
        f.write('@echo off\r\nchcp 65001 >nul\r\n' + waits +
                'timeout /t 1 /nobreak >nul\r\n'
                'move /y "%s" "%s" >nul\r\nstart "" "%s"\r\ndel "%%~f0"\r\n' % (new_exe, target, target))
    subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000,          # CREATE_NO_WINDOW
                     env=clean_env(os.environ), cwd=tempfile.gettempdir())
