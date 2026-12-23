[English](KEYBOARD.md) | **Türkçe**

# Akko 5075B Plus (ISO UK): teknik bilgiler

Eclypse RGB'yi (eski adı Akko Işık Stüdyosu) geliştirirken bu klavyenin stok firmware'i hakkında öğrendiklerimiz.
**Doğrulandı** yazan her şey gerçek klavyede görüldü. Geri kalanı Akko Cloud Driver'ın kodundan, resmi firmware
dosyasından ya da herkese açık kaynaklardan geliyor ve öyle belirtildi.

> **Önce güvenlik.** Bu klavye ailesinin bazı komutları flash belleği ya da tuş haritasını siler. Yalnızca
> [Komutlar](#komutlar) bölümündekileri gönderin. Aynı USB kimliğine sahip olsa bile başka bir modelin
> firmware'ini asla yüklemeyin.

## Kimlik

| Bilgi | Değer | Kaynak |
|---|---|---|
| Model | Akko 5075B Plus, ISO UK düzeni (Cloud Driver: `5075BP-ISO-UK`) | Cloud Driver |
| Üretici (USB) | `ROYUAN` (RongYuan) | USB tanımlayıcısı, doğrulandı |
| Ürün adı (USB) | `Akko Multi-modes Keyboard-B` | USB tanımlayıcısı, doğrulandı |
| USB VID:PID, normal | **`3151:4015`** (onluk 12625:16405) | doğrulandı |
| USB VID:PID, güncelleme modu | **`3151:4016`** | güncelleme aracı ayarı, firmware |
| Üreticiye özel HID arayüzü | arayüz **2**, usage page `0xFFFF`, usage `0x02` | doğrulandı |
| Güncelleme modundaki HID arayüzü | usage page `0xFF01`, usage `0x01` | güncelleme aracı ayarı |
| Cihaz kimliği (device ID) | **1165** (`0x048D`), `0x8F` komutu döndürür | doğrulandı |
| Cloud Driver'daki adı | `yc500_5075bp_iso_uk_soc`, grup `rongyuan_k_rgb` | Cloud Driver kodu |
| Firmware sürümü | **ID1165_V102** | Cloud Driver |
| Resmi firmware paketi | `AKKO 5075BP-ISO-UK_YC3121_SOC ID_1165_CV102.zip` | Akko |
| Firmware dosyası `X` | 282.912 bayt, SHA-256 `ae25ed6a8fb6247c69cc96ad3e590d9478037c24d8adafdf4200c3626b093e9c` | resmi paket |
| Çip | Yichip **YC3121** (Cloud Driver platformu `yc500` diye adlandırıyor) | paket adı, datasheet bellek haritası |
| Bluetooth adı | `Akko 5075BP-EU BT3.0` | firmware içindeki yazı, klavyede denenmedi |

5075B Plus'ın diğer çeşitlerinin (ANSI, ISO-DE, Nordic) **cihaz kimlikleri ve firmware'leri farklı**.
Örneğin sharkfin projesinde "Akko 5075B Plus" 1042 numarasıyla geçiyor. Bunları karıştırmayın.

Firmware dosyası bu depoda yok. Akko'dan alınmalı.

## Donanım (YC3121 datasheet'i ve firmware'den)

- 32 bit ARM Cortex-M (Thumb, M0 sınıfı), en fazla 96 MHz.
- Bellek haritası: ROM 32 KB `0x00000000`'da, RAM 64 KB `0x00020000`–`0x0002FFFF` arasında, donanım birimleri
  `0x000F0000`'dan başlıyor, flash 512 KB `0x01000000`'da.
- Firmware dosyasının ilk 64 KB'ı önyükleyici. Güncelleme aracı yalnızca kalanını gönderiyor; o kısım
  `0x01010200`'dan çalışıyor (dosya adresi + `0x200`).
- QFN-56 kılıf. Önemli bacaklar (datasheet'ten, kartta izlenmedi): 35 `PA0` ROM yükleyici UART RX,
  37 `PA1` ROM yükleyici UART TX, 51 `PA14` SWCLK, 52 `PA15` SWDIO, 24 RESET. 50. bacak `VPP` OTP'ye yazmak için
  6,5 V bekliyor: bu bacağa asla gerilim vermeyin. Datasheet hata ayıklama portunu "kontrollü" diye tanımlıyor;
  kilitli olabilir.

## Paketler

- Arayüz 2'ye 64 baytlık HID **feature report**, rapor kimliği yok. Windows'ta hidapi ile başa bir `0x00` eklenir:
  `send_feature_report(b"\x00" + 64 bayt)`. Yanıt `get_feature_report(0, 65)` ile okunur, ilk bayt atılır.
- Sağlama: `b[i] = 0xFF - (sum(b[0:i]) & 0xFF)`. Çoğu komutta `i = 7`, `0x07` için `i = 8`.

## Komutlar

| Opcode | Ad | Ne yapar | Flash'a yazar mı? |
|---|---|---|---|
| `0x8F` | GET_INFOR | Yanıt `8F 8D 04 …`: cihaz kimliği 1165, küçük uçlu | hayır |
| `0x87` | GET_LEDPARAM | Yanıt `87 mod hız parlaklık seçenek R G B` | hayır |
| `0x07` | SET_LEDPARAM | `07 mod hız parlaklık seçenek R G B ck8` | **evet**, doğrulandı. Seyrek yazın (biz en az 1 sn arayla yazıyoruz) |
| `0x0D` | AUDIO | Canlı çubuklar: `0D 00 00 00 00 00 00 F2` + 32 bant seviyesi (bayt 8–39). Yalnızca mod 20 ve 22'de | hayır |
| `0x0E` | WINDOS | Bütün klavye canlı tek renk: `0E R G B FF 00 00 ck7`. Yalnızca mod 21'de | hayır |
| `0x0C` | SET_USERPIC | Tuş tuş renk, 7 sayfa × 56 bayt (128 yuva × RGB, yuva = sütun × 6 + satır) | **evet**, her tam yüklemede |

**Asla göndermeyin:** `7F 55 AA 55 AA` (güncelleme moduna geçer ve önce **tuş haritasını ve tuş ayarlarını siler**),
`0xAC` (flash çipini siler), `0x2C`, `0x30`. Bilinmeyen opcode denemeyin.

### SET_LEDPARAM alanları

- **Hız** 0–4, **ters**: Cloud Driver'daki en hızlı ayar (4) klavyeye 0 olarak gider.
- **Parlaklık** 0–4.
- **Seçenek** baytı: üst yarı = **alt mod** (Cloud Driver İngilizcesinde "play mode"); alt yarı `7` **Işıltı**
  (klavyenin kendi renkleri, "Dazzle") ya da `8` tek renk (verilen RGB).
  Örnek: Sabit Akış, geri dön alt modu, kırmızı → `07 07 02 04 18 FF 00 00`.

## Işık modları

Firmware numaraları Cloud Driver'daki liste sırasıyla aynı değil. Hepsi USB kayıtlarıyla tek tek doğrulandı.

| No | Cloud Driver (İngilizce) | Eski Türkçe ad (Akko Işık Stüdyosu) | Alt modlar (seçeneğin üst yarısı) |
|---|---|---|---|
| 1 | Always On | Her Zaman Açık | — |
| 2 | Breath | Nefes | — |
| 3 | Neon | Neon | — (yalnızca hız) |
| 4 | Wave | Dalga | 2 Aşağı, 3 Yukarı (0 Sağ ve 1 Sol da çalışıyor ama gizli) |
| 5 | Ripple | Dalgalanma | — (tuşa basınca) |
| 6 | Stars twinkle | Yıldız Parıltısı | — |
| 7 | Steady Stream | Sabit Akış | 0 Zikzak, 1 Geri dön |
| 8 | Like Shadows | Gölgeler Gibi | — (tuşa basınca) |
| 9 | Converage | Yakınlaşma | — |
| 10 | Sine Wave | Sinüs Dalgası | — |
| 11 | Flowing Spring | Akan Nehir | 0 Dış, 1 İç (fabrika ayarı: `0B 03 04 17 FF FF FF`) |
| 12 | Flowers Blooming | Güne Açan Çiçekler | 0 Sağ, 1 Sol (Cloud Driver'da gizli) |
| 13 | User Picture | Kullanıcı Profili | — (`0x0C` desenini gösterir) |
| 14 | Laser | Lazer | — (tuşa basınca) |
| 15 | Peak Turn | Zirve Dönüşü | 0 Saat yönünün tersine, 1 Saat yönünde |
| 16 | Inclined rain | Eğimli Yağmur | — |
| 17 | Raindrop | Yağmur Damlası | — |
| 18 | Meteor | Meteor | — |
| 19 | Light Trace | Işık İzi | — (basılan tuş kısa süre söner) |
| 20 | Music Follow | Müzik Takibi 1 | 0 Dik, 1 Ayrı, 2 Kesişme (`0x0D` verisini çizer) |
| 21 | Light Shadow | Işık Gölgesi | — (`0x0E` rengini gösterir) |
| 22 | Music Follow | Müzik Takibi 2 | 20 ile aynı |
| 23 | Aurora | Kuzey Işıkları | — |
| 24 | Endless | Sonsuz | 0 Sağ, 1 Sol |

Mod 25 (başka modellerde animasyon) bu klavyede hiçbir şey göstermiyor.

## Canlı çubuklar (`0x0D`, mod 20 ve 22)

- **Dik (0, "Upright"):** bant 1–16 soldan sağa 16 sütun. Seviye *n* (0–6) en alttaki *n* satırı yakar.
- **Ayrı (1, "Separate"):** 6 satır, satır başına 2 bant; her satır **ortadan iki yana** açılır.
- **Kesişme (2, "Intersect"):** 6 satır, satır başına 2 bant; her bant sol kenardan `max(0, seviye − 1)` tuş yakar,
  satır başına en fazla 10 tuş (Esc–F9 genişliği).
- Seviyeleri **0–6** arasında tutun. 7–8, 6 gibi davranır; 9 ve üstü rastgele tuşları titretir (firmware sınırlamıyor).
- Renk (seçeneğin alt yarısı), doğrulandı: `0` klavyenin renkleri, `1` renk döngüsü, `2` çubuğun içi kırmızı,
  dışı yeşil, `3` kırmızı, `4` verilen RGB, `5`–`8` hiçbir şey.
- Cloud Driver saniyede yaklaşık 33 paket gönderiyor. Her karede gönderin.

## Stok firmware'in yapamadıkları

- **Canlı tuş tuş RGB yok.** Firmware'de akış komutu yok. Canlı yollar yalnızca çubuklar (`0x0D`) ve bütün klavye
  için tek renk (`0x0E`). Tuş tuş renk yalnızca flash'a yazan `0x0C` ile mümkün.
- Animasyon yükleme (mod 25, GIF) yok: firmware yok sayıyor.
- Mevcut `0x0C` deseni geri okunamıyor; yükleme kullanıcının desenini siler.

## Firmware güncelleme ve kurtarma

- Resmi araç: `Upgrade-Tool.exe` ve firmware dosyası `X`. Yalnızca kablolu modda, 2.4 GHz alıcı çıkarılmış,
  Cloud Driver kapalı ve aynı anda tek araç açıkken.
- Araç klavyeyi güncelleme moduna (`3151:4016`) alır; önyükleyici ana programı siler ve bayt toplamıyla denetlenen
  64 baytlık paketleri alır. İmza denetimi yok.
- **Yarıda kalan güncelleme:** kurtarılabilir. Bütün gücü kesin (USB ve pil), **önce aracı açın**, sonra kabloyu
  takın; araç klavyeyi kendiliğinden yeniden yükler.
- **Güncelleme bitti ama firmware çöküyor:** USB üzerinden bilinen bir dönüş yolu yok, çünkü güncelleme moduna
  yalnızca çalışan bir firmware üzerinden girilebiliyor. Bu yüzden değiştirilmiş firmware hiç yüklemiyoruz.
- Güncelleme özel tuş atamalarını silebilir; Cloud Driver'dan yeniden yapın.

## Kaynaklar

- Bu klavyede kendi testlerimiz ve USB kayıtlarımız (Wireshark/USBPcap), Aralık 2026.
- Akko Cloud Driver V370.1.54 kodu, resmi güncelleme aracı ve kılavuzu.
- Yichip YC3121 datasheet V1.2.
- [sharkfin PROTOCOL.md](https://github.com/dniminenn/sharkfin/blob/master/docs/PROTOCOL.md): aynı ROYUAN klavye
  ailesi (yıkıcı opcode'lar, güncelleme protokolü).
