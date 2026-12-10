# Gizlilik ve güvenlik

## Bilgisayarınızda kalanlar

Ayarlar, son sonuçlar, raporlar, izleme günlükleri ve yapay zekâ paketleri yalnızca bu
bilgisayarda saklanır (bkz. [Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md)). Uygulamanın hesabı, telemetrisi ve
kendine ait bir yapay zekâ hizmeti yoktur.

## Uygulamanın bağlandığı yerler

Yalnızca sizin test ettikleriniz ve erişilebilirlik için birkaç sabit adres:

| Özellik | Bağlandığı yerler |
|---|---|
| Pano, Sorun giderici, Bağlantı izleme | ağ geçidiniz, DNS sunucularınız, 8.8.8.8, 1.1.1.1, google.com (ad sorgusu ve küçük bir web isteği); son üçü [Ayarlar](User-Guide-Settings.md)'daki test hedeflerinin varsayılanlarıdır ve `http://www.google.com` varsayılan web test adresidir |
| Sunucu tanılama, Port tarayıcı, Gelişmiş | girdiğiniz sunucu. Sunucu alanının altındaki hazır hedefler yalnızca alanı doldurur: Sunucu tanılama algılanan varsayılan ağ geçidinizi, `8.8.8.8`, `google.com` ve `claude.ai` adreslerini; Port tarayıcı ağ geçidini ve bu bilgisayarı (`127.0.0.1`) listeler. Bir sunucuya yalnızca Çalıştır veya Tara'ya bastığınızda bağlanılır; ağ geçidi, hiçbir şey göndermeden yönlendirme tablosundan okunur |
| Hız testi | speedtest.net (sunucu listesi ve seçilen test sunucusu) |
| iPerf3 | seçtiğiniz iperf3 sunucusu (TCP veya UDP seçtiğinizde aynı port numarasında UDP); Listeyi yenile düğmesine bastığınızda `export.iperf3serverlist.net` |
| Gelişmiş, İnternet adresi | Teams STUN sunucusu `worldaz.tr.teams.microsoft.com` (UDP 3478); internet test hedefine doğru en fazla dört izleme atlaması (bkz. Ayarlar); Cloudflare'in IPv6 çözümleyicisi `2606:4700:4700::1111` adresine TCP 53, yalnızca bu bilgisayarda genel bir IPv6 adresi varsa; Team Cymru'nun DNS hizmeti üzerinden (`origin.asn.cymru.com`, `asn.cymru.com`) sağlayıcı sorgusu, yalnızca bir genel adres bulunduysa |
| Gelişmiş, DNS karşılaştırması | DNS test adı (Ayarlar), `microsoft.com`, `cloudflare.com` ve `wikipedia.org` için sistem DNS sunucularınıza, 1.1.1.1, 8.8.8.8 ve 9.9.9.9'a UDP 53 sorguları (Quad9'a yalnızca bu araç bağlanır); her seferinde bir sorgu, hiçbir şey saklanmaz |
| Ofis uygulamaları | ağ geçidiniz, 1.1.1.1 (yanıt vermezse 8.8.8.8), DNS sunucunuz ve Microsoft 365, Teams ve Zoom sunucuları: `login.microsoftonline.com`, `outlook.office365.com`, `microsoft.sharepoint.com`, `oneclient.sfx.ms`, `www.microsoft365.com`, `teams.microsoft.com`, `teams.cloud.microsoft`, `worldaz.tr.teams.microsoft.com` (UDP 3478 üzerinde STUN ve TCP 443) ve `zoom.us` (443, 8801 portları); kuruluş alan adıyla ayrıca `<name>.sharepoint.com` ve `<name>-my.sharepoint.com` |
| Ofis uygulamaları, Microsoft'un adres listesi | `endpoints.office.com`, günde en fazla bir kez (bkz. [Ofis uygulamaları](#ofis-uygulamaları)) |
| Gelişmiş, VPN karşılaştırması | ölçüm başına: Teams STUN sunucusu `worldaz.tr.teams.microsoft.com` (UDP 3478); bir genel adres bulunduysa Team Cymru'nun DNS hizmeti (`origin.asn.cymru.com`, `asn.cymru.com`); internet ping hedefine 10 ping (ICMP echo) (bkz. Ayarlar); yalnızca sistem DNS sunucularınıza DNS test adı (Ayarlar), `microsoft.com`, `cloudflare.com` ve `wikipedia.org` için UDP 53 sorguları. Hiçbir şey saklanmaz; uygulama hiçbir zaman bir VPN'e bağlanmaz veya bağlantısını kesmez |
| Oyun bağlantısı | `api.steampowered.com`: seçilen oyunun aktarma sunucusu listesi için `/ISteamApps/GetSDRConfig/v1/?appid=<id>` adresine bir HTTPS GET (730 Counter-Strike 2, 570 Dota 2, 1422450 Deadlock), `User-Agent: network-test-tool` ile gönderilir; yanıt uygulamanın durum klasöründe oyun başına bir dosya olarak önbelleğe alınır. Ardından Valve aktarma sunucularına ve seçilen sunucuya giden yoldaki yönlendiricilere ping. Bkz. [Oyun bağlantısı](User-Guide-Game-Connection.md) |
| Gelişmiş, ARP tablosu, Yerel ağı tara | bu bilgisayarın kendi özel /24 ağındaki her adrese bir ping (ICMP echo) (en fazla 254), ardından bulunan cihazlar için sistem DNS sunucunuza gönderilen ad sorguları (ters DNS); ARP tablosu yalnızca sistemden okunur |
| Ağ sağlığı, Wi-Fi yürüyüş testi | hiçbir şey: Wi-Fi ayrıntıları sistemden saniyede bir okunur ve hiçbir paket gönderilmez |
| Yardım, Güncellemeleri denetle | `api.github.com`: herkese açık deponun son sürümü için bir HTTPS GET, yalnızca menü girişini seçtiğinizde |
| Yapay zekâya sor | hiçbir şey: paketi kendiniz kopyalar veya kaydedersiniz |

## Ofis uygulamaları

Kontroller, adres başına bir ad sorgusu, bir bağlantı, bir el sıkışma, bir sayfa isteği (sistem
proxy'niz üzerinden, oturum açma yok, çerez yok, yanıt gövdesi okunmaz) veya 20 baytlık bir STUN
isteğidir; bir kayıt hedef başına saniyede en fazla bir yoklama gönderir ve hizmet kontrollerini her
60 saniyede bir yineler. Kuruluş alan adınız yalnızca iki SharePoint sunucu adını oluşturmak için
kullanılır ve bu bilgisayara kaydedilir. Wi-Fi bilgisi Windows'tan, `nmcli`/`iw` veya
`system_profiler` komutlarından okunur; uygulama hiçbir zaman bağlanmaz, bağlantıyı kesmez veya
tarama yapmaz. Rapor dosyaları rapor klasörüne gider; bir kayıt ayrıca uygulamanın durum klasöründeki
`office-logs` içine CSV günlükleri yazar (bkz.
[Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md)). HTML ve Markdown raporları genel
IP'leri, MAC adreslerini, bilgisayar adını, ana klasör yolunuzu ve hesap adınızı maskeler; JSON dosyası ve CSV günlükleri maskelemez.

Microsoft'un şu anda hangi Microsoft 365 adreslerini "Optimize" olarak işaretlediğini bilmek için
Ofis uygulamaları sayfası, Microsoft'un herkese açık uç nokta listesini her hızlı test veya kayıt
için bir kez ve günde en fazla bir kez indirir:
`https://endpoints.office.com/endpoints/worldwide?clientrequestid=<GUID>` adresine,
`User-Agent: network-test-tool` başlığıyla, 5 saniyelik bir zaman sınırıyla ve çerez, gövde ya da
oturum açma olmadan tek bir HTTPS GET. GUID rastgeledir, bu bilgisayarda bir kez oluşturulur (uygulamanın
durum klasöründeki `m365-client-request-id.txt` dosyası) ve Microsoft'un web hizmetinin istediği
istek kimliğidir; adınızdan, bilgisayarınızdan, ağınızdan veya kuruluşunuzdan türetilmez ve kuruluş
alan adı gönderilmez. Yanıt durum klasöründe önbelleğe alınır (`m365-endpoints.json`). Sayfa onsuz da
çalışır: indirme başarısız olursa son önbelleğe alınan kopya veya uygulamayla gelen liste kullanılır
ve rapor hangisinin kullanıldığını belirtir.

## Güncelleme denetimi

Yardım > Güncellemeleri denetle... uygulamanın yeni bir sürüm aradığı tek yoldur. Kendiliğinden,
başlangıçta veya arka planda hiçbir zaman çalışmaz. `https://api.github.com/repos/droltr/Network_Test_Tool/releases/latest`
adresine 6 saniyelik zaman sınırıyla tek bir HTTPS GET gider.
Tek tanıtıcı başlık `User-Agent: NetworkTestTool/<version>` (uygulama adı ve sürümü) başlığıdır;
hesap, çerez, bilgisayar adı veya herhangi bir türde kimlik yoktur. Yanıt, kurulu sürümle
karşılaştırılır ve ardından atılır; hiçbir şey saklanmaz. Hiçbir şey indirilmez veya kurulmaz: daha
yeni bir sürüm varsa bir düğme sürümler sayfasını tarayıcınızda açar ve yalnızca ona tıkladığınızda.

## Wi-Fi yürüyüş testi

Örnekler (ağ adı, erişim noktası adresi, sinyal, kanal, bant ve bağlantı hızları; saniyede bir, en
fazla iki saat), yalnızca sayfa onları gösterirken bellekte tutulur. Yeni bir yürüyüş veya
uygulamayı kapatmak onları siler. Bir dosya yalnızca **CSV dışa aktar** düğmesine basıp bir yer
seçtiğinizde yazılır ve metin uygulamadan yalnızca **Raporu kopyala** düğmesine bastığınızda
çıkar. CSV ağ adını (SSID) ve erişim noktası adreslerini (BSSID) içerir; kopyalanan rapor erişim
noktası adreslerini içerir. Bunları herhangi bir ağ envanteri gibi paylaşın. Test yalnızca Wi-Fi
bağdaştırıcısının zaten bildirdiği bilgileri okur; ağları taramaz veya hiçbir ayarı değiştirmez.
Windows 11 24H2 ve sonrasında sistem bu ayrıntıları uygulamaya yalnızca masaüstü uygulamaları için
Konum izni açıksa gösterir; uygulama konumunuzu okumaz.

## Test geçmişi ve destek paketi

Test geçmişi yalnızca bu bilgisayardaki uygulamanın durum klasöründe `history.sqlite3` içinde
saklanır; uygulama onu hiçbir yere göndermez. Bir yıldan eski sonuçlar otomatik olarak kaldırılır,
yalnızca en yeni 5000 tutulur ve Geçmiş sayfasındaki **Geçmişi temizle** her şeyi siler (bkz.
[Geçmiş](User-Guide-History.md)).

Destek paketi (Yardım > Destek paketini kaydet) yalnızca siz istediğinizde oluşturulur, bu
bilgisayara kaydedilir ve hiçbir zaman yüklenmez. Kimin alacağına siz karar verirsiniz; önce
[Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md) sayfasındaki "Destek paketi" bölümünü okuyun.

## Sisteminizi değiştiren işlemler

IP yenile, IP bırak ve DNS temizle sistem komutları çalıştırır (NetworkManager, systemd-resolved,
`ipconfig`). Yalnızca düğmelerine bastığınızda çalışırlar, etkisi kesintiye yol açan işlemlerde
(IP bırak) onay isterler ve sistemin kendi parola istemi üzerinden gerçekleşirler.
Diğer her şey yalnızca okur ve ölçer.

## Port tarama ve iPerf3 sunucusu

- Yalnızca sahibi olduğunuz veya test etme izniniz olan sunucuları tarayın.
- **Yerel ağı tara** (Gelişmiş > ARP tablosu) kendi ağınızdaki her adrese ping atar; bu yüzden
  yalnızca taramanıza izin verilen ağlarda kullanın. Yalnızca özel ağları (10.x, 172.16-31.x,
  192.168.x) ve en fazla 254 adresi kabul eder.
- iPerf3 sunucusu yalnızca siz çalıştırırken dinler ve resmi iperf3 gibi aynı anda bir testi kabul
  eder. Seçtiğiniz TCP portunda ve bir UDP testi sırasında aynı UDP port numarasında dinler. İşiniz
  bitince durdurun ve açtıysanız güvenlik duvarı portunu kapatın.

## Yapay zekâya sor

MAC adresleri, genel IP adresleri, bilgisayar adı, ev klasörü yolu ve hesap adı varsayılan olarak maskelenir. Paketi
paylaşmadan önce önizlemeyi kontrol edin; işlem adları ve yerel adresler görünür kalır.

## Güvenlik açığı bildirme

Bkz. [SECURITY.md](https://github.com/droltr/Network_Test_Tool/blob/master/SECURITY.md).

Uygulama günlüğü `network-test-tool.log` (döner, 1 MB x 3, uygulamanın durum klasöründe) MAC adreslerini kaydetmez; `NTT_DEBUG=1` hata ayıklama ayrıntısı ekler.
