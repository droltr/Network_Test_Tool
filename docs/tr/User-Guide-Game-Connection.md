# Oyun bağlantısı

Oynadığınız Valve sunucusunu bulur ve ona giden yolda gecikmenin, takılmanın (rubber-banding) veya paket kaybının
**nereden** geldiğini gösterir: ev ağınızdan, internet sağlayıcınızdan,
sağlayıcınız ile Valve arasındaki ağlardan ya da Valve'in kendi sunucu ağından.

Sayfa üç adımdan oluşur. 1. veya 2. adım sunucuyu seçer; 3. adım ona giden yolu ölçer.

## Oyunu seçme

Sayfanın üstündeki **Oyun** listesi Counter-Strike 2, Dota 2 ve Deadlock seçeneklerini sunar. Seçim
hatırlanır ve bir bulma, tarama veya tanılama çalışırken değiştirilemez. Seçimi değiştirmek,
önceki oyunun sunucusunu, taramasını ve tanılamasını temizler, çünkü bunlar o oyuna aittir.

- **Counter-Strike 2** doğrulanmış profildir: gerçek bir maçta denetlendi.
- **Dota 2** ve **Deadlock** **Deneysel** olarak işaretlidir. Sunucu listesi Steam'den o oyun için
  gelir, ancak uygulamanın bunlar için kullandığı tick hızı ve işlem adı gerçek bir
  maçta doğrulanmadı. Bu nedenle bulma ve "Ara" değerleri onlar için yanlış olabilir ve oyun
  çalışıyor olarak bulunmayabilir. Tarama ve yol tanılaması yalnızca Valve'in aktarma sunucularına ve yönlendiricilerine ping atar,
  bu yüzden bu iki değere bağlı değildir.
- Aşağıdaki tablodaki ara sınırı oyunun tick hızını izler, bu yüzden oyuna göre değişir.
- Her oyunun kendi aktarma sunucusu listesi vardır; bu liste tarama veya bulma sırasında Steam'den indirilir ve
  oyun başına ayrı bir önbellek dosyasında tutulur (bkz. [Gizlilik ve güvenlik](Security.md)).

Bu sayfanın geri kalanı Counter-Strike 2'yi anlatır; diğer oyunlar aynı şekilde çalışır.

## Valve Anti-Cheat ile güvenli

Sayfa, hile gibi görünemeyecek şekilde yapılmıştır:

- Yalnızca Windows ağ tablolarını (hangi programın hangi ağ portuna sahip olduğu, `netstat`'ın
  gösterdiği aynı liste) ve ağ kartından geçen paketlerin başlıklarını pasif olarak okur.
- Oyun işlemini, belleğini, dosyalarını, konsolunu veya günlüklerini asla açmaz, okumaz veya değiştirmez
  ve Steam veya Counter-Strike 2 klasörlerine asla yazmaz.
- Oyunun üzerine hiçbir şey çizmez, kısayol tuşu veya klavye kancası kullanmaz ve ekran görüntüsü almaz.
- Oyun trafiğini asla engellemez, geciktirmez veya başka yola yönlendirmez. Kendi yoklamaları, oyun
  trafiğinin yanında gönderilen sıradan ping'ler ve bir traceroute'tur.

## 1 · Oyununuz

Kart, seçilen oyunun çalışıp çalışmadığını gösterir. Sayfayı açtığınızda denetlenir;
**Yenile** yeniden denetler.

**Sunucuyu bul** bir maçtayken çalışır:

1. Windows yönetici izni ister (bir UAC istemi). Paket başlıklarını okumak bunu
   gerektirir; Windows normal programların ağ trafiğini izlemesine izin vermez. Reddederseniz
   hiçbir şey olmaz ve sayfa bunu size söyler.
2. Uygulama 10 saniye boyunca oyunun ağ portlarına gelen paketleri izler ve
   bunların çoğunu gönderen adresi seçer: maç sunucusu odur.
3. Sunucu adresini ve portunu, ait olduğu Valve konumunu (örneğin
   *Vienna (Austria)*) ve oyun akışının ne kadar kararlı olduğunu gösterir:

| Değer | Anlamı |
|---|---|
| Gelen / sn | Sunucudan gelen saniye başına güncelleme patlamaları. |
| Beklenen / sn | Her şey yolundayken sunucunun gönderdiği (Counter-Strike 2 için 64). |
| En uzun ara | İki güncelleme arasındaki en uzun duraklama. Counter-Strike 2 için 40 ms üzeri hissedilir. |
| Ara > 40 ms | 10 saniye içinde oyunun ara sınırından uzun kaç duraklama olduğu. Başlık seçilen oyunun sınırını gösterir; Counter-Strike 2 için 40 ms'dir. |

Adresin yanındaki etiket bunu özetler: **Akıcı**, **Takılmalar** (birkaç geç güncelleme veya
biraz düşük hız) veya **Kararsız** (çok daha düşük hız veya uzun duraklamalar).

Bulma yalnızca Windows'ta çalışır. Linux ve macOS'ta düğme bunun yerine bir ileti gösterir;
2. ve 3. adım orada yine de çalışır.

## 2 · Oyun çalışmıyor mu? Valve sunucularını tarayın

**Valve sunucularını tara**, Valve'in herkese açık sunucu listesini yükler ve her konuma yaklaşık
20 saniye ping atar. Yönetici izni gerekmez. Tablo önce kayba, sonra
ortalama gecikmeye göre sıralanır; böylece en iyi konum üstte olur. Yol tanılamasının hedefi yapmak için
bir satırda **Kullan**'a basın.

Önceden bildiğiniz bir sunucu adresini de yazabilirsiniz (örneğin bir topluluk sunucusunun
oyun konsolundan) ve **Adresi kullan**'a basabilirsiniz.

## 3 · Yol tanılaması

1. Ne kadar ölçüleceğini seçin: 2, 5 veya 10 dakika. Daha uzun çalıştırmalar yalnızca ara sıra
   görülen sorunları yakalar. Çalışırken oynayın; böylece sorunun ortaya çıkma şansı olur.
2. **Tanılamayı başlat**'a basın. Uygulama önce sunucuya giden yolu izler (bu yaklaşık
   25 saniye sürebilir), ardından yoldaki her atlamaya saniyede bir ping atar. Tablo her turda güncellenir:

| Sütun | Anlamı |
|---|---|
| Atlama | Yoldaki konum; 1 genellikle yönlendiricinizdir. |
| Adres | Yanıt veren yönlendirici. `* yanıt yok` = izleme sırasında bu atlamada hiçbir yönlendirici yanıt vermedi. |
| Sahip / ASN | Yönlendiricinin sahibi olan ağ: sağlayıcınız, bir geçiş operatörü veya Valve. |
| Kayıp % | Bu atlamaya atılan ve yanıt alamayan ping'ler. `ping yanıtı yok` = yönlendirici trafiği iletir ama ping'lere kendisi hiç yanıt vermez; bu normaldir. |
| Ort., p95 | Ortalama gecikme ve yanıtların %95'inin altında kaldığı gecikme. |
| Jitter | Gecikmenin bir ping'den sonrakine ne kadar sıçradığı. |

3. **Durdur** çalıştırmayı erken bitirir; o ana kadar ölçülenler için yine de bir sonuç çıkar.

## Sonucu okuma

Çalıştırma bittiğinde bir başlık, sunucuya giden paket kaybının yolun hangi bölümünde başladığını belirtir.
Bu, kayba dayanır; gecikme ve jitter, sizin değerlendirmeniz için tabloda gösterilir.

| Sonuç | Ne anlama gelir | Ne yapabilirsiniz |
|---|---|---|
| Dikkate değer paket kaybı yok | Ölçüm sırasında sunucuya atılan ping'lerin %1'inden azı kayboldu. | Kalan sorunlar sunucu tarafında veya oyunun kendisindedir. |
| Ev ağınız | Kayıp zaten yönlendiricinizde veya kendi bağlantınızda başlıyor. | Wi-Fi yerine kablo kullanın, yönlendiriciyi yeniden başlatın, indirme yapan diğer cihazları kontrol edin. |
| İnternet sağlayıcınız | Sorun sağlayıcınızın ağının içinde başlıyor. | Raporu kaydedin ve sağlayıcınıza gönderin. |
| Sağlayıcınız ile Valve arasında | Aralarındaki bir geçiş ağı. | Genellikle geçicidir; sağlayıcınız bazen bunu dolaşacak bir yol bulabilir. Onlara bildirin. |
| Valve sunucusu / ağı | Yalnızca Valve'in kendi atlamaları sorunu gösteriyor. | Başka bir sunucu konumu deneyin; sizin tarafınızda bunu çözecek bir şey yok. |
| Sonuçsuz | Yol değerlendirilemedi: sunucu ping'lere yanıt vermiyor, çok az yoklama yapıldı veya hiçbir atlama yanıt vermedi. | **Sunucuyu bul**'dan gelen oyun akışı sayılarına (hız, en uzun ara, 40 ms üzeri aralar) güvenin veya daha uzun bir tanılama çalıştırın. |

Sorunun başladığı atlama tabloda vurgulanır.

**Yalnızca orta bir atlamadaki kayıp bir sorun değildir.** Birçok yönlendirici ping'lere
yalnızca daha iyi bir işi olmadığında yanıt verir ve yük altında bunları yok sayar; yine de oyun
trafiğinizi tam hızla iletmeye devam eder. Böyle bir kayıp tabloda görünür ama sonraki
atlamalarda devam etmez. Yalnızca bir atlamada başlayıp son atlamaya (sunucuya) kadar devam eden kayıp
oyununuza ulaşır ve sonuç için yalnızca o kullanılır.

## Raporu kaydetme

**Raporu kaydet** (sağ üstte), aynı ada sahip üç dosya yazar,
`game-connection-<date>-<time>`, Ağ sağlığı sayfasının günlükleri için kullandığı klasöre
(varsayılan olarak `Documents/network-test-tool`):

| Dosya | Ne işe yarar |
|---|---|
| `.html` | Okunacak ve paylaşılacak rapor (aşağıya bakın). |
| `.md` | Aynı bulgular düz metin olarak, olduğu gibi okunabilir. |
| `.json` | Bulma ve sunucu taraması dahil tüm ölçümler; araçlar ve yapay zekâ asistanları için. |

Sayfa ardından dosya adlarını gösterir. **Raporu aç** HTML raporunu tarayıcınızda açar;
**Rapor klasörünü aç** klasörü açar.

### HTML raporu

Şu bölümleri içeren tek bir sayfa:

- **Sonuç**: sorun alanının renginde sonuç, ne kadar süre ve kaç kez
  ölçüldüğüyle birlikte.
- **Temel bilgiler**: sunucu, Valve konumu, internet sağlayıcınız ve sunucunun
  kaybı ile gecikmesi.
- **Zaman çizelgesi**: çalıştırma sırasında olanlar ve bulma aynı sunucuyu
  bulduysa bulma.
- **Zaman içinde kayıp**: sunucu, yönlendiriciniz, kaybın başladığı atlama
  ve her karşılaştırma sunucusu için şeritler; ping'lerin ne zaman kaybolduğunu gösterir. Her kare bir ping'tir; uzun
  çalıştırmalarda birkaç ping bir kareyi paylaşır (şerit başına en fazla 120 kare).
- **Sunucuya giden yol**: sahipleri, kaybı ve gecikmesiyle atlama tablosu.
- **Valve aktarma taraması**: bir tarama yaptıysanız tarama sonuçları.
- **Bildiklerimiz, bilmediklerimiz**: hangi sonuçların ölçüldüğü ve hangilerinin ölçülmediği (örneğin
  ping'e yanıt vermeyen yönlendiriciler).
- **Sonraki adımlar**: bu sonuç için ne yapılacağı ve hangi ham dosyaların rapora ait olduğu.

Bulma sonuçları (port ve oyun akışı sayıları) yalnızca **Sunucuyu bul**, tanılanan adresin
tam kendisini bulduysa dahil edilir; tarama ise yalnızca tanılama başlamadan önce yapıldıysa dahil edilir. Sonradan yapılan bir bulma veya
tarama hiçbir zaman daha önceki bir rapora girmez.

**Karşılaştırma sunucuları.** Tanılamadan önce **Valve sunucularını tara**'yı çalıştırdıysanız,
taramadaki en iyi bir veya iki diğer Valve konumuna hedefle aynı turlarda ping atılır.
Yalnızca raporda görünürler; böylece kaybın sunucunuza özgü mü yoksa diğer Valve
konumlarını da mı etkilediğini görebilirsiniz.

Sayfa çevrimdışı çalışan tek bir dosyadır: betik yok, internetten hiçbir şey yüklenmez
ve sisteminizin açık veya koyu moduna uyar. Olduğu gibi e-postayla gönderin veya bir
destek talebine ekleyin ya da tarayıcıdan yazdırın (veya PDF olarak kaydedin); yazdırma
düzeni bölümleri bir arada tutar.

Bulma sonucu, sunucu taraması ve son tanılama, **Yapay zekâya sor**'un hazırladığı
pakete de dahil edilir.

## Sorun giderme

- **Sunucuyu bul iznin reddedildiğini söylüyor.** Yeniden basın ve Windows isteminde **Evet**'i seçin.
  İzin vermezseniz bunun yerine **Valve sunucularını tara**'yı kullanın.
- **"No incoming game traffic was seen."** Menüdeydiniz veya turlar arasındaydınız. Bir maça girin ve
  oynarken yeniden deneyin.
- **"Another packet capture (pktmon) is already in use."** Bulma, Windows'un yerleşik
  paket izleyicisini (`pktmon`) kullanır; tüm sistem için yalnızca bir yakalaması ve bir süzgeç listesi vardır.
  Başka bir yakalama çalışıyorsa veya pktmon süzgeçleri zaten kurulmuşsa (sizin ya da
  başka bir araç tarafından), Sunucuyu bul başlamayı reddeder ve onlara dokunmaz. Artık gerekmiyorsa
  o yakalamayı durdurun veya süzgeçleri kendiniz kaldırın (yönetici terminalinde `pktmon stop`, `pktmon filter remove`),
  ardından yeniden deneyin. Sunucuyu bul yalnızca kendi eklediği süzgeci kaldırır.
- **Tanılama "Tracing the route…" aşamasında kalıyor.** İzleme, yanıt vermeyen yönlendiricileri
  bekler; yoklama başlamadan önce yaklaşık 25 saniye sürebilir.
- **Birçok atlama `ping yanıtı yok` veya `* yanıt yok` gösteriyor.** O yönlendiriciler ping'leri yok sayar. Sonraki atlamalar ve sunucu
  yanıt verdiği sürece oyununuzu etkilemez.

- **Taramada bir Valve konumu "Yanıt yok" gösteriyor.** O aktarma sunucusu ping'lerin hiçbirine yanıt vermedi;
  birçok aktarma sunucusu ping'i süzer. Bu, bağlantınızdaki paket kaybı değildir; bu yüzden sıralamaya ve en iyi konum
  seçimine katılmaz. Tüm konumlar "Yanıt yok" gösteriyorsa büyük olasılıkla bir güvenlik duvarı yoklamaları engelliyor
  ya da bağlantı yok. Kısmi kayıp (bazı yanıtlar eksik) gerçek kayıptır ve yüzde olarak gösterilmeye devam eder.
