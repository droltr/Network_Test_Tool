# Network Test Tool

## Bu araç ne işe yarar

Network Test Tool, bir ağ bağlantısının **nerede** ve **neden** koptuğunu bulmanıza yardımcı olur:
kendi bilgisayarınızda, yerel ağınızda, internet sağlayıcınızda ya da ulaşmaya çalıştığınız
hizmette. Linux, Windows ve macOS için bir masaüstü uygulamasıdır; bilinen komut satırı
araçlarını (ping, traceroute, port denetimleri, hız testleri, iperf3) tek bir arayüzde toplar,
bu araçların tek başına yapamadığı denetimleri ekler ve sonuçları açıklar.

Şu durumlarda kullanın:

- internet yavaşsa, birkaç saniyeliğine kopuyorsa ya da bazı sitelerde çalışıp bazılarında çalışmıyorsa;
- gerçek hat hızınızı veya iki bilgisayar arasındaki hızı ölçmek istiyorsanız;
- bir VPN'i kaldırdıysanız ya da ağ ayarlarını değiştirdiyseniz ve bir şey çalışmaz olduysa;
- internet sağlayıcınıza, BT desteğine veya bir yapay zekâ asistanına göndermek için net bir rapora ihtiyacınız varsa.

Testler yalnızca okur ve ölçer. IP yenile veya DNS temizle gibi bir eylem düğmesine basmadıkça
sisteminizde hiçbir şey değişmez; bu eylemler de önce parolanızı ister.

## Nereden başlamalı

1. **Pano**'yu açın. Bağlantı yolu (Bu bilgisayar → Ağ geçidi → DNS → İnternet)
   hangi halkanın sorunlu olduğunu bir bakışta gösterir.
2. Bir halka başarısızsa veya bağlantı kararsız geliyorsa **Ağ sağlığı** taramasını çalıştırın,
   ardından **Bağlantı izleme**'yi başlatın ve sorun yaşanırken bir oturum kaydedin.
3. Tek bir hizmeti veya adresi denetlemek için **Sunucu tanılama**'yı kullanın.
4. Aktarım hızını ölçmek için **Hız testi** (internet) veya **iPerf3** (herhangi iki nokta) kullanın.
5. Microsoft 365, Teams veya Zoom yavaşsa ya da görüşmeler kesiliyorsa **Ofis uygulamaları** hızlı denetimini çalıştırın veya bir sonraki toplantıyı kaydedin.
6. Her şeyi hâlihazırda kullandığınız yapay zekâ asistanı için paketlemek üzere **Yapay zekâya sor**'a basın.

## Kullanım kılavuzu

- [Kurulum ve yapılandırma](Installation.md)
- [Pano](User-Guide-Network-Status.md)
- [Tanılama araçları: Sunucu tanılama, Port tarayıcı, Hız testi (bufferbloat ile), Gelişmiş (ARP tablosu ve yerel ağ taraması, Bağlantılar, NetBIOS, İnternet adresi, DNS karşılaştırması, VPN karşılaştırması), Sorun giderici](User-Guide-Diagnostic-Tools.md)
- [iPerf3 istemcisi ve sunucusu](User-Guide-iPerf3.md)
- [Oyun bağlantısı: Counter-Strike 2, Dota 2 veya Deadlock gecikmesinin nereden geldiğini bulun](User-Guide-Game-Connection.md)
- [Ofis uygulamaları: Microsoft 365, Teams ve Zoom sorunlarının nereden geldiğini bulun](User-Guide-Office-Apps.md)
- [Ağ sağlığı: sağlık taraması, bağlantı izleme ve Wi-Fi yürüyüş testi](User-Guide-Network-Health.md)
- [Geçmiş: eğilim grafiğiyle geçmiş sonuçlar](User-Guide-History.md)
- [Yapay zekâya sor](User-Guide-Ask-AI.md)
- [Ayarlar: dil, test hedefleri, geçmiş, bildirim alanı simgesi](User-Guide-Settings.md)
- [Komut satırı modu: betikler için pencere olmadan denetim çalıştırma](User-Guide-Command-Line.md)
- [Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md)
- [Sorun giderme ve SSS](Troubleshooting.md)
- [Gizlilik ve güvenlik](Security.md)

## Arayüzü kullanma

- Soldaki menü tüm sayfaları listeler. Grup başlıkları (Genel bakış, Araçlar, Sistem) yalnızca
  etikettir; altındaki girdiler sayfaları açar. Bir girdinin yanındaki nokta veya etiket,
  orada bir testin çalıştığını gösterir; sayfa değiştirseniz de testler çalışmaya devam eder. **Yapay zekâya sor**
  menünün altındadır.
- Sunucu tanılama, Port tarayıcı, Hız testi, iPerf3 ve izleme oturumlarının sonuçları
  Pano'daki **Son testler** altında saklanır; **Aç** bunları yeniden gösterir. Biten testler ayrıca yerel
  geçmişte de tutulur (Pano başlığındaki **Geçmiş** düğmesi; bkz. [Geçmiş](User-Guide-History.md)).
- **Görünüm > Tema** altında **Sistemi izle** (varsayılan), One Dark, Bauhaus açık ve Bauhaus koyu bulunur. Sistemi izle, uygulamayı işletim sisteminin açık veya koyu ayarıyla başlatır; bu ayar okunamazsa koyu temayla başlatır. Seçtiğiniz tema hatırlanır ve sistem ayarının yerine kullanılır. Değişiklik yeniden başlatmadan hemen uygulanır; bir test veya kayıt çalışıyorsa uygulama önce sorar, çünkü tema değiştirmek onu durdurur.
- **Görünüm > Dil** (aynı seçim **Dosya > Ayarlar**'da da vardır) uygulama penceresini **Sistem varsayılanı**,
  **English** ve **Türkçe** arasında değiştirir. Pencere hemen yeniden kurulur; bir test çalışıyorsa uygulama önce
  sorar. Yerleşik yardım sayfaları ve dışa aktarılan raporlar da dili izler; komut satırı, yapay zekâ paketi
  yönergeleri ve günlük dosyaları İngilizce kalır.
- **Görünüm > Kenar çubuğunu göster** (Ctrl+B) daha fazla yer için soldaki menüyü gizler; sayfalara Git menüsünden
  ulaşılır. Seçim hatırlanır.
- Pencere kapatıldığında bildirim alanında çalışmaya devam edebilir; bu isteğe bağlıdır ve **Dosya > Ayarlar**'dan
  açılır (bkz. [Ayarlar](User-Guide-Settings.md)).

## Menüler ve klavye

| Menü | Girdiler |
|---|---|
| Dosya | **Ayarlar...** (Ctrl+,), **Çıkış** (Ctrl+Q) |
| Görünüm | **Tema**, **Dil**, **Kenar çubuğunu göster** (Ctrl+B) |
| Git | tüm sayfalar: Pano (Ctrl+1), Sunucu tanılama (Ctrl+2), Port tarayıcı (Ctrl+3), Hız testi (Ctrl+4), iPerf3 (Ctrl+5), Oyun bağlantısı (Ctrl+6), Ofis uygulamaları (Ctrl+7), Ağ sağlığı (Ctrl+8), Gelişmiş (Ctrl+9), Sorun giderici (Ctrl+0); **Geçmiş** (Ctrl+Shift+H); **Yapay zekâya sor** |
| Yardım | **Bu aracın amacı**, **Kullanım kılavuzu** (F1), **Destek paketini kaydet...**, **Güncellemeleri denetle...**, **Hakkında** |

Kenar çubuğu klavyeyle de kullanılır: Tab menüye geçer, Yukarı ve Aşağı ok tuşları girdiler arasında dolaşır,
Enter (veya Boşluk) girdiyi açar.

## Yardım menüsü

- **Yardım > Bu aracın amacı** bu sayfayı uygulamanın içinde açar; **Yardım > Kullanım kılavuzu** (F1) kılavuzu
  Pano sayfasında açar. Yardım penceresinin solundaki konu listesi diğer tüm sayfalara götürür. Kılavuz Türkçe de
  sunulur: arayüz dili Türkçe olduğunda yardım penceresi `docs/tr/` içindeki sayfaları gösterir.
- **Yardım > Destek paketini kaydet...** genel IP adreslerinin, MAC adreslerinin ve bilgisayar adının maskelenip
  maskelenmeyeceğini sorar, ardından size yardım edecek kişi için günlükleri, çökme günlüğünü, son geçmişi ve bir
  ayar özetini tek bir zip dosyasında kaydeder. Hiçbir şey yüklenmez; bkz.
  [Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md).
- **Yardım > Güncellemeleri denetle...** GitHub'a en son sürümü bir kez sorar ve sizin sürümünüzün
  en yeni olup olmadığını söyler. Yalnızca siz seçtiğinizde çalışır, yalnızca uygulama adını ve
  sürümünü gönderir ve hiçbir şey indirmez; daha yeni bir sürüm varsa bir düğme sürümler sayfasını açar.
- **Yardım > Hakkında** sürümü, lisansı ve uygulamanın içerdiği üçüncü taraf parçaları gösterir. Sürüm etiketi
  olmadan yapılmış bir derleme, sürümden sonra derleme işlemesini gösterir (örneğin `0.9.1+dev.3ce3dc8`);
  yayımlanmış sürümler yalnızca sürüm numarasını gösterir.

## İndirme

Windows, Linux ve macOS için hazır tek dosyalık uygulamalar
[Releases sayfasında](https://github.com/droltr/Network_Test_Tool/releases) bulunur. Kendiniz
derlemek için [Kurulum ve yapılandırma](Installation.md) sayfasına bakın.
