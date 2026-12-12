# Akko Işık Stüdyosu

Akko 5075B Plus (USB `3151:4015`, stok firmware) klavyenin ışıklarını canlı efektlerle süren Windows uygulaması.
Klavyenin kalıcı belleğine yazmaz; her şey canlı çizilir.

## Kurulum
[Sürümler](https://github.com/baddogVII/akko-isik-studyosu/releases) sayfasından en son `AkkoIsikStudyosu.exe`
dosyasını indirip çalıştırın. Cloud Driver açıksa önce tamamen kapatın (sistem tepsisindeki simgesi dahil).

Sonraki güncellemeler uygulamanın içinden gelir: **Ayarlar > Güncelleme**.

## Özellikler
- Klavyenin birebir çizimi ve canlı ışık önizlemesi
- 10 efekt, efekt başına renk
- Simülasyon modu: önce ekranda dene, sonra klavyeye uygula
- Sistem tepsisinde arka planda çalışma, Windows açılınca başlatma
- Bilgisayar boştayken ekran koruyucu efekti

## Geliştirme
```
pip install -r requirements.txt
python main.py            # uygulama
python main.py --demo     # klavye olmadan önizleme
python -m pytest tests    # çekirdek testleri (Qt gerekmez)
```
`akko_isik/core` Qt'ye bağlı değildir (protokol, düzen, efektler, motor). `akko_isik/ui` PySide6 arayüzüdür.

## Sürüm yayınlama
1. `akko_isik/__init__.py` içindeki `__version__` değerini artır, `surum_notlari/vX.Y.Z.md` ekle.
2. `vX.Y.Z` etiketini gönder. GitHub Actions Windows'ta exe'yi derler ve sürümü yayınlar.
