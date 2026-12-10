# Ağ sağlığı

## Sağlık taraması

Sayfada üç sekme vardır: **Sağlık taraması**, **Bağlantı izleme** ve **Wi-Fi yürüyüş testi**.

Ping testlerinin gözden kaçırdığı yapılandırma sorunlarını aramak için **Taramayı çalıştır**'a basın. 5-15 saniye sürer ve hiçbir şeyi
değiştirmez. Her kontrol **Tamam**, **Bilgi**, **Kontrol** (bakmaya değer) veya **Sorun**
durumunu, kanıtı ve bir çözümü gösterir.

| Kontrol | Neyi bulur |
|---|---|
| Yönlendirme tablosu | Varsayılan rota yok; kapalı bir bağdaştırıcıya işaret eden rotalar; bir VPN'in bıraktığı `0.0.0.0/1` + `128.0.0.0/1` rotaları veya fazladan yönlendirme kuralları. |
| DNS sunucuları | Yapılandırılmış her sunucuya gerçek bir DNS sorgusu gönderir ve yanıt vermeyenleri bildirir (birkaç saniyelik takılmalara yol açan yaygın bir VPN artığı). |
| VPN ve sanal bağdaştırıcılar | Bulunan ama bağlı olmayan VPN bağdaştırıcıları (tun, tap, WireGuard, Wintun…) ve VPN profilleri. |
| Proxy ayarları | Sistem veya ortam proxy'leri; erişilemeyen bir proxy, ping çalışırken web trafiğini bozar. |
| Paket boyutu (MTU) | Sessizce düşürülen büyük paketler (MTU kara deliği). 1492 gibi doğru bildirilen bir yol MTU'su (PPPoE'de normaldir) Bilgi olarak gösterilir. |
| IPv6 bağlantısı | Çalışan IPv6 olmadan bir IPv6 rotası; bağlantılar IPv4'e dönmeden önce bekler. |
| resolv.conf (Linux) | Sistem çözümleyicisi yerine bir VPN aracının yazdığı `/etc/resolv.conf`. |
| Winsock kataloğu (Windows) | VPN veya güvenlik yazılımının kaydettiği Windows dışı ağ sağlayıcıları. |

Çözümü olan kontroller bir **IP yenile** veya **DNS temizle** düğmesi sunar. Sonrasında taramayı
yeniden çalıştırın.

Tarama bittiğinde **Raporu kopyala** sonucu metin olarak panoya kopyalar, **Raporu dışa aktar** ise
`.txt` dosyası olarak kaydeder (varsayılan ad `health-scan-<tarih>-<saat>.txt`). Rapor, uygulama
sürümü ile tarih ve saatle başlar. Tarama çalışırken iki düğme de kullanılamaz.

Tipik durum: bir VPN kaldırıldı ve internet şimdi ara sıra birkaç saniyeliğine kopuyor; bir DNS
temizleme veya IP yenileme bir süre işe yarıyor. Tarama, buna yol açan artık rotayı, DNS sunucusunu
veya bağdaştırıcıyı gösterir.

## Bağlantı izleme

Bağlantıyı sürekli izler ve her kesintiyi kaydeder.

- **Yoklama aralığı** 1-10 saniye: ağ geçidi (ping), DNS sunucusu (gerçek bir DNS sorgusu) ve
  internet (1.1.1.1 veya 8.8.8.8'e ping). Bir **Ek sunucu** (örneğin bir oyun veya iş sunucusu)
  eklenebilir.
- **Kesinti eşiği** art arda 1-3 başarısız yoklama. Tek tek kaybolan yoklamalar kesinti olarak değil,
  kayıp olarak sayılır.
- Her kesinti katmana göre sınıflandırılır:
  - **Yerel ağ**: ağ geçidi yanıt vermedi (kablo, Wi-Fi, bağdaştırıcı veya yönlendirici);
  - **İnternet sağlayıcı**: ağ geçidi yanıt verdi ama internet vermedi;
  - **DNS**: internet yanıt verdi ama ad sorguları başarısız oldu.
- Bağdaştırıcı durumu, IP adresi ve varsayılan ağ geçidi değişiklikleri olay olarak kaydedilir.
- Kullanılabilirlik grafiği hedef başına son 600 yoklamayı gösterir (yeşil yanıt verdi, kırmızı vermedi).
- Her şey günlük klasöründeki CSV dosyalarına yazılır (**CSV günlüğü şuraya kaydet** altında; **Gözat…** klasörü
  değiştirir, **Günlük klasörünü aç** açar): `connection-monitor-<date>-<time>.csv` ve `…-events.csv`. Günlük klasörü
  alanı boş bırakılırsa CSV yazılmaz.

**İzlemeyi başlat** ile başlatın. Sayfalar arasında geçiş yaptığınızda izleme çalışmaya devam eder.

## Oturum kaydetme

Belirli bir zamana ait rapor almak için, örneğin bir görüntülü görüşme sırasında:

1. İsterseniz bir etiket yazın, sonra **Kaydı başlat** düğmesine basın. İzleme çalışmıyorsa
   başlar ve oturumla birlikte yeniden durur.
2. İşiniz bitince **Kaydı durdur** düğmesine basın.
3. Rapor açılır: süre; hedef başına kayıp, en az / ortalama / p95 / en çok gecikme ve jitter;
   başlangıcı, bitişi, süresi ve katmanıyla her kesinti; bağdaştırıcı değişiklikleri; ve bir
   sonuç (kararlı, paket kaybı, gecikme sıçramaları veya kararsız).

Rapor `monitor-session-<date>-<time>.html` (okunacak ve paylaşılacak rapor), `.md` (aynısı düz
metin olarak) ve `.csv` (her örnek) olarak kaydedilir. Rapor penceresi dosya adlarını gösterir;
**Raporu aç** HTML raporunu tarayıcınızda, **Dosyayı aç** Markdown dosyasını, **Klasörü aç** ise
klasörü açar.

HTML raporunda şu bölümler vardır: **Sonuç** (karar ve açıklaması), temel bilgiler, kesintilerin ve
bağdaştırıcı değişikliklerinin **Zaman çizelgesi**, **Zaman içinde kayıp** (her hedef için,
yoklamaların ne zaman başarısız olduğunu gösteren bir şerit; her kare bir yoklamadır, uzun
oturumlarda birkaç yoklama bir kareyi paylaşır, şerit başına en fazla 120 kare), **Hedefler** (hedef
başına kayıp, gecikme ve jitter), **Ne biliyoruz, ne bilmiyoruz** ve **Sonraki adımlar**. Çevrimdışı
çalışan tek bir dosyadır (betik yok, internetten hiçbir şey yüklenmez), sisteminizin açık veya koyu
moduna uyar ve olduğu gibi e-postayla gönderilebilir ya da tarayıcıdan yazdırılabilir (veya PDF
olarak kaydedilebilir).

Geçmiş oturumlar **Oturumlar** tablosunda ve Pano'daki Son testler bölümünde listelenir.
Kayıt sırasında uygulamayı kapatırsanız o ana kadar kaydedilenler saklanır.

## Wi-Fi yürüyüş testi

Her odada Wi-Fi sinyalinin ne kadar güçlü olduğunu ve bu bilgisayarın hangi noktada başka bir
erişim noktasına geçtiğini gösterir. Test etmek istediğiniz Wi-Fi ağına bağlı bir dizüstü
bilgisayarda kullanın. Test yalnızca Wi-Fi bağdaştırıcısının zaten bildirdiği bilgileri okur;
trafik göndermez ve tarama yapmaz.

1. **Wi-Fi yürüyüş testi** sekmesini açın ve **Yürüyüşü başlat** düğmesine basın. İlk noktanın adı
   "Start"tır.
2. Bir odaya yürüyün. Adını yazın (örneğin "Mutfak") ve **Noktayı işaretle** düğmesine basın. Bunu
   her odada yapın; basıştan sonra alınan örnekler yeni noktaya aittir.
3. İşiniz bitince **Durdur** düğmesine basın. Uygulama saniyede bir örnek alır ve iki saat sonra
   kendiliğinden durur.
4. Sonucu okuyun. **Raporu kopyala** sonucu metin olarak kopyalar, **CSV dışa aktar** her örneği
   kaydeder.

Bilgisayar Wi-Fi'ye bağlı değilse, Wi-Fi bağdaştırıcısı yoksa veya ayrıntılar okunamıyorsa yürüyüş
başlamaz. Windows 11 24H2 ve sonrasında, **Masaüstü uygulamalarının konumunuza erişmesine izin ver**
açık değilse Windows ağ adını ve erişim noktasını masaüstü uygulamalarından gizler; sayfa bu durumda
konum ayarlarını açan bir düğmeyle birlikte bir not gösterir.

Sonucu okuma: grafik, sinyali dBm cinsinden zaman içinde, noktalar ve erişim noktası değişiklikleri
için işaretlerle gösterir. Tablo her noktanın ortalama ve en zayıf sinyalini ve ortalamaya dayalı
bir kaliteyi verir:

| Kalite | Ortalama sinyal | Anlamı |
|---|---|---|
| İyi | -60 dBm veya daha yüksek | hızlı ve kararlı, görüntülü görüşmeler için uygun |
| Orta | -70 dBm ile -60 dBm arası | çalışır, ama hız ve görüşmeler olumsuz etkilenebilir |
| Zayıf | -70 dBm altı | kopmalar ve yavaş aktarımlar olasıdır |

Sıfıra yaklaştıkça sinyal güçlüdür. Dolaşımlar tablosu, bilgisayarın bir erişim noktasından
diğerine her geçişini saati ve noktasıyla listeler. Ağda birden fazla erişim noktası varsa yürürken
erişim noktaları arasında geçmek normaldir; aynı yerde ileri geri geçiş yapmak veya geçişten önce
uzun bir zayıf aralık, bilgisayarın uzak bir erişim noktasına tutunduğu anlamına gelir.

Bir nokta zayıfsa:
- Yönlendiriciyi veya erişim noktasını o bölgeye yaklaştırın; duvarlardan, metalden ve ev
  aletlerinden uzak tutun.
- Yönlendirici ile zayıf bölge arasına bir erişim noktası (veya mesh düğümü) ekleyin; mümkünse
  kabloyla bağlayın.
- Yönlendiricinin yakınında 5 GHz bandını tercih edin: orada genellikle daha hızlıdır. Daha
  uzakta 2,4 GHz genellikle duvarlardan daha iyi geçer ama daha yavaş ve daha kalabalıktır.

Veriler bellekte kalır ve dışa aktarmadığınız sürece yeni bir yürüyüş başlattığınızda veya
uygulamayı kapattığınızda silinir. CSV ağ adını ve erişim noktası adreslerini, kopyalanan rapor ise
erişim noktası adreslerini içerir; bu nedenle başkasına göndermeden önce düşünün (bkz.
[Gizlilik ve güvenlik](Security.md)).
