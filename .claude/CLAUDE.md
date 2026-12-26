# Çalışma kuralları (Eclypse RGB, eski adı Akko Işık Stüdyosu)

Kullanıcı Türkçe konuşur ve kod bilmez. Yanıtlar Türkçe, sade ve adım adım olmalı.
Klavye protokolü ve donanım bilgisi için `akko-5075b-plus-rgb` skill'ine başvur.

## Değişiklik akışı
1. Bir ekleme ya da değişiklik yapmadan önce kullanıcıya sor: **önizleme oluşturulsun mu, yoksa doğrudan yayına mı hazırlansın?** Önizlemeyi kendiliğinden oluşturma.
2. Önizleme istenirse: `onizleme/<konu>` dalında çalış. Önizleme GitHub sürümlerinde **yayınlanmaz**.
   CI exe'yi `ci-ekran` dalına `EclypseRGB-Onizleme.exe` olarak koyar; oradan al ve kullanıcıya
   doğrudan bu sohbetten gönder (SendUserFile). Exe doğrudan indirilemiyor, bu yüzden
   `EclypseRGB-Onizleme.zip` olarak sıkıştırıp gönder. Bağlantı paylaşma.
   **Kullanıcıya ekran görüntüsü gönderme** (istemiyor). CI ekran görüntülerini yalnızca kendi kontrolün için incele.
   Önizlemenin adı bir sonraki sürüm + `previewbeta` (örneğin `0.0.4previewbeta`): `akko_isik/__init__.py`
   içindeki `PREVIEW_VERSION`. Kullanıcı şimdilik bütün güncellemeleri önce önizleme olarak istiyor.
3. Önizleme istenmezse: `gelistirme/<konu>` dalında çalış. CI derler ve test eder, hiçbir şey yayınlamaz.
4. **Yalnızca kullanıcı "yayınla" deyince yayınla:** sürüm numarasını artır (`akko_isik/__init__.py`),
   `surum_notlari/vX.md` ve `CHANGELOG.md` ekle, dalı `main`e ileri sararak birleştir ve gönder.
   CI, yayınlanmamış sürüm numarası için etiketi ve sürümü kendisi oluşturur.
5. **Mevcut sürüme ek** (kullanıcı "yeni sürüm değil, mevcut sürüme ekle" derse): sürüm numarası değişmez.
   `surum_notlari/vX.md` sonuna "ek" bölümü ve `CHANGELOG.md`'ye bir madde eklenir; `main`e giden commit mesajına
   `[mevcut-surume-ekle]` yazılır. CI exe'yi ve parmak izini o sürümde yeniler, notları günceller, etiketi taşır.
   Uygulaması o sürümde olanlara güncelleme görünmez; bunu kullanıcıya söyle.

## Sürüm numaraları
- Yeni özellik: bir sonraki numara (`0.0.3a`, `0.0.4a`). `a` alfa, `b` beta, `rc` sürüm adayı.
- Düzeltme (hotfix): aşamanın sonuna numara (`0.0.2a1`, `0.0.2a2`).

## Teknik notlar
- Her değişiklikten önce `python -m pytest -q tests` çalıştır. Arayüz bu ortamda çalışmaz (PySide6 yok);
  CI'ın Windows'ta aldığı ekran görüntülerini kontrol et:
  `git fetch --depth=1 origin ci-ekran && git archive FETCH_HEAD | tar -x -C <klasör>`.
- Bu ortamdan etiket gönderimi ve uzak dal silme bağlantıda kesiliyor; etiketi CI oluşturur.
- `gh api` ile okuma çalışır (örneğin çalışma durumu), `gh auth` yoktur.
- Uzun Qt tek atımlık zamanlayıcıları kabadır; deneme senaryosu adımları zincirlenir (`app.py`).
- Uygulamayla ilgisi olmayan geliştirme dosyaları `.claude/` içinde durur: bu dosya, `.claude/notlar/`
  (klavye bulguları), `.claude/tools/` (simge üretici, CI kullanır). Kökte yalnızca uygulama ve kullanıcı belgeleri kalır.

## Ad değişikliği (Akko Işık Stüdyosu -> Eclypse RGB)
- Uygulama adı `EclypseRGB`, eski ad `LEGACY_APP_NAME = "AkkoIsikStudyosu"` (`akko_isik/__init__.py`). Python paketi `akko_isik` kalır.
- Ayarlar ilk açılışta `%APPDATA%\AkkoIsikStudyosu` içinden `%APPDATA%\EclypseRGB`'ye kopyalanır (`settings.py`).
- Eski adlı Windows başlangıç kaydı silinir, açıksa yeni adla yazılır (`winsys.migrate_autostart`).
- Tek kopya: uygulama eski adın kilidini de dinler; eski exe açıksa onu duraklatır (`app.py`).
- CI her sürümde exe'yi iki adla yayınlar (`EclypseRGB.exe` ve geçiş için `AkkoIsikStudyosu.exe`, ikisinin `.sha256`'sı).
  0.0.6a ve öncesi yalnızca eski adı arar. Eski kurulum kalmayınca eski ad derle.yml'den kaldırılabilir.
- Depo `baddogVII/eclypse-rgb` olarak yeniden adlandırıldı (eski adı `akko-isik-studyosu`, GitHub yönlendirir).
  Güncelleyici iki depo adını da kabul eder (`REPOS`: `REPO` ve `REPO_OLD`). Depo adı kullanıcı onayı olmadan değişmez.
- **Eski sürüm desteği 0.0.8'de biter.** 0.0.9 ve sonrasında geçiş kodu kaldırılır: `LEGACY_APP_NAME` ve onu
  kullanan ayar kopyalama, başlangıç kaydı taşıma ve eski tek kopya kilidi; `LEGACY_ASSET`; derle.yml'deki
  `AkkoIsikStudyosu.exe`; `REPOS` içindeki eski depo adı (depo yeniden adlandırıldıysa).
  `test_legacy_support_ends_after_0_0_8` sürüm 0.0.9'a çıkınca bunu hatırlatır (kod kalırsa başarısız olur).
