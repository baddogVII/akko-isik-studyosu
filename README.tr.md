[English](README.md) | **Türkçe**

# Akko Işık Stüdyosu

Akko 5075B Plus (USB `3151:4015`, stok firmware) klavyenin ışıklarını canlı efektlerle süren Windows uygulaması.
Efektler canlı çizilir; uygulama kapanınca klavye eski ışığına döner. Klavyenin ışık modu ayarı
klavyenin belleğinde tutulduğu için mod değişiklikleri seyrek yazılır (en fazla saniyede bir, gerekmedikçe hiç).

## Kurulum
[Sürümler](https://github.com/baddogVII/akko-isik-studyosu/releases) sayfasından en son `AkkoIsikStudyosu.exe`
dosyasını indirip çalıştırın. Cloud Driver açıksa önce tamamen kapatın (sistem tepsisindeki simgesi dahil).

Sonraki güncellemeler uygulamanın içinden gelir: **Ayarlar > Güncelleme**.

## Özellikler
- Klavyenin birebir çizimi ve canlı ışık önizlemesi
- **CustomRGB:** uygulamanın çizdiği 13 efekt (tuşa basınca tepki verenler ve kendi kendine akanlar);
  efekt başına hız, yoğunluk, renk ve animasyon
- **AkkoRGB:** klavyenin kendi 19 animasyonu (alt mod, Işıltı/renk, hız, parlaklık) ve ekranda temsili canlandırması
- Simülasyon modu: önce ekranda dene, sonra klavyeye uygula
- Sistem tepsisinde arka planda çalışma, tepsiden efekt seçme, Windows açılınca başlatma
- Bilgisayar boştayken ekran koruyucu efekti
- Uygulama içi güncelleme (indirilen dosya boyut ve parmak izi ile denetlenir)
- Ayarlar > Deneysel: klavye protokolünü denemek için testler

Ayarlar ve kayıt dosyası (`log.txt`, en fazla 1 MB) `%APPDATA%\AkkoIsikStudyosu` klasöründedir.

## Klavyenin teknik bilgileri
VID/PID, cihaz kimliği, firmware, çip, komutlar ve ışık modu numaraları:
[docs/KLAVYE.md](docs/KLAVYE.md).

## Geliştirme
```
pip install -r requirements.txt
python main.py            # uygulama
python main.py --demo     # klavye olmadan önizleme
python -m pytest tests    # çekirdek testleri (Qt gerekmez)
```
`akko_isik/core` Qt'ye bağlı değildir (protokol, düzen, efektler, motor, ayarlar, güncelleme).
`akko_isik/ui` PySide6 arayüzüdür: `main_window.py` ana pencere, `widgets.py` küçük yapı taşları,
`updates.py` güncelleme bölümü, `keyboard_view.py` klavye çizimi.
