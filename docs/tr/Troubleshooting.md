# Sorun giderme ve SSS

**İnternet çalışmasına rağmen her ping "zaman aşımı" gösteriyor.**
Ping, yoldaki veya hedefteki bir güvenlik duvarı tarafından engellenmiş olabilir. Başka bir sunucu
deneyin (8.8.8.8, 1.1.1.1). Linux'ta uygulama sistem araçlarını İngilizce çalıştırır (`LC_ALL=C`);
böylece çıktıları herhangi bir sistem dilinde okunabilir. Kendi sürümünüzü derlerseniz bunu koruyun.

**IP yenile, IP bırak veya DNS temizle başarısız oluyor.**
Bunlar sistem ayarlarını değiştirir. Linux'ta NetworkManager ve systemd-resolved kullanırlar ve bir
parola penceresi gösterebilirler; NetworkManager yoksa uygulama `dhclient` kullanmaya geri döner.
Windows'ta uygulamayı yönetici olarak çalıştırın.

**"Traceroute komutu bulunamadı."**
Kurun: `sudo dnf install traceroute` (Fedora), `sudo apt install traceroute`
(Debian/Ubuntu). Windows'ta `tracert` her zaman vardır.

**NetBIOS sorgusu kullanılamıyor.**
Linux, `samba-client` paketindeki `nmblookup` komutunu gerektirir.

**Hız testi sonucu hat hızımdan çok daha düşük.**
Uygulama, speedtest.net'in güncel listesinden en yakın sunucuyu seçer. Daha düşük sonuçlar Wi-Fi'den,
meşgul bir sunucudan veya çok hızlı hatlarda hız testi istemcisinin kendisinden kaynaklanabilir.
Yakındaki bir sunucuya 4 veya daha fazla akışla yapılan bir [iPerf3](User-Guide-iPerf3.md) testiyle
karşılaştırın.

**iPerf3 sunucunun meşgul olduğunu söylüyor.**
Herkese açık sunucular aynı anda bir test çalıştırır. Uygulama sunucunun aralığındaki sonraki portu
otomatik olarak dener; hepsi meşgulse başka bir sunucu seçin veya daha sonra yeniden deneyin.

**Diğer cihazlar iPerf3 sunucuma ulaşamıyor.**
Portu güvenlik duvarında açın (örneğin `sudo firewall-cmd --add-port=5201/tcp`) ve Sunucu sekmesinde
gösterilen bu bilgisayarın yerel IP adresini kullanın.

**İnternet birkaç saniyeliğine kopuyor ve bir DNS temizleme veya IP yenileme bir süre işe yarıyor.**
[Ağ sağlığı](User-Guide-Network-Health.md) taramasını çalıştırın. Kaldırılmış bir VPN'in artıkları
(rotalar, DNS sunucuları, bağdaştırıcılar) yaygın bir nedendir. Ardından hangi katmanın başarısız
olduğunu görmek için sorun yaşanırken bir izleme oturumu kaydedin.

**Günlüklerim ve ayarlarım nerede?**
[Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md) bölümüne ve
[Kurulum ve ayarlar](Installation.md) sayfasındaki dosya tablosuna bakın.

**Pencere ekranıma sığmıyor.**
En küçük pencere boyutu 720 × 760 pikseldir; uygulama dikey bir monitöre de sığar.
Dar bir pencerede yan yana paneller alt alta geçer, araç çubukları alt satıra kayar ve
her sayfa kaydırılabilir. Ekran yine de küçükse ekran ölçeklendirmesini düşürün.

**Günlük dosyası var mı?**
Evet. Uygulama, durum klasörüne `network-test-tool.log` yazar (döner, 1 MB ve üç yedek). MAC adreslerini kaydetmez. Hata ayıklama ayrıntısı eklemek için uygulamayı başlatmadan önce `NTT_DEBUG=1` ortam değişkenini ayarlayın.

**Linux'ta uygulama başlamıyor ve ileti "xcb" veya "Could not load the Qt platform plugin" ifadesini içeriyor.**
Qt 6.5 ve üzeri `libxcb-cursor0` (Fedora'da paket `xcb-util-cursor`) ve başka birkaç sistem
kitaplığı gerektirir. Tam liste için [Kurulum ve ayarlar](Installation.md) sayfasındaki "Seçenek 2: kaynaktan çalıştırma"
bölümüne bakın. Uygulamayı bir terminalden başlatmak eksik kitaplığı tam olarak gösterir.

**Hazır hedefler varsayılan ağ geçidini göstermiyor.**
Ağ geçidi, sistemin yönlendirme tablosundan okunur. Hiçbiri bulunamazsa (ağ yoksa veya ağ geçidi aramasının isteğe bağlı
`netifaces` paketini gerektirdiği macOS'ta) yalnızca sabit hedefler sunulur; adresi kendiniz yazın.

**Yerel ağı tara, var olduğunu bildiğim bir cihazı listelemiyor.**
Tarama, etkin bağdaştırıcının özel /24 ağına ping atar, ardından ARP tablosunu okur. Kapalı bir cihaz, başka bir ağ
bölümündeki (misafir ağı, başka bir VLAN) cihaz veya bu bilgisayarın adresini içeren /24'ün dışındaki cihaz listede
görünmez. Bkz. [Tanılama araçları](User-Guide-Diagnostic-Tools.md).

**Oyun bağlantısı taramasında bir Valve rölesi "Yanıt yok" gösteriyor.**
O röle ping'i süzüyor. Bu, bağlantınızdaki paket kaybı değildir ve sıralamanın dışında bırakılır; bkz.
[Oyun bağlantısı](User-Guide-Game-Connection.md).

**Geçmiş sayfası boş.**
Sonuçlar yalnızca biten testler için ve yalnızca **Dosya > Ayarlar**'da **Test sonuçlarını yerel geçmişte tut** açıkken
saklanır. Bkz. [Geçmiş](User-Guide-History.md).

**Pencere yanlış dilde.**
**Görünüm > Dil**'de veya **Dosya > Ayarlar**'da **Sistem varsayılanı**, **English** ya da **Türkçe** seçin. Pencere hemen yeniden kurulur.

**Daha yeni bir sürüm olup olmadığını nasıl öğrenirim?**
**Yardım > Güncellemeleri denetle...** seçin. Uygulama kendiliğinden hiç denetlemez; bkz. [Gizlilik ve güvenlik](Security.md).

**Bana yardım eden birine günlük göndermem gerekiyor.**
**Yardım > Destek paketini kaydet...** seçin, zip dosyasını gözden geçirin ve gönderin; bkz. [Raporlar, dışa aktarmalar ve günlük dosyaları](Reporting.md).
