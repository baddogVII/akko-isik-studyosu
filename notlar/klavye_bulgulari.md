# Klavye bulguları (Akko 5075B Plus, ID 1165, firmware V102)

Gerçek klavyede ya da firmware dökümünde doğrulanan, uygulamanın dayandığı bilgiler.
Tam protokol notu `akko-5075b-plus-rgb` skill'inde (`references/protokol.md`); burası bu projede öğrenilenlerin özeti.

## Canlı yollar (firmware dökümüyle doğrulandı, Aralık 2026)
- **0x0D (çubuklar):** klavye yalnızca mod 20 ya da 22'deyken dinler. Kablolu bağlantıda paketin 8..39. baytları
  (32 bant seviyesi) olduğu gibi kopyalanır; başlıktaki diğer baytlara bakılmaz. Sütun ya da tuş başına renk alanı yok.
  Seviye kablolu yolda kırpılmaz: 0..6 dışını göndermek titreme yapar, uygulama kırpar.
  Kablosuz bağlantıda aynı veri parçalanıp yarım baytlarla (0..6) taşınır; yeni bir yetenek değil.
- **0x0E (tek renk):** yalnızca mod 21'deyken; paketten yalnızca R, G, B okunur (4. bayt kullanılmaz).
- USB kayıtlarımızda eksik yok: firmware, bulduğumuzun ötesinde canlı bir yol sunmuyor.

## Müzik modu renk ayarı 2 (0.0.5previewbeta Deneysel testi, gerçek klavye videosu)
Ayar: `07 14 04 04 02 B4 B4 B4` (Dik, renk bayrağı 2).
- **Çubuğun içindeki tuşlar kırmızı, dışındaki bütün tuşlar yeşil yanar.** Sönük tuş kalmaz.
- Merdiven: her sütunun alt kısmı merdiven şeklinde kırmızı, üstü yeşil. Hepsi 6: bütün klavye kırmızı.
  Hepsi 2: en alttaki iki satır kırmızı, gerisi yeşil.
- Renk yüksekliğe göre değişmiyor; tuşun çubuğun içinde mi dışında mı olduğuna bağlı.
- Verilen RGB (gri 180,180,180) kullanılmadı; renkler büyük ihtimalle sabit (başka RGB ile denenmedi).
- Kullanım: iki renkli göstergeler (zamanlayıcı, CPU), "kırmızı çubuk, yeşil zemin" renk seçeneği.

## Müzik modu Ayrı alt modu (seçenek 0x1_, 0.0.5previewbeta Deneysel testi, gerçek klavye videosu)
Ayar: `07 14 04 04 14 00 FF 00` (Ayrı, yeşil). Bantlar Kesişme'deki gibi: 6 satır, satır başına 2 bant, bant 0-1 üst satır.
- **Her satır ortadan iki yana doğru açılır** (Kesişme'de soldan sağa doluyordu).
- Merdiven (ilk bant üst satırda 1, her satırda 1 artarak 6'ya): üst satır boş, aşağı indikçe yanan bölge iki yana
  genişler; klavyede ortalanmış bir piramit çıkar.
- Yalnızca ilk bant 6 ya da yalnızca ikinci bant 6: ikisinde de yaklaşık aynı orta bölge (kabaca 2 ile Backspace arası).
- İki bant birden 6: satırlar neredeyse uçtan uca yanar.
- Henüz ölçülmedi: seviye başına tam kaç tuş eklendiği, iki bandın sağ ve sol yarıya mı ayrıldığı.
- Kullanım: ortadan yayılan nabız/yankı, ortalanmış ses göstergesi, piramit animasyonu.

## Matrix yağmuru (0.0.5previewbeta, gerçek klavye videosu)
Sütun bir anda tepeye kadar yanıp üst ucu aşağı inerek sönüyor; videoda akıp düşüyormuş gibi göründü.

## Analiz oturumundan, 19 Aralık 2026
Kaynak: firmware analiz oturumunun özeti (sharkfin v0.13.6, YC3121 veri sayfası). Gerçek klavyede bu projede denenmedi.
- **Zamanlama:** iki rapor arasında en az ~12 ms bırak. 30 fps (33 ms) sorun değil; aynı karede birden çok paket
  (ör. 0x07 ardından 0x0D) gidiyorsa araya bekleme koy.
- **Uyku:** canlı mod uykudan ve USB sıfırlamasından sağ çıkıyor, uyanınca son kare geri geliyor. Uygulama uykuya
  geçerken ve kapanırken eski ayarı geri yüklemeli, açılışta/uyanışta tam kare göndermeli. (Uygulamada: uykuya
  geçerken eski ışık geri yüklenir, uyanınca yeniden bağlanıp tam kare gönderilir; raporlar arası en az 12 ms.)
- **Userpic (0x0C):** art arda yüklemeler kontrol uç noktasını kilitliyor, yeniden açmak düzeltmiyor. 0x8C eski veri
  döndürüyor: userpic yalnız yazılır, kullanıcının deseni yedeklenemez. Uygulama 0x0C/0x8C kullanmıyor.
- **Doğrulanmamış opcode'lar** (sharkfin listesi: 0x02 fabrika sıfırlama, 0x05 profil, 0x06 seçenekler, 0x12 uyku,
  0x13/0x15 tek tuş...): gönderilmez, uygulamaya eklenmez. Canlı akış komutu yine yok.
- **Donanım:** çip Yichip YC3121. Fn+E/R/T Bluetooth 1–3, Fn+Y 2.4G, Fn+U kablolu; hiçbiri kurtarma modu değil.
  keeberry (WB32 çipli 5075B için) bu klavyeye uymaz, önerilmez. Tuş tuş canlı RGB için yol yok; yamalı firmware
  yüklenmeyecek.

## Analiz oturumundan, 19 Aralık 2026 (ikinci özet: 0x12, mod 25, komut dağıtıcısı; firmware koduyla)
- **0x12 uyku sürelerini ayarlar**, animasyon komutu değil: bayt 8..15 dört adet 16 bitlik uyku değeri olarak ayarlara
  yazılır, 0x92 geri okur. Asla kullanılmaz. Eski "39 karelik animasyon yükleme" denemesi uyku ayarlarını bozmuş
  olabilir; klavyenin uyku davranışı tuhafsa Cloud Driver'da uyku süresini yeniden seçmek düzeltir.
- **Mod 25 firmware'de yok:** çizim yalnızca mod 1..24'ü tanır; 0 ve 25+ hiçbir şey çizmez. 0x07 mod numarasını
  denetlemeden kalıcı belleğe yazar, yani 25+ gönderilirse klavye karanlık kalır ve bu kalıcı olur. Uygulama 25'i
  göstermez ve göndermez.
- **Kablolu komut dağıtıcısının işlediği komutlar:** 0x02, 0x04–0x0E, 0x10–0x17, 0x7E, 0x7F, 0x80, 0x82–0x92
  (0x8D, 0x8E hariç), 0x97. Diğerleri (0x0F, 0x18–0x7D, 0x98–0xFF) yok sayılır. Yasak liste aynı: 0x7F, 0xAC, 0x2C, 0x30.
- Uygulamanın kullandığı komutlar: 0x07, 0x87, 0x0D, 0x0E. 0x12 ya da mod 25 kodda yok (yalnızca eski bir yorumda geçiyor).
- sharkfin bu klavyeyi (1165) tanımıyor; tanıma sırasında gönderdiği 0x89/0x8A/0x91/0x92/0x97 yalnızca okuma. Kullanılmayacak.

## Analiz oturumundan, 19 Aralık 2026 (yan ışık 0x08, Fn kısayolları; firmware ve Cloud Driver kodundan, KLAVYEDE DENENMEDİ)
- **Yan ışık yazma:** `08 mod hız parlaklık seçenek R G B ck8` (0x07 düzeni, sağlama bayt 8). **Okuma:** 0x88, yanıt bayt 1..7.
  - Modlar: 0 Kapalı, 1 Her Zaman Açık, 2 Nefes, 3 Neon, 4 Dalga, 5 Sabit Akış. Hız 0..4 (yönü doğrulanmadı), parlaklık 0..4.
  - Seçenek: alt yarı 7 Işıltı / 8 verilen RGB; üst yarı alt mod (Dalga sağ 0, sol 1, aşağı 2, yukarı 3; Sabit Akış zikzak 0, geri dön 1).
  - Fabrika ayarı `04 03 04 07 FF FF FF`.
  - **0x08 kalıcı belleğe yazar** (uyku süreleriyle aynı blok): yalnız ayar değişince, animasyonda asla. Canlı yol bilinmiyor.
  - Uygulamaya eklenirse: önce 0x88 ile eski ayar okunup saklanır, ilk deneme tek yazmalı ve kullanıcı onaylı.
- **Fn kısayolları (kalıcı, uygulama dışında değişebilir):** yan ışık Fn+sol Ctrl mod, Fn+Z parlaklık, Fn+X hız,
  Fn+sol Alt renk. Ana ışık Fn+yukarı/aşağı parlaklık, Fn+=/- hız; efekt grupları Home 1,5,8,7,18 · PgUp 6,3,4,24,11 ·
  PgDn 16,19,9,14,12 · End 2,23,10,17,15. Fn+F9..F12 tuş profili 1–4.
- **0x12 (uyku süreleri):** sıfır denetimi yok, 0 hemen uyku olabilir. Uygulama göndermez.
- Uygulamada: Ayarlar > Deneysel > Yan ışık testi (eski ayar 0x88 ile okunur, 10 sn mavi Her Zaman Açık, eski ayar geri
  yazılır; erken durdurma, uyku ve kapanışta da geri yazılır; toplam 2 yazma).
- **Gerçek klavyede doğrulandı (0.0.6previewbeta):** 0x88 okuma çalıştı; `08 01 02 04 08 00 00 FF` ile yan ışık maviye
  döndü ve sürekli yandı; eski ayarı geri yazmak yan ışığı eski haline getirdi. Hız yönü ve diğer modlar henüz denenmedi.

## Analiz oturumundan, 19 Aralık 2026 (LED_STREAM v5rc adayı ve kablosuz; yalnızca dosya ve emülasyon)
- **v5rc** tuş tuş canlı RGB yaması (0x0F), v4'ün yerini alan aday. Klavyeye YÜKLENMEDİ, yükleme önerilmiyor; gerçek
  çipte doğrulanmış kurtarma yolu yok. Stok firmware (V102) 0x0F'i yok sayar: uygulamada 0x0F yok ve varsayılan olmayacak.
  Çalışan yollar yine 0x0D (çubuk), 0x0E (tek renk), 0x07 (mod).
- Paket (yalnızca ileride v5rc yüklenirse): `0F bas adet canli 00 00 00 ck7` + adet×RGB; hücre = satır*21 + sütun
  (satır 0..5, sütun 0..16), adet ≤ 18, canli bit0 1 AÇ / 0 KAPAT, tam kare 7 paket. Kurallar: AÇ'tan sonra ilk kareyi
  iki kez gönder; uyanınca kareyi yeniden gönder; çıkarken KAPAT; klavye beklenmedik yeniden başlarsa 0x0F'i kendiliğinden
  yeniden gönderme; canlı modda yan ışık ve tuş tepkisi efektleri durur; sütun 16 sütun 15'in rengini gösterir.
- **Kablosuz (2.4G, Bluetooth):** komutlar USB ile aynı işleyiciye gidiyor; 0x07 ve 0x0E emülasyonda çalıştı. 0x0D
  kablosuzda farklı biçim: `0D` + 11 bayt, bayt başına iki seviye. Bu biçim kabloyla gönderilmez (kablolu yol kırpmaz).
  Alıcının USB kimliği ve aktarımı bilinmiyor: uygulama yalnızca kabloyu destekler (zaten yalnızca 3151:4015 arar).
- **Asla gönderilmez:** 7F, AC, 2C, 30 ve Bluetooth alt komutu `AA A5 5A A5 5A` (flash siler). Uygulamada hiçbiri yok.
- Uygulamada: Ayarlar > Genel > Yan ışık (mod, Dalga/Sabit Akış yönü, Işıltı/renk, hız, parlaklık, fabrika ayarı).
  Bağlanınca 0x88 ile okunur; seçimler 0,5 sn beklenip birleştirilir, en fazla saniyede bir 0x08 yazılır; aynı ayar
  yeniden yazılmaz. Kalıcıdır, uygulama kapanınca geri alınmaz. Hızın yönü ana ışıktaki gibi ters varsayıldı
  (ekranda 4 = klavyeye 0); doğrulanmadı.

## Güne Açan Çiçekler gizli alt modları
- Mod 12 (Cloud Driver'da LineWave): Cloud Driver kodu alt mod 0 = sağ, 1 = sol tanımlıyor; klavyenin listesinde yok.
- Işıltı ile denendi (`07 0C 02 04 07/17 ...`): yön farkı seçilemedi, Işıltıda tuşlar ayrı ayrı yanıp sönüyor.
- Kullanıcı gözlemi: tek renkte bilinen hâl (alt mod 0) soldan sağa kayıyor.
- Uygulamaya alt mod olarak eklendi: 0 "Sağa doğru", 1 "Sola doğru". Alt mod 1 tek renkte klavyede henüz gözlenmedi.

## Ayrı alt moduyla şekil çizme denemesi (0.0.7previewbeta, iptal edildi)
Kalp atışı ve DNA efektleri müzik modunun Ayrı alt modunu kullandı (`07 14 04 04 14 R G B`, satır başına 2 bant).
Kullanıcı ikisini de iptal etti; kod kaldırıldı. Öğrenilenler (gerçek klavye fotoğrafları):
- Satır seviyeleri `4 6 6 4 2 1` (iki bant aynı değerle): kalp elmasa benzedi.
- `4 5 4 3 1 0` (iki bant aynı değerle): neredeyse bütün klavye yandı (F1–F12, rakam, Q, A sıraları uçtan uca,
  Shift sırası geniş). İki bant birlikte çok geniş açıyor.
- Tek bant `3 4 4 3 2 0` denendi; sonuç gözlenmeden iptal edildi. Seviye başına kaç tuş açıldığı hâlâ ölçülmedi.
- Satır ortadan tek parça açıldığı için çentikli şekiller (kalbin üstü) çizilemez.

## Analiz oturumundan, 23 Aralık 2026 (Eclypse arayüzü için: profil, tuş ataması, userpic, matris)
Etiketler: [K] gerçek klavyede görüldü, [E] firmware kodu/emülatör (klavyede DENENMEDİ), [S] yalnız sharkfin belgesi.
- **Profil, tuş ataması, Fn, makro, seçenek komutlarının hiçbiri gerçek klavyede denenmedi.** Profiles ekranı önce
  uygulamanın kendi ışık profilleri olsun; klavye profili ve tuş ataması kapalı/deneysel. Yazan komutların hepsi flash'a
  yazar: sürgü hareketinde değil, bırakınca.
- **Profil [E]:** 4 profil (0..3, klavyede Fn+F9..F12); 4..7 kullanılmaz. Oku `85 ..` → b[1]. Seç `05 p ..` (flash'a yazar;
  sınır denetimi yok, 0..3 dışı reddedilmeli).
- **Tuş yuvası:** `yuva = sütun×6 + satır` (0..125), 4 bayt. Okuma (flash'a yazmaz): `89 profil sayfa` (0..7, 16 yuva/sayfa),
  Fn `90 katman sayfa`, makro `8B`. Yazma: tek tuş `13 profil yuva .. ck7` + b[8..11] (profil baytı YOK SAYILIR, etkin
  profile yazar), Fn `15`. Toplu `09`/`10` yerine `13` yeğlenir. Sayfa sınırlarını uygulama korur (09/10: ≤8, 0C: ≤6, 16: ≤4).
  Makro 0..49 (50 userpic'i bozar). Yazmadan önce `89` ile yedek; geri alma = yedeği aynı profilde `13` ile geri yazmak (denenmedi).
  Değerler: `00 00 HID 00` normal, `00 00 E0..E7 00` değiştirici, `03 00 lo hi` medya, `0A 01 00 00` Fn.
  Makro olay biçimi çözülmedi: makro düzenleyici yok.
- **Userpic 0x0C [K]:** kalıcı; `0C 00 80 01 sayfa 00 00 ck7` + 56 bayt, sayfa 0..6 (6 gelince yazılır), 128 yuva × RGB
  (yuva = sütun×6 + satır), 384 baytlık akış 56'şar bölünür, son sayfada 48 bayt + 8 sıfır. Mod 13 ile gösterilir; önce mod 13,
  seçenek üst yarısı 0 (desen yuvası 0), ayar otursun, sonra yükle. Kurallar: yalnız "Uygula" ile tek yükleme, desen aynıysa
  gönderme, yüklemeler arası ≥10 sn, sayfalar arası ~100 ms. Animasyon/önizleme/sürgü için asla. 0x8C ne doğrulama ne yedek;
  desen uygulamada saklanır. Yazma ömrü bilinmiyor.
- **Matris ISO UK [E] (W=14 ve #=81 [K]):** satır 0..5, sütun 0..14.
  r0: Esc F1..F12 Del Topuz(14) · r1: ` 1..0 - = Backspace(13) Home · r2: Tab Q..P [ ] Enter(13) PgUp ·
  r3: Caps A..L ; ' (12 yok) #(13) PgDn · r4: LShift \(1) Z..M , . / RShift(12) Up End ·
  r5: LCtrl(0) LWin(2) LAlt(3) Space(6) RAlt(8) Fn(9) RCtrl(11) Left Down Right (1,4,5,7,10 yok). Topuzun LED'i bilinmiyor.
  0x0D canlı çubuk bantları bu sütunlarla aynı değil.
- **Asla gönderme listesine ekle:** 0x02 (fabrika sıfırlama; yalnız açık istek + onayla), 0x0B, 0x0A, 0x06. 0x07'de mod ≤24.
  0x05/09/10/13/15/16 yasak değil ama klavyede denenene kadar yazma kapalı; ilk deneme salt okuma (85/89/90).
- sharkfin GPL-3.0: kod kopyalanmaz, yalnız fikir.
