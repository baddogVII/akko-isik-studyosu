[English](README.md) | **Türkçe**

# Eclypse RGB

*Eski adı Akko Işık Stüdyosu.*

[![Latest release](https://img.shields.io/github/v/release/baddogVII/akko-isik-studyosu?include_prereleases&label=release)](https://github.com/baddogVII/akko-isik-studyosu/releases)
[![Downloads](https://img.shields.io/github/downloads/baddogVII/akko-isik-studyosu/total)](https://github.com/baddogVII/akko-isik-studyosu/releases)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)

**Akko 5075B Plus** klavyenin (stok firmware) ışıklarını canlı efektlerle süren Windows uygulaması: tuşlara basınca
tepki veren efektler, kendi kendine akan animasyonlar ve klavyenin kendi bütün ışık modları, ekranda canlı
önizlemeyle.

![Eclypse RGB](docs/img/ekran.png)

> **Uyarı.** Resmi olmayan bir projedir; Akko ya da RongYuan ile bağlantısı yoktur ve onlar tarafından
> desteklenmez. Tersine mühendisliğe dayanır ve hiçbir garanti vermez. Klavyenin firmware'ini asla değiştirmez.
> Arayüz İngilizcedir.

## Desteklenen klavye

| | |
|---|---|
| Klavye | Akko 5075B Plus, ISO UK düzeni |
| USB VID:PID | `3151:4015` (güncelleme modu `3151:4016`) |
| Cihaz kimliği | 1165 |
| Firmware | ID1165_V102 (stok) |
| Çip | Yichip YC3121 |
| Bağlantı | USB kablosu (kablosuz modlar denenmedi) |

5075B Plus'ın diğer çeşitlerinin (ANSI, ISO-DE, Nordic) cihaz kimlikleri ve firmware'leri farklıdır; **denenmedi**.
Tüm teknik bilgiler: [docs/KLAVYE.md](docs/KLAVYE.md).

## Kurulum
1. [Sürümler](https://github.com/baddogVII/akko-isik-studyosu/releases) sayfasından en son `EclypseRGB.exe` dosyasını indirin.
2. Akko Cloud Driver'ı sistem tepsisindeki simgesi dahil tamamen kapatın. İki uygulama klavyeyi aynı anda kullanamaz.
3. Klavyeyi kabloyla bağlayıp exe'yi çalıştırın. Kurulum gerekmez.

Sonraki güncellemeler uygulamanın içinden gelir: **Settings > Updates**.

## Özellikler
- Klavyenin çizimi ve canlı ışık önizlemesi; koyu, çerçevesiz pencere
- **EclypseRGB:** uygulamanın çizdiği 15 efekt (tuşa tepki veren, kendi kendine akan ve müzik); efekt başına
  4 kademe hız ve parlaklık, renk (Dazzle, Cycle, Single) ve animasyon
- **Müzik:** bilgisayarın çaldığı sese göre ekolayzır, bas vuruşlu ekolayzır ya da seviye göstergesi. Windows'ta ses
  çıkışı olarak görünen her cihazı dinler (hoparlör, USB ya da Bluetooth kulaklık, HDMI); **Settings > Music**'ten seçilir
- **Custom:** her tuşu ayrı renge boyayıp klavyeye kaydetme
- **AkkoRGB:** klavyenin kendi ışık modları, Akko Cloud Driver'daki adlarıyla
- **Profiller:** bütün ayarları kaydetme, yükleme ve sistem tepsisinden de profil değiştirme
- Sistem tepsisinde arka planda çalışma, Windows açılınca başlatma
- Bilgisayar boştayken ekran koruyucu efekti
- Uygulama içi güncelleme: yalnızca bu deponun sürümlerinden iner, SHA-256 parmak iziyle denetlenir

## Gizlilik ve güvenlik
- **Tuş basışları:** tepki veren efektlerin hangi tuşa basıldığını bilmesi gerekir. Uygulama her tuşu yalnızca
  klavye çizimindeki bir sütuna çevirir. Tuşlar hiçbir yere kaydedilmez ya da gönderilmez.
- **İnternet:** tek bağlantı, güncellemeyi denetlemek ve indirmek için GitHub'dır.
- **Klavyenin belleği:** klavye ışık modu ayarını kalıcı belleğinde tutar. Uygulama bu ayarı en fazla saniyede bir
  ve yalnızca değiştiğinde yazar. Efektler canlı çizilir, klavyeye kaydedilmez.
- **Firmware:** uygulama yalnızca belgelenmiş ışık komutlarını gönderir. Güncelleme, silme ya da bilinmeyen
  komutları asla göndermez.
- **Müzik:** Müzik efekti, yalnızca o efekt açıkken bilgisayarın çaldığı sesin bir kopyasını okur. Ses bellekte 16
  seviyeye çevrilir; hiçbir zaman kaydedilmez, saklanmaz ya da gönderilmez.
- Uygulama kapanınca klavye eski ışığına döner (uyguladığınız Custom boyama klavyede kalır).

## Sorun giderme
- **"Klavye bulunamadı":** Cloud Driver'ı tepsi simgesi dahil tamamen kapatın, USB kablosunu kullanın ve
  uygulamayı yeniden başlatın.
- **Windows SmartScreen "Windows bilgisayarınızı korudu" diyor:** exe dijital olarak imzalı değil. *Ek bilgi* >
  *Yine de çalıştır*'a basın. Exe'yi yalnızca bu deponun Sürümler sayfasından indirin.
- **Antivirüs uyarısı:** tepki veren efektler Windows'un klavye kancasını kullanır; bazı antivirüsler bunu şüpheli
  bulabilir. Bkz. [Gizlilik ve güvenlik](#gizlilik-ve-güvenlik).
- **Efektler tuşlara tepki vermiyor:** tuş yakalama başlatılamamıştır; uygulama bunu bir mesajla bildirir.
  Kendi kendine akan efektler yine çalışır.
- **Çökmeden sonra ışıklar uygulamanın efektinde kaldı:** uygulamayı yeniden açıp normal şekilde kapatın ya da
  Cloud Driver'dan bir ışık modu seçin.
- Ayarlar ve kayıt dosyası (`log.txt`, en fazla 1 MB) `%APPDATA%\EclypseRGB` klasöründedir
  (eski `%APPDATA%\AkkoIsikStudyosu` klasöründeki ayarlar ilk açılışta buraya kopyalanır).
  [Issues](https://github.com/baddogVII/akko-isik-studyosu/issues) bölümünde sorun bildirirken `log.txt`'yi ekleyin.

## Geliştirme
```
pip install -r requirements.txt
python main.py            # uygulama
python main.py --demo     # klavye olmadan önizleme
python -m pytest tests    # çekirdek testleri (Qt gerekmez)
```
`akko_isik/core` Qt'ye bağlı değildir (protokol, düzen, efektler, motor, ayarlar, güncelleme).
`akko_isik/ui` PySide6 arayüzüdür: `main_window.py` ana pencere, `widgets.py` küçük yapı taşları,
`updates.py` güncelleme bölümü, `keyboard_view.py` klavye çizimi, `paint_panel.py` Custom boyama,
`profile_panel.py` profiller, `tray.py` sistem tepsisi. Python paketi eski adıyla `akko_isik` kalır.

## Teşekkürler
- [sharkfin](https://github.com/dniminenn/sharkfin) aynı ROYUAN klavye ailesinin protokolünü belgeliyor; yıkıcı
  komutlar ve güncelleme protokolü hakkındaki notları bu uygulamayı güvenli tutmaya yardımcı oldu.
