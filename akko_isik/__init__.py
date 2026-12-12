"""Akko Işık Stüdyosu: Akko 5075B Plus için ışık efektleri."""
__version__ = "0.0.3a2"
MAIN_APP_NAME = "AkkoIsikStudyosu"
REPO = "baddogVII/akko-isik-studyosu"

# Derleme bilgisi CI'da akko_isik/_build.py olarak yazılır. Yoksa (kaynak koddan çalışırken) kararlı sayılır.
try:
    from ._build import BUILD_REF, CHANNEL
except ImportError:
    CHANNEL, BUILD_REF = "kararli", ""

PREVIEW = CHANNEL == "onizleme"
# Önizleme kendi adıyla çalışır: ayrı ayar klasörü, ayrı tek kopya kilidi, Windows açılış kaydı yok.
APP_NAME = MAIN_APP_NAME + ("-Onizleme" if PREVIEW else "")
APP_TITLE = "Akko Işık Stüdyosu" + (" (Önizleme)" if PREVIEW else "")
VERSION_LABEL = "v" + __version__ + (" önizleme" if PREVIEW else "")
VERSION_DETAIL = "Sürüm %s%s" % (__version__, (", önizleme: %s" % BUILD_REF) if PREVIEW else "")
