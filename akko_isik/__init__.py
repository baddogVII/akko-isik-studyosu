"""Akko Işık Stüdyosu: Akko 5075B Plus için ışık efektleri."""
__version__ = "0.0.4a1"
MAIN_APP_NAME = "AkkoIsikStudyosu"
REPO = "baddogVII/akko-isik-studyosu"

# Derleme bilgisi CI'da akko_isik/_build.py olarak yazılır. Yoksa (kaynak koddan çalışırken) kararlı sayılır.
try:
    from ._build import BUILD_REF, CHANNEL
except ImportError:
    CHANNEL, BUILD_REF = "kararli", ""

PREVIEW = CHANNEL == "onizleme"
PREVIEW_VERSION = "0.0.5previewbeta"     # önizleme sürümünün adı (bir sonraki sürüm + previewbeta)
# Önizleme kendi adıyla çalışır: ayrı ayar klasörü, ayrı tek kopya kilidi, Windows açılış kaydı yok.
APP_NAME = MAIN_APP_NAME + ("-Onizleme" if PREVIEW else "")
APP_TITLE = "Akko Işık Stüdyosu" + (" (Önizleme)" if PREVIEW else "")
VERSION_LABEL = "v" + (PREVIEW_VERSION if PREVIEW else __version__)
VERSION_DETAIL = ("Önizleme %s (%s), kararlı sürüm %s" % (PREVIEW_VERSION, BUILD_REF, __version__) if PREVIEW
                  else "Sürüm %s" % __version__)
