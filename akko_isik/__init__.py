"""Eclypse RGB: Akko 5075B Plus için ışık efektleri (eski adı Akko Işık Stüdyosu)."""
__version__ = "0.0.6a"
MAIN_APP_NAME = "EclypseRGB"
LEGACY_APP_NAME = "AkkoIsikStudyosu"       # 0.0.6a ve öncesi: ayar klasörü ve tek kopya adı
REPO = "baddogVII/akko-isik-studyosu"       # güncellemelerin sorulduğu depo (GitHub, ad değişince eskisini yönlendirir)
# Ad değişikliği için geçiş: güncelleme yalnızca bu depolardan indirilir. Depo yeniden adlandırılınca GitHub eski
# adresi yenisine yönlendirir; bu sürüm iki adı da kabul ettiği için güncelleme kesilmez. Yeni ad onaylanınca
# REPO yeni ada çevrilir, eski ad bir süre listede kalır.
REPO_NEW = "baddogVII/eclypse-rgb"         # planlanan yeni depo adı (henüz yeniden adlandırılmadı)
REPOS = (REPO, REPO_NEW)

# Derleme bilgisi CI'da akko_isik/_build.py olarak yazılır. Yoksa (kaynak koddan çalışırken) kararlı sayılır.
try:
    from ._build import BUILD_REF, CHANNEL
except ImportError:
    CHANNEL, BUILD_REF = "kararli", ""

PREVIEW = CHANNEL == "onizleme"
PREVIEW_VERSION = "0.0.7previewbeta"     # önizleme sürümünün adı (bir sonraki sürüm + previewbeta)
# Önizleme kendi adıyla çalışır: ayrı ayar klasörü, ayrı tek kopya kilidi, Windows açılış kaydı yok.
APP_NAME = MAIN_APP_NAME + ("-Onizleme" if PREVIEW else "")
APP_BRAND, APP_TAG = "Eclypse", "RGB"
APP_TITLE = "Eclypse RGB" + (" (Preview)" if PREVIEW else "")
VERSION_LABEL = "v" + (PREVIEW_VERSION if PREVIEW else __version__)
VERSION_DETAIL = ("Preview %s (%s), stable %s" % (PREVIEW_VERSION, BUILD_REF, __version__) if PREVIEW
                  else "Version %s" % __version__)
