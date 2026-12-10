# Ofis uygulamaları

**Microsoft 365, Teams ve Zoom** sorunlarının nereden kaynaklandığını bulur: Wi-Fi'nizden, yerel
ağdan ve yönlendiriciden, internet sağlayıcınızdan, şirket ağından (VPN, proxy, güvenlik duvarı)
ya da hizmetin kendisinden. Bilgisayarınızda hiçbir şey değiştirilmez; sayfa yalnızca ölçüm yapar.

Sayfada iki işlem vardır: "şu anda bir sorun var" durumları için bir **hızlı kontrol** ve gelip
giden sorunlar için bir **toplantı kaydı**.

## Kuruluş alan adı (isteğe bağlı)

Şirketinizin Microsoft 365 adı, örneğin `contoso` veya `contoso.sharepoint.com`. Girdiğinizde
SharePoint siteniz (`<name>.sharepoint.com`) ve OneDrive'ınız (`<name>-my.sharepoint.com`)
kontrollere eklenir. Girmezseniz bu iki kontrol çalıştırılmaz ve HTML raporu bunları test
edilmedi olarak listeler. Ad yalnızca bu bilgisayara kaydedilir. Geçersiz bir ad, hiçbir şey
başlamadan önce reddedilir.

Alanın altında sayfa bağlantıyı gösterir: `Bağlantı: Wi-Fi · Wi-Fi de kontrol ediliyor` veya
`Bağlantı: Ethernet (kablo)`. Kablolu bağlantıda Wi-Fi kartında **Kullanılmıyor** rozeti ve
"Bu bilgisayar ağ kablosuna bağlı, bu yüzden Wi-Fi yolun parçası değil." notu görünür.

## Hızlı kontrol

Yaklaşık 10 ila 30 saniye sürer (yönlendirici ping yanıtlamazsa daha uzun). **Hızlı kontrolü çalıştır** şunları ölçer:

- Wi-Fi bağlantısı (sinyal, bant, kanal, bağlantı hızı, kanalın ne kadar kalabalık olduğu);
- yönlendiricinize ve internete 20 ping, her 0,5 saniyede bir (1.1.1.1 veya 1.1.1.1 yanıt
  vermezse 8.8.8.8);
- `login.microsoftonline.com` için bir ad sorgusu, sisteminiz üzerinden ve DNS sunucunuza karşı;
- Ağ sağlığı taramasının kontrolleri (bağdaştırıcılar, rotalar, DNS, proxy vb.;
  bkz. [Ağ sağlığı](User-Guide-Network-Health.md));
- her Microsoft 365, Teams ve Zoom adresi bir kez (aşağıdaki tabloya bakın);
- Teams medya aktarma sunucusuna 20 STUN yoklaması; Teams görüşme yolunu böyle kontrol eder.

**Durdur** işlemi erken bitirir; sonuçlar bu durumda kısmi olarak işaretlenir.

## Toplantı kaydet

Görüşmeden önce başlatın, görüşmeden sonra durdurun. Etiket (örneğin "haftalık ekip görüşmesi")
isteğe bağlıdır. **Kaydı başlat** düğmesine tıklayın; düğmenin adı **Kaydı durdur** olur. Sayfa
saniyede bir yönlendiricinize ve internete ping atar, Teams medya aktarma sunucusuna bir STUN
yoklaması gönderir ve Wi-Fi durumunu okur. Her 60 saniyede bir hizmet kontrollerini yineler.

Kayıt sürerken canlı görünümde beş değer gösterilir: **Wi-Fi sinyali**, **Yönlendirici**,
**İnternet** (her hedefin gecikmesi ve kaybı), **Görüşme aktarıcıları** ve **Kesintiler**. **Kesinti**,
art arda kaybolan iki veya daha fazla yoklamadır. **Olaylar** tablosu her olayı saati, ne olduğu
ve katmanıyla listeler: erişim noktaları arasında dolaşımlar, bağlantı kopmaları, sinyal düşüşleri,
bağlantı hızı düşüşleri, kesintiler, hizmet hataları ve düzelmeler (örneğin sinyalin düzelmesi
veya yeniden bağlanma).

Zaman çizelgesi ve zaman içindeki kayıp şeritleri (her hedef için bir tane) sayfada yoktur. Bunlar,
**Raporu aç** düğmesinin kaydedip açtığı HTML raporundadır. Durdurduktan sonra sayfa sonucu, kartları,
**Aynı anda olanlar** kartını (bir Wi-Fi olayıyla veya zayıf bir sinyalle 5 saniye içinde örtüşen
kesintiler ve kayıplar) ve bulguları gösterir. Rapor en fazla son 8 saati kapsar; daha eski örnekler
yalnızca CSV günlüğünde kalır. Kayıt sürerken hızlı kontrol ve kuruluş alanı kilitlenir; böylece aynı
anda yalnızca bir ölçüm çalışır.

Kayıt sürerken uygulamayı kapatırsanız kayıt durdurulur ve rapor dosyaları sizin için kaydedilir.

## Neler yoklanır

| Kontrol | Ne yapar |
|---|---|
| DNS | Bir ad sorgusu. |
| TCP | Porta bir bağlantı denemesi. |
| TLS | Bir güvenli el sıkışma; hiçbir istek gönderilmez. |
| HTTPS | Herkese açık bir sayfanın sistem proxy'si üzerinden bir GET isteği. Yanıt gövdesi okunmaz ve hiçbir yerde oturum açılmaz. |
| STUN (UDP) | 20 baytlık bir STUN Binding Request; görüşme yolunu test etmenin standart yolu. |

| Hizmet | Sunucular |
|---|---|
| Microsoft 365 | `login.microsoftonline.com`, `outlook.office365.com`, `microsoft.sharepoint.com`, `oneclient.sfx.ms`, `www.microsoft365.com`; kuruluş alan adıyla ayrıca `<name>.sharepoint.com` ve `<name>-my.sharepoint.com` |
| Teams | `teams.microsoft.com`, `teams.cloud.microsoft`, `worldaz.tr.teams.microsoft.com` (medya aktarma sunucusu, UDP 3478 ve TCP 443) |
| Zoom | `zoom.us` (ad, HTTPS, TLS ve TCP/UDP 8801) |

Liste, her kontrol için bir Microsoft veya Zoom kaynağı belirten bir veri dosyasıdır
(`assets/data/office_services.json`).

## Wi-Fi bilgisi

Windows'ta uygulama; ağ adını (SSID), erişim noktasını (BSSID), dBm cinsinden sinyali, bandı,
kanalı, bağlantı hızlarını ve yakındaki erişim noktalarını Windows'un zaten bildiği bilgilerden
okur. Hiçbir zaman bağlanmaz, bağlantıyı kesmez veya tarama başlatmaz. Linux'ta `nmcli` veya `iw`,
macOS'ta `system_profiler` kullanır.

Sinyal (dBm) -70 veya altında bir **Kontrol**, -80 veya altında bir **Sorun** olur. Bağlantı hızı
(alma ve göndermenin yavaş olanı) 24 Mbps altında bir **Kontrol**, 6,5 Mbps veya altında bir **Sorun**
olur. Üç veya daha fazla dolaşım bir **Kontrol**'dür. Bağlantı kopmaları bir veya iki ise
**Kontrol**, üçten itibaren **Sorun** olur.

### Windows konum izni

Windows 11 24H2 ve sonrası, konum erişimi kapalıyken ağ adını, erişim noktasını, bağlantı hızını ve
yakındaki ağları masaüstü uygulamalarından gizler. Sayfa bu durumda bir not gösterir ve Wi-Fi
kartında **Ayrıntılar engelli** yazar. *Ayarlar > Gizlilik ve güvenlik > Konum > Masaüstü
uygulamalarının konumunuza erişmesine izin ver* seçeneğini açın (notta bir **Konum ayarlarını aç**
düğmesi vardır) ve kontrolü yeniden çalıştırın. O zamana kadar dolaşım ve kanal yoğunluğu
kontrol edilemez.

## VPN ve proxy algılama

Sayfa, hangi Microsoft 365 adreslerinin doğrudan bir yol gerektirdiğini bilmek için Microsoft'un herkese açık adres listesini günde en fazla bir kez indirir. Bu mümkün değilse son kaydedilen kopyayı veya uygulamaya yerleşik listeyi kullanır ve rapor hangisinin kullanıldığını belirtir.

Microsoft'un "Optimize" olarak adlandırdığı Microsoft adresleri için (Exchange, SharePoint, Teams
medya aktarma sunucusu) sayfa, trafiği hangi ağ bağdaştırıcısının taşıyacağını ve bunun bir VPN
tüneline benzeyip benzemediğini sisteme sorar. Ayrıca proxy ayarlarını okur ve HTTPS kontrollerinin
bir proxy üzerinden geçip geçmediğini not eder (proxy adresleri kullanıcı adları veya parolalar
olmadan gösterilir). Microsoft bu adreslerin VPN'leri ve proxy'leri atlamasını önerir; bu nedenle
Optimize trafiğinin ikisinden birinden geçmesi şirket ağı bulgusu olarak bildirilir.

## Sonucu okuma

Üstteki başlık, sorunun hangi katmanda olduğunu kısa bir açıklamayla belirtir:

| Katman | Kapsamı |
|---|---|
| Wi-Fi | Zayıf sinyal, yavaş bağlantı, dolaşım, bağlantı kopmaları, kalabalık bir kanal. |
| Yerel ağ / yönlendirici | Bu bilgisayar ile yönlendirici arasındaki kayıp veya gecikme ya da DNS sunucusu yerel ağınızdaysa yavaş veya başarısız ad sorguları. |
| İnternet sağlayıcı | Yönlendiricinin ötesindeki kayıp veya gecikme ya da herkese açık bir DNS sunucusu üzerinden yavaş veya başarısız ad sorguları. |
| Şirket ağı (VPN, proxy, güvenlik duvarı) | Bir VPN veya proxy üzerinden geçen Optimize trafiği, görüşmeler için engellenen UDP, proxy ayarları. |
| Hizmet (Microsoft 365, Teams, Zoom) | Yolun geri kalanı sağlamken başarısız olan bir Microsoft 365, Teams veya Zoom adresi. |
| Bu bilgisayar | Ağ sağlığı taramasının bulguları (bağdaştırıcılar, rotalar, DNS ayarları). |
| Sorun bulunamadı / Sonuçsuz | Ölçülen her şey sağlamdı veya bir şey söylemek için çok az ölçüm yapılabildi. |

Katman adları yukarıdaki etiketlerdir. Başlık, katmanda ölçülmüş bir sorun varsa **Sorun:** ile,
o katmandaki her bulgu bir tahminse **Büyük olasılıkla:** ile başlar. **Sorun bulunamadı** ve
**Sonuçsuz** başlıklarının öneki yoktur.

Başlığın altında:

- Wi-Fi, Yerel ağ, İnternet ve her hizmet için, bir durum ışığı ve temel sayılarla **kartlar**.
  Kontrol satırları saati, `başarısız` veya `test edilmedi` durumunu gösterir.
- Katmana göre gruplanmış **Bulgular**: ne görüldüğü, kanıt ve bir **Çözüm**. Her bulgunun bir
  önem rozeti vardır: **Sorun**, **Kontrol** veya **Bilgi**. **En olası** olarak işaretlenmiş bir
  bulgu, kendisinden önceki bir ölçüm eksik olduğu için en olası katmanı da belirtir. Geçen
  bulgular (**Tamam** rozeti) **Sorun görünmüyor** altında toplanır.
- **Aynı anda olanlar** (kayıtlar): Wi-Fi olaylarıyla örtüşen kesintiler ve kayıplar.

Doğrulanmış bir medya aktarma kontrolü olan her hizmet için (bugün Teams) sayfa, görüşme kalitesini
medya aktarma sunucusuna olan gecikme, jitter ve kayıptan bir MOS değeri (İyi, Orta, Zayıf, Çok
zayıf) olarak tahmin eder. Zoom'un doğrulanmış bir aktarma kontrolü yoktur; bu nedenle MOS değeri
verilmez. Bu yalnızca ağ sayılarından yapılan bir tahmindir (basitleştirilmiş bir ITU-T G.107
modeli); codec, CPU yükü ve ses aygıtları dahil değildir.

Aktarma sunucusuna yoklama gönderildiğinde hizmet kartına şu ek satırlar eklenir: **Görüşme
aktarıcısı RTT**, **Görüşme aktarıcısı jitter**, **Görüşme aktarıcısı kaybı** ve etiketi ile MOS
değerini içeren **Görüşme kalitesi (tahmin)**. Aktarma sunucusu yanıt vermediyse **Görüşme
aktarıcısı** satırında "yanıt yok" yazar.

### Ping yanıtlamayan bir yönlendirici

Birçok yönlendirici ping'i yok sayar. Yönlendirici yanıt vermediği hâlde ötesindeki yol sağlamsa
bu bir sorun değil, bilgidir. Yönlendirici kartında **Ping yanıtı yok** ve "Yönlendirici ping
yanıtlamıyor. Birçok yönlendirici için bu normaldir; ötesindeki yol sorunsuz." notu görünür ve
bulgu **bilgi** olarak etiketlenir. HTML raporu yönlendiriciyi "ping yanıtlamıyor" olarak işaretler,
Markdown raporu da bir yönlendirici notu ekler. Sonuç bunun için yönlendiriciyi veya Wi-Fi'yi
suçlamaz.

### Kayıt sırasında varsayılan ağ geçidi değişir

Kayıt sürerken varsayılan ağ geçidi değişirse (örneğin bir VPN bağlandığında veya bilgisayar başka
bir erişim noktasına geçtiğinde) Yönlendirici kartında **Görülen ağ geçitleri** başlığı altında
adresler sırayla (örneğin `A -> B`) ve bir not gösterilir. HTML raporu adreslerle bir **Varsayılan
ağ geçidi** bilgisi, Markdown raporu ise bir **Ağ geçidi notu** ekler. Yönlendirici değerleri yalnızca
geçerli ağ geçidini kapsar; öncekinden gelen yanıtlar dahil edilmez.

## Raporlar, günlükler ve kopyalama

- **Raporu aç**, aynı adı taşıyan üç dosya kaydeder: `office-quick-<date>-<time>` veya
  `office-session-<date>-<time>`; ardından HTML dosyasını tarayıcınızda açar. Dosyalar her sonuç
  için bir kez yazılır.

  | Dosya | Ne işe yarar |
  |---|---|
  | `.html` | Okunacak ve paylaşılacak rapor. Tek çevrimdışı dosya, betik yok, açık ve koyu mod, yazdırılabilir. |
  | `.md` | Aynı bulgular metin olarak. |
  | `.json` | Araçlar ve yapay zekâ asistanları için tüm ölçümler. |

  Dosyalar, Ağ sağlığı sayfasının günlükleri için kullandığı klasöre gider (varsayılan olarak
  `Documents/network-test-tool`). HTML ve Markdown raporları genel IP adreslerini, MAC adreslerini
  (erişim noktası BSSID'leri) ve bilgisayar adını `PUBLIC_IP_1`, `MAC_1` ve `HOSTNAME` gibi yer
  tutucularla değiştirir. Ağ adı (SSID) korunur. `.json` dosyası maskelenmez; paylaşmadan önce
  içine bakın.
- **Günlük klasörünü aç**, kaydın CSV günlüklerinin klasörünü (veya rapor klasörünü) açar.
- **Özeti kopyala**, raporu Markdown olarak kopyalar; örneğin BT'ye göndereceğiniz bir kayıt için.
- Kayıt sürerken iki CSV dosyası, uygulamanın durum klasöründe `office-logs` altına satır satır
  yazılır: `office-<date>-<time>.csv` (BSSID dahil her örnek) ve
  `office-<date>-<time>-events.csv`. Linux ve macOS'ta bu klasör
  `~/.local/state/network-test-tool/office-logs/`, Windows'ta
  `%LOCALAPPDATA%\NetworkTestTool\office-logs\` olur. Bunlar maskelenmez.
- Son sonuç, **Yapay zekâya sor** sayfasının hazırladığı pakete de dahil edilir.

## Sınırlar ve doğrulanmayanlar

- **Zoom 8801 portu kontrolleri doğrulanamaz.** `zoom.us` her portta TCP bağlantılarını kabul eder
  ve herkese açık hiçbir Zoom sunucusu bir STUN isteğine yanıt vermedi. Bu iki kontrol hiçbir
  zaman başarısız olarak değil, `test edilmedi` olarak gösterilir ve Zoom görüşme kalitesi
  ölçülmez.
- **Görüşmeler için yalnızca Teams medya aktarma sunucusu yoklanır.** Gerçek görüşmeler başka
  aktarma sunucuları ve portlar kullanabilir; yoklamalar yalnızca testin yapıldığı andaki yolu
  gösterir.
- **Kendi SharePoint ve OneDrive'ınız yalnızca** bir kuruluş alan adı girdiğinizde test edilir.
- **Ping'i yok sayan bir yönlendirici** (bazıları öyledir), ötesindeki yol sağlamsa bilgi olarak
  gösterilir (yukarıya bakın). Yalnızca bazı ping'lere yanıt veren bir yönlendirici yine de gerçek
  olmayan bir kayıp gösterebilir. Çok az yoklamayla (10'un altında) elde edilen bulgulardan sonuç
  çıkarılmaz.
- **Linux ve macOS'ta Wi-Fi** gerçek bağdaştırıcılara karşı değil, yalnızca örnek çıktıya karşı
  test edildi. Bunu en iyi çaba olarak değerlendirin ve `nmcli dev wifi`, `iw dev <if> link` veya
  Wi-Fi menüsüyle karşılaştırın.
- **Kurallar, ofis görüşmeleri için pratik kurallardır**, standart değildir; Microsoft'un
  yayımladığı Teams hedefleri (gecikme 100 ms altı, kayıp %1 altı, jitter 30 ms altı) bunun dışındadır.
- Windows, Konum izni olmadan Wi-Fi ayrıntılarını gizler (yukarıya bakın).

## Sorun giderme

- **Wi-Fi kartında "Ayrıntılar engelli" yazıyor.** Yukarıdaki Windows konum ayarını açın.
- **Düğmeler devre dışı.** Aynı anda yalnızca bir ölçüm çalışır; kaydı durdurun veya hızlı
  kontrolün bitmesini bekleyin.
- **Bir kontrol yalnızca tek bir adres için `başarısız` gösteriyor.** Tam hata için satırın ipucunu
  açın. Sertifikaya güvenilmediği yazıyorsa büyük olasılıkla bir proxy veya güvenlik ürünü güvenli
  bağlantıları inceliyordur.
