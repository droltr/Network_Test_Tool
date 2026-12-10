# Pano

Pano, genel bakış sayfasıdır. Her 10 saniyede bir yenilenir; başlıktaki **Yenile** bunu hemen yapar.
**Rapor oluştur** bir metin raporu kaydeder, **Geçmiş** ise [Geçmiş](User-Guide-History.md) sayfasını açar.
**Kullanım kılavuzu** (F1) da önce bu sayfayı açar.

## Bağlantı yolu

**Bu bilgisayar → Ağ geçidi → DNS → İnternet**; her halkanın gecikmesi çizginin üstünde gösterilir.

| Gördüğünüz | Anlamı |
|---|---|
| Tüm düğümler tamam | Bağlantı internete kadar çalışıyor. |
| Ağ geçidi başarısız | Bu bilgisayar yönlendiriciye ulaşamıyor: kablo, Wi-Fi, ağ bağdaştırıcısı veya yönlendirici sorunu. |
| DNS başarısız, ağ geçidi tamam | Adlar çözümlenemiyor; hat çalışsa da web siteleri açılmıyor. |
| İnternet başarısız, ağ geçidi tamam | Yönlendirici yanıt veriyor ama internet yok: internet sağlayıcısı veya modem sorunu. |
| Boş düğüm | Önceki bir halka başarısız olduğu için test edilmedi. |

Menünün altındaki durum kartı aynı sonucu özetler: **Çevrimiçi**,
**Yalnızca yerel** (ağ var ama internet yok) veya **Çevrimdışı**.

## Sorunlar

Sorun bulunduğunda, bir sorunlar kartı bunları kanıtlarıyla ve bir düzeltme düğmesiyle listeler:

- **APIPA adresi** (169.254.x.x): ağ bağdaştırıcısı DHCP'den adres alamadı → **IP yenile**.
- **DNS çözümleme başarısız** → **DNS temizle** veya 8.8.8.8 / 1.1.1.1 adresine geçin.
- **Ağ geçidine ulaşılamıyor** veya **Varsayılan ağ geçidi yok** → **Sorun gider** veya **IP yenile**.
- **Birden çok etkin ağ bağdaştırıcısı** (yalnızca fiziksel olanlar): trafik yanlış olanı kullanabilir.

## Ağ geçidi gecikmesi

Yönlendiricinize son 10 dakikadaki gidiş-dönüş süresinin canlı grafiği; Pano açıkken
her 2 saniyede bir ölçülür. Buradaki ani yükselmeler yoğun veya arızalı bir yerel ağa
(Wi-Fi paraziti, aşırı yüklenmiş yönlendirici) işaret eder.

## Ağ bağdaştırıcıları

Geri döngü hariç her ağ bağdaştırıcısı, etkin olanlar önce: ad, durum (**Etkin**,
APIPA için **Sınırlı**, **Etkin değil**), IPv4 adresi ve MAC adresi.

## Hızlı işlemler

**Tüm bağdaştırıcılar**'ı veya tek bir bağdaştırıcıyı seçin, ardından:

- **IP yenile** DHCP'den yeni bir adres ister (Linux: NetworkManager bağlantısını yeniden
  etkinleştirir).
- **DNS temizle** DNS önbelleğini boşaltır.
- **IP bırak** adresi geri verir; siz yenileyene kadar bağlantı kesilir. Uygulama bunu
  yapmadan önce sorar.

Bunlar sisteminizi değiştirdiği için parolanızı isteyebilir.

## Son hız testi ve son testler

Son hız testi sonucu (ölçüldüyse bufferbloat notuyla) ve Sunucu tanılama, Port tarayıcı, Hız testi, iPerf3 ve izleme
oturumlarının en son 30 sonucu. **Aç**, saklanan bir sonucu kendi sayfasında gösterir. Liste bu bilgisayarda kalır.

## Rapor oluştur

Sistem bilgilerini, algılanan sorunları, ağ bağdaştırıcılarını, ağ geçidini, DNS'i
ve ARP tablosunu içeren bir metin raporu kaydeder. Bkz. [Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md).
