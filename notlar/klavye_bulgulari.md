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
