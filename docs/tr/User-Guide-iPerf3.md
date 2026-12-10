# iPerf3 istemcisi ve sunucusu

iPerf3, iki bilgisayar arasındaki en yüksek aktarım hızını ölçer. Bir hız testinden farklı olarak
iki ucu da siz seçersiniz: internetteki herkese açık bir sunucu, evinizdeki veya
ofisinizdeki başka bir bilgisayar ya da sunucu görevi gören bu bilgisayar.

Uygulama kendi iperf3 uyumlu istemcisini ve sunucusunu (TCP ve UDP) içerir; bu yüzden iperf3 kurmanız
gerekmez. TCP, karşı tarafta resmi `iperf3` programıyla çalışır. UDP yalnızca bu uygulamanın kendi
istemcisi ile sunucusu arasında test edilmiştir; bkz. [UDP modu](#udp-modu).

## İstemci

1. **Bir sunucu seçin.** Liste, herkese açık iperf3 sunucularını konuma, sağlayıcıya ve bağlantı
   hızına (Gb/s) göre gösterir. Metne veya bölgeye göre süzün ya da **Sunucu** altına kendi sunucunuzu yazın.
   **Listeyi yenile** güncel listeyi indirir.
2. **Port.** Tek bir port (`5201`) veya bir aralık (`5201-5209`). Herkese açık sunucular aynı anda
   yalnızca bir teste izin verir; bir port meşgulse uygulama aralıktaki sonrakine kendiliğinden geçer.
3. **Yön.**
   - **İndirme**: sunucu size gönderir (`iperf3 -R`).
   - **Yükleme**: siz sunucuya gönderirsiniz.
   - **Her ikisi**: önce indirme, sonra yükleme.
4. **Akışlar.** Paralel bağlantılar. TCP modunda 4 veya daha fazlası hızlı hatları (1 Gbps ve üzeri)
   daha iyi doldurur.
5. **Süre.** Yön başına 5–60 saniye.
6. **Protokol.** TCP (varsayılan) veya UDP; bkz. [UDP modu](#udp-modu). **Bit hızı** alanı yalnızca
   UDP için görünür.
7. **Testi çalıştır**'a basın. Gösterge ve grafik saniye başına Mbps gösterir; sonuç kartları
   **alıcı** hızını (gerçekte ulaşan), gönderen hızını, veri miktarını ve sunucu bildirirse
   TCP yeniden iletimlerini gösterir.

Ayarların altında **Aynı test terminalde** eşleşen `iperf3` komutunu gösterir;
**Komutu kopyala** onu kopyalar.

İpuçları:

- Size yakın ve en az hattınız kadar hızlı bir sunucu seçin.
- Birkaç sunucuda hat hızınızın çok altında çıkan sonuçlar kendi hattınıza veya Wi-Fi'nize işaret eder;
  sunucular arasında çok farklı çıkan sonuçlar ise o sunuculara giden yola işaret eder.

### UDP modu

Hattı doldurmak yerine sabit bir datagram akışı göndermek için **Protokol** altında **UDP**'yi seçin.
TCP'nin gizlediğini gösterir: kaç datagramın kaybolduğu ve ne kadar düzensiz geldikleri; sesli ve görüntülü
görüşmelerin ve çevrimiçi oyunların hissettiği budur.

- **Bit hızı**, uygulamanın göndermeye çalıştığı hızdır, Mbit/sn cinsindendir (0,1 ile 1000 arası, varsayılan 10) ve
  **her akış** için geçerlidir. Saniyede 10 Mbit'lik 4 akışla test toplam 40 Mbit/sn gönderir.
  Datagramlar zamana eşit yayılır, her birinde 1460 bayt yük bulunur.
- İndirme (sunucu gönderir) ve Yükleme TCP modundaki gibi çalışır; **Her ikisi** önce indirmeyi çalıştırır.
- Sonuçlar: olağan hızlar ve ayrıca `UDP · jitter ... ms · lost X/Y datagrams (Z%)` satırı. Sayılar
  alıcı taraftan gelir: indirirken bu bilgisayar, yüklerken sunucu.
  Jitter akışların ortalamasıdır; kayıp ve toplam datagramlar toplanır.
- Eşdeğer komut ayarların altında gösterilir, örneğin
  `iperf3 -c <server> -t 10 -u -b 10M` (indirme için `-R`, birkaç akış için `-P <n>` ekleyin).

Sayıları okuma:

- **Kayıp**, sıra numarası hiç ulaşmayan datagramları sayar. Gönderen yavaşlamadığı için, bit hızı
  yolun en yavaş kısmının taşıyabileceğinden yüksekse kayıp beklenir. Önce hat hızınızın altında bir bit hızı seçin;
  düşük bir hızda kayıp, örneğin zayıf Wi-Fi gibi kötü bir bağlantıya işaret eder.
- **Jitter**, ardışık datagramlar arasındaki gecikme değişiminin yumuşatılmış hâlidir (RFC 1889
  tahmini, milisaniye cinsinden). İki saatin uyumlu olmasını gerektirmez. Sabit bir bağlantıda
  jitter sıfıra yakındır; Wi-Fi paraziti ve yoğun yönlendiriciler bunu artırır.
- Görüşmeler ve oyunlar ölçülü, sabit bir akış gönderir ve bunun düzenli ulaşmasını ister: genel bir kaba
  kılavuz olarak, ses için yaklaşık %1 altı kayıp ve birkaç on milisaniye altı jitter yeterlidir;
  oyunlar ise her kaybı ve birkaç milisaniyenin üzerindeki her jitter'ı fark eder. Bunlar genel
  pratik kurallardır, uygulamanın belirlediği sınırlar değildir.

Sınırlar:

- UDP modu yalnızca bu uygulamanın kendi istemcisi ile sunucusu arasında test edilmiştir. Referans `iperf3` programına karşı
  **henüz test edilmemiştir**; bu yüzden herkese açık bir iperf3 sunucusuna karşı sonuçlar
  farklı olabilir veya test başarısız olabilir.
- Desteklenmeyenler: datagram boyutu (`-l`, istemcide 1460 bayta sabit), çift yönlü mod,
  SCTP ve kimlik doğrulama. Akış başına 1000 Mbit/sn üzerinde bir bit hızı reddedilir.
- UDP'yi düşüren bir güvenlik duvarı veya yönlendirici, testin 5 saniye sonra "No UDP reply" iletisiyle başarısız olmasına yol açar.

## Sunucu

**Sunucu** sekmesi bu bilgisayarı bir iperf3 sunucusuna dönüştürür; böylece kendi ağınızdaki iki
cihaz arasında test yapabilirsiniz (örneğin Wi-Fi'deki bir dizüstü bilgisayar ile kablolu bu bilgisayar).

1. TCP portunu seçin (varsayılan 5201) ve **Sunucuyu başlat**'a basın. UDP testleri aynı port
   numarasını kullanır: sunucu, bir UDP testi başladığında o UDP portunu açar.
2. Diğer cihazda **Başka bir cihazdan bağlan** altında gösterilen komutlardan birini çalıştırın:
   - `iperf3 -c <this PC's IP>`: diğer cihaz bu bilgisayara yükler;
   - `iperf3 -c <this PC's IP> -R`: bu bilgisayar gönderir;
   - UDP testi için `-u -b 10M` ekleyin (uygulamanın kendi istemcisi önerilir, bkz.
     [UDP modu](#udp-modu)).
3. Biten her test, hızıyla birlikte oturumlar tablosunda görünür.

Hiçbir şey bağlanmıyorsa güvenlik duvarında portu açın; TCP için ve UDP test ediyorsanız UDP için
(örneğin `sudo firewall-cmd --add-port=5201/tcp --add-port=5201/udp`).

Desteklenenler: TCP ve UDP, yükleme ve indirme (`-R`), paralel akışlar (`-P`), süre (`-t`)
ve UDP için bit hızı (`-b`, akış başına en fazla 1000 Mbit/sn; 0 bu en yüksek değer anlamına gelir).
Henüz desteklenmeyenler: çift yönlü mod (`--bidir`), SCTP ve kimlik doğrulama; bunları isteyen bir istemci
"not implemented" hatası alır.
