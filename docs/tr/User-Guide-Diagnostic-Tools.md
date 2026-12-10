# Tanılama araçları

## Sunucu tanılama

Tek bir adresi veya adı aynı anda **ping** (20 yanıt) ve **traceroute** (en fazla 15 atlama) ile denetler.

1. Bir sunucu adı veya IP adresi yazın (örneğin `8.8.8.8` veya `example.com`) ve
   **Çalıştır**'a (veya Enter'a) basın. Yalnızca birini çalıştırmak için **Ping** veya **İzleme** seçeneğini kapatın.
   Daha önce test ettiğiniz sunucular yazarken önerilir.
2. Çalışırken gecikme grafiği yanıt yanıt dolar ve yol atlama atlama uzar.
   **Durdur** ikisini de sonlandırır.
3. Sonuçlar: gönderilen / alınan / kayıp, en düşük / ortalama / en yüksek gecikme, atlama sayısı ve
   yanıt vermeyen atlamalar.

Sunucu alanının altındaki **Hazır hedefler** varsayılan ağ geçidinizi (algılandıysa), Google DNS'i
(`8.8.8.8`), `google.com` ve `claude.ai` adreslerini sunar. Birine tıklayınca sunucu alanı dolar;
sonra **Çalıştır**'a basın. Hiçbir şey kendiliğinden başlamaz ve bir sunucuya yalnızca testi
çalıştırdığınızda bağlanılır. Alan boşken algılanan ağ geçidi ipucu olarak gösterilir.

Sonuçları okuma:

- **Kayıp yanıtlar** (sarı), o sunucuya giden yolda paket kaybı olduğunu gösterir.
- **zaman aşımı** olarak işaretlenmiş ve ardından yanıt veren atlamalar gelen bir atlama genellikle
  zararsızdır: birçok yönlendirici izleme yoklamalarına yanıt vermez. Bu durumda yolun altındaki not bunu belirtir.
- Ad çözümlenemezse uygulama ağ geçidinizi ve DNS sunucunuzu denetler ve
  **DNS'i temizle ve yeniden dene**, **Sorun gidericiyi çalıştır** veya **Bunun yerine 8.8.8.8 dene** seçeneklerini sunar.

**Dışa aktar**, yanıtları ve yolu bir metin dosyası olarak kaydeder; **Yeniden çalıştır** testi tekrarlar. Biten her test
[Geçmiş](User-Guide-History.md)'e ve Pano'daki **Son testler**'e eklenir.

## Port tarayıcı

Bir sunucuda hangi TCP portlarının bağlantı kabul ettiğini denetler.

- Sunucuyu yazın, bir ön ayar (Yaygın, Web, FTP, E-posta, Veritabanı, Uzak, Tüm yaygın (1-1024)) veya
  **Özel aralık…** (ilk ve son port) seçin, port başına zaman aşımını ayarlayın (0,1 ile 10 saniye arası, varsayılan 1)
  ve **Tara**'ya basın (veya sunucu alanında Enter'a basın). Portlar paralel taranır; **Durdur** taramayı sonlandırır.
- En fazla 64 port döşeme olarak gösterilir; daha büyük taramalar port haritası olarak gösterilir (yeşil = açık).
- Tablo, açık portları olağan hizmet adlarıyla listeler; **Kopyala** `host:port` değerini kopyalar. **Dışa aktar**
  açık portları ve bir özeti metin dosyası olarak kaydeder.
- **Hazır hedefler** varsayılan ağ geçidinizi (algılandıysa) ve bu bilgisayarı (`127.0.0.1`) sunar;
  birine tıklayınca sunucu alanı dolar. Port taramaları için Google ve Claude sunulmaz.

Yalnızca sahibi olduğunuz veya test etmenize izin verilen sistemleri tarayın.

## Hız testi

İndirme, yükleme ve ping değerlerini en yakın speedtest.net sunucusuna göre ölçer.

- **Hız testini başlat** tam testi çalıştırır: sunucu seçimi, ping, indirme, yükleme. Gösterge
  ve aktarım hızı grafiği canlı güncellenir; **Durdur** iptal eder.
- **Yalnızca gecikme**, internet ping sunucusuna (değiştirmediyseniz 8.8.8.8; bkz. [Ayarlar](User-Guide-Settings.md)) 10 ping gönderir ve bunları canlı olarak grafiğe çizer.
- Bir testten sonra **Yeniden çalıştır** aynı türden testi tekrarlar, üstteki **Hız testi** ve **Gecikme testi** diğer türe geçer, **Dışa aktar** ise günlüğü metin dosyası olarak kaydeder.

Canlı grafik ağ arayüzünüzün trafiğini gösterir (0,5 sn'de bir örneklenir); bu nedenle kısa
tepeler, speedtest.net'in kendi ölçümü olan nihai sonuçtan yüksek olabilir. İki nokta
arasında en doğru aktarım hızı için [iPerf3](User-Guide-iPerf3.md) kullanın.

### Bufferbloat

Bufferbloat, bir yönlendirici çok fazla veriyi kuyruğa aldığında yoğun bir bağlantının eklediği ek gecikmedir.
Biri indirme veya yükleme yaparken oyunlarda takılma ve görüşmelerde kesilme olarak görünür.

Tam hız testi bunu ek trafik oluşturmadan ölçer: indirme ve yükleme sürerken,
internet ping hedefine saniyede yaklaşık dört ping gönderilir ve bunların medyanı,
testten önce ölçülen boşta medyanla karşılaştırılır. İki artıştan (indirme veya yükleme)
büyük olanı, herkese açık bufferbloat testlerinde yaygın kullanılan ölçekle derecelendirilir:

| Derece | Eklenen gecikme |
| --- | --- |
| A | 5 ms altı |
| B | 30 ms altı |
| C | 60 ms altı |
| D | 200 ms altı |
| F | 200 ms veya üstü |

3'ten az boşta veya 3'ten az yüklü yanıt varsa sonuç "ölçülmedi" olarak gösterilir. Sonuç,
sunucu ayrıntılarının altında tek bir satır olarak ve dışa aktarılan günlükte görünür.

C veya daha kötü bir derece için yönlendiricinizde SQM / Smart Queue / QoS özelliğini açın (örneğin fq_codel
veya CAKE) ve hız sınırlarını gerçek hat hızınızın biraz altına ayarlayın.

## Gelişmiş

Sayfada altı sekme vardır. İlk beşi yalnızca sisteminizden okur veya bir şey sorgular; VPN karşılaştırması
internet ping hedefine ping atar.

- **ARP tablosu:** bu bilgisayarın yerel ağda iletişim kurduğu cihazlar (IP, MAC,
  dinamik veya statik, ağ bağdaştırıcısı). **Yenile** tabloyu yeniden okur; bir satırdaki **Ping**, o adres için
  Sunucu tanılama'yı açar.

  **Yerel ağı tara** (tablonun altında), bu bilgisayarın henüz iletişim kurmadığı cihazlar dahil
  kendi ağınızdaki cihazları listeler:
  1. **Yerel ağı tara**'ya basın. Uygulama etkin bir ağ bağdaştırıcısının özel ağını bulur ve
     her adresine bir ping gönderir (en fazla 254, bir /24; daha büyük bir ağ, bu bilgisayarın
     adresini içeren /24'e daraltılır). Bu bilgisayarın birden çok ağı varsa uygulama
     listeden birini seçmenizi ve düğmeye yeniden basmanızı ister.
  2. Ardından ARP tablosunu okur ve her cihaz için bir ad arar (ters DNS, sistem DNS sunucunuza
     toplam yaklaşık üç saniye boyunca sorulur). **İptal** taramayı durdurur.
  3. Tabloda IP adresi, ad, MAC adresi, cihazın ping'e **Yanıt verdi** olup olmadığı
     ve **Bu bilgisayar** ile **Ağ geçidi** için bir not gösterilir. **Listeyi kopyala** bunu düz metin olarak kopyalar.

  Ping'i yok sayan bir cihaz yine de ARP tablosu üzerinden görünebilir (Yanıt verdi altında **Hayır** ile),
  çünkü ping bu bilgisayarın donanım adresini sormasına yol açar; kapalı olan veya
  başka bir ağ bölümündeki bir cihaz görünmez. Eksik bir ad, DNS sunucusunun o adresi tanımadığı anlamına gelir. Taramayı yalnızca
  sahibi olduğunuz veya taramanıza izin verilen ağlarda kullanın: izinsiz bir ağa ping göndermek
  ağ sahibinin kurallarına veya yasalara aykırı olabilir.
- **Bağlantılar:** açık ağ bağlantıları; işlem, PID, protokol, yerel ve uzak
  adres ile durum. Süzme alanı işlem, PID, adres, port veya durumla eşleşir; **Tümü** /
  **Kurulu** / **Dinlemede** çipleri her birinin sayısını gösterir ve listeyi daraltır. **Yenile**
  bağlantıları yeniden okur. Sistem uygulamanın görmesine izin vermezse işlem adı tire olarak gösterilir.
- **NetBIOS:** bir IP adresi yazıp **Sorgula**'ya basarak o adresin Windows ad tablosunu okuyun;
  **Bu IP'ye ping at** Sunucu tanılama'yı açar. Linux'ta `nmblookup` gerekir (eksikse sayfa bunu söyler).
- **İnternet adresi:** internetin bu bilgisayar için gördüğü genel adresi görmek için **Kontrol**'e basın
  (bulunabilirse sağlayıcı adıyla ve bir **Kopyala** düğmesiyle), ayrıca ne tür bir bağlantınız olduğunu,
  IPv6'nın çalışıp çalışmadığını ve bu bilgisayarın yerel adreslerini ve ağ geçidini görürsünüz.
  **Özeti kopyala** sonucu düz metin olarak kopyalar. Bağlantı türünü okuma:
  - *Doğrudan genel adres:* genel adres bu bilgisayarın kendisinde. Bir güvenlik duvarı engellemediği sürece
    gelen bağlantılar ona ulaşır.
  - *Tek yönlendirici arkasında (normal):* bir yönlendirici genel adresi paylaştırır. Oyunlar ve uzaktan erişim için
    yönlendiricide port yönlendirme veya UPnP gerekir. Operatör düzeyinde NAT belirtisi bulunmadı.
  - *Operatör düzeyinde NAT (CGNAT):* sağlayıcınız bir genel adresi birçok müşteri arasında paylaştırır
    (bu cihazın veya erken bir atlamanın adresi 100.64.0.0/10 içindedir). Kendi
    yönlendiricinizde port yönlendirme çalışamaz. Sağlayıcıdan genel (statik) bir adres isteyin veya bir aktarma sunucusu ya da VPN hizmeti kullanın.
  - *Çift NAT:* yönlendiricinizin arkasındaki ilk atlama, bu bilgisayarın kendi ağından farklı bir
    192.168.x.x adresidir; yani ikinci bir ev yönlendiricisi trafiği çeviriyordur. Portları her
    ikisinde de yönlendirin veya ikinci yönlendiriciyi köprü ya da erişim noktası moduna alın.
  - *Olası çift NAT:* yönlendiricinin arkasında özel bir adres (örneğin 10.x veya 172.16-31.x) görüldü.
    Bu, evdeki ikinci bir yönlendirici olabilir; ancak PPPoE ve fiber hatlarda sağlayıcının kendi iç
    ağında da yaygındır, bu yüzden kanıt değildir. Doğrulamak için yönlendiricinin durum sayfasını açın
    ve WAN veya İnternet adresini burada gösterilen genel adresle karşılaştırın: aynıysa çift NAT yoktur
    ve bir şey değiştirmeniz gerekmez. WAN adresi özelse ikinci cihazı köprü ya da erişim noktası
    moduna alın veya portları ikisinde de yönlendirin.
  - *Belirlenemedi:* genel adres bulunamadı (internet bağlantısını ve
    UDP port 3478'in engellenmediğini kontrol edin).

  Sınırlar: her şey içeriden görülür. Traceroute'a yanıt vermeyen veya genel görünümlü adresler kullanan
  bir operatör düzeyinde NAT görülemez; bu yüzden "Tek yönlendirici arkasında", "CGNAT belirtisi yok"
  demektir, olmadığının kanıtı değildir. Denetim, genel adresi Microsoft Teams STUN sunucusuna sorar,
  internet test hedefine giden ilk dört atlamaya bakar ve IPv6'yı yalnızca
  bilgisayarda genel bir IPv6 adresi varsa test eder.
- **DNS karşılaştırması:** sistemin DNS sunucularını Cloudflare (1.1.1.1), Google (8.8.8.8) ve Quad9 (9.9.9.9) ile
  süre açısından karşılaştırmak için **Başlat**'a basın. Her sunucuya Ayarlar'daki DNS test adı,
  microsoft.com, cloudflare.com ve wikipedia.org sorulur; her biri üç tur, aynı anda tek sorgu. Tablo
  medyan, ortalama, en hızlı ve en yavaş yanıtı ve kaç sorgunun başarısız olduğunu gösterir; sistem DNS
  satırları işaretlenir, en hızlı satır vurgulanır ve tablonun altındaki bir cümle sistem DNS'ini
  korumanızı mı yoksa genel bir DNS denemenizi mi önerdiğini söyler. DNS hızı adların ne kadar hızlı çözümlendiğini etkiler, indirme hızını değil;
  bu yüzden daha hızlı bir DNS sunucusu Mbps değerinizi artırmaz. **İptal** çalışmayı durdurur ve ölçülenleri korur.
- **VPN karşılaştırması:** bir VPN'in bağlantınızda neyi değiştirdiğini gösterir. Bir kez VPN
  olmadan, bir kez de VPN ile ölçüm yaparsınız; uygulama ikisini karşılaştırır. Uygulama hiçbir zaman VPN'e bağlanmaz veya
  bağlantısını kesmez; bunu iki ölçüm arasında kendiniz yaparsınız.
  1. VPN kapalıyken **VPN'siz** altındaki **Ölç**'e basın ve bitmesini bekleyin. **İptal** durdurur; iptal edilen bir ölçüm saklanmaz.
  2. VPN'inize bağlanın, ardından **VPN ile** altındaki **Ölç**'e basın.
  3. **VPN neyi değiştiriyor** kartı bir sonuç, gecikme, paket kaybı, jitter ve
     DNS hızındaki değişimi, ayrıca genel adresin ve sağlayıcının değişip değişmediğini gösterir. **Özeti kopyala** her iki
     ölçümü ve sonucu düz metin olarak kopyalar; **Temizle** ikisini de siler.

  Bir ölçümün yaptığı:
  - Genel adresi Microsoft Teams STUN sunucusuna sorar ve bir adres bulunursa sağlayıcı adını Team
    Cymru'nun DNS hizmetine sorar (**İnternet adresi** ile aynı sorgular, traceroute olmadan).
  - Açık olan ve gerçek bir IPv4 adresi taşıyan (169.254.x.x olmayan) VPN veya sanal ağ bağdaştırıcılarını listeler.
  - Ayarlar'daki internet ping hedefine (varsayılan 8.8.8.8) 0,2 saniye arayla 10 ping
    gönderir (her yanıt için 1 saniye bekler) ve paket kaybını, ortalama, en düşük ve en yüksek
    gecikmeyi ve jitter'ı hesaplar.
  - Sistem DNS sunucularınızın en hızlısını ölçer: Ayarlar'daki DNS test adı,
    microsoft.com, cloudflare.com ve wikipedia.org üzerinde 2 tur. Genel çözümleyicilere sorulmaz.

  Sonucun nasıl seçildiği (sonra eksi önce, bu sırayla denetlenir):

  | Sonuç | Ne zaman |
  | --- | --- |
  | Yeterli veri yok | İki ölçüm karşılaştırılamıyor: biri eksik, paket kaybı eksik veya ne genel adres ne de yeni bir VPN bağdaştırıcısı karşılaştırılabiliyor. |
  | VPN etkisi görülmedi | Genel adres değişmedi ve yeni bir VPN bağdaştırıcısı belirmedi. |
  | VPN paket kaybettiriyor | Paket kaybı 2 yüzde puanı veya daha fazla arttı. |
  | VPN çok daha yavaş | Ortalama gecikme 100 ms veya daha fazla arttı. |
  | VPN daha yavaş | Ortalama gecikme 30 ms veya daha fazla arttı. |
  | VPN iyi çalışıyor | Yukarıdakilerin hiçbiri. |

  Sınırlar:
  - Bölünmüş tünelli (split-tunnel) bir VPN trafiğin yalnızca bir kısmını tünelden geçirir. Bu durumda VPN bağlı olsa da
    genel adres aynı kalabilir ve sonuç "VPN etkisi görülmedi" olur.
  - VPN bağdaştırıcıları adlarından tanınır (örneğin `tun`, `wg`, `ppp`, `tailscale`,
    `nordlynx`); Windows'ta bağdaştırıcı açıklaması da denetlenir. Linux'ta yalnızca ad
    kullanılır, bu yüzden alışılmadık adlı bir bağdaştırıcı görülmez. Genel adres yine de bir değişiklik gösterir.
  - İlk ölçüm sırasında bir VPN bağdaştırıcısı zaten etkinse sonuç bunu belirtir; VPN'siz ölçmeden önce
    VPN bağlantısını kesin.
  - Ping yalnızca bir hedefe gider ve bir ölçüm birkaç saniye sürer. Bunu bir örnek olarak değerlendirin, bir
    kıyaslama olarak değil; sonuç sizi şaşırtırsa yeniden ölçün.
  - Diske hiçbir şey yazılmaz ve Geçmiş'e hiçbir şey eklenmez. Her iki ölçüm de siz **Temizle**'ye basana veya
    uygulamayı kapatana kadar bellekte kalır.

## Sorun giderici

**Sorun gidermeyi başlat**'a basarak yaklaşık 30 saniyede sabit bir sıra çalıştırın: cihaz ve ağ bilgisi, ağ geçidine,
birincil DNS sunucusuna ve internet ping sunucusuna (varsayılan 8.8.8.8) ping, ikinci ping sunucusuna (varsayılan 1.1.1.1)
traceroute; ikisi de [Ayarlar](User-Guide-Settings.md)'da belirlenir. Kontrol listesi her adımın sonucunu gösterir;
günlük ham çıktıyı gösterir; **Öneriler** başarısız adımları açıklar ve uygun düzeltme için bir düğme sunar
(**DNS temizle**, **Sunucu tanılamayı aç**). **Yeniden çalıştır** sırayı tekrarlar, **Günlüğü dışa aktar** günlüğü kaydeder.
