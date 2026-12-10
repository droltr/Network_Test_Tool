# Ayarlar

Ayarları **Dosya > Ayarlar...** ile açın. **Kaydet** düğmesine bastığınız anda geçerli olurlar; yeniden başlatma gerekmez. **Varsayılanları geri yükle** formu varsayılan değerlerle doldurur ama **Kaydet** düğmesine basana kadar kaydetmez. **İptal** pencereyi değişiklik yapmadan kapatır.

## Dil

Uygulama penceresinin dilini seçin: **Sistem varsayılanı** (sistem dili Türkçeyse Türkçe, değilse İngilizce), **English** veya **Türkçe**. Aynı seçenek **Görünüm > Dil** altında da vardır. Dil değiştiğinde pencere, tema gibi yeniden oluşturulur; çalışan bir test onayınızdan sonra durdurulur.

Bu sürümde uygulama penceresi, yerleşik yardım sayfaları ve dışa aktarılan raporlar arayüz dilini izler. Komut satırı, yapay zekâ paketi yönergeleri ve günlük dosyaları İngilizce kalır.

## Test hedefleri

Bağlantı kontrolleri tanınmış birkaç sunucuyla konuşur. Bu sunucular ağınızda engelliyse veya başkalarını tercih ediyorsanız değiştirin.

| Ayar | Varsayılan | Kullanıldığı yer |
| --- | --- | --- |
| İnternet ping sunucusu | `8.8.8.8` | Hız testi (gecikme ve bufferbloat), Pano, Ağ sağlığı, Sorun giderici, Gelişmiş (İnternet adresi, VPN karşılaştırması) ve Sunucu tanılama'daki "Bunun yerine ... dene" önerisi |
| İkinci ping sunucusu | `1.1.1.1` | Sorun giderici (yol kontrolü) |
| DNS test adı | `google.com` | Pano bağlantı yolu, Sunucu tanılama, Sorun giderici, Gelişmiş (DNS karşılaştırması, VPN karşılaştırması) |
| Web test adresi | `http://www.google.com` | Pano, Sorun giderici |

Sunucular boş olmamalı ve boşluk içermemelidir. Web adresi `http://` veya `https://` ile başlamalı ve bir sunucu adı içermelidir. Yanlış bir değer alanın yanında kırmızıyla gösterilir ve pencere açık kalır.

## Geçmiş

- **Test sonuçlarını yerel geçmişte tut** (varsayılan: açık), biten testlerin geçmişe eklenip eklenmeyeceğini belirler. Kapatmak, zaten saklananları silmez.
- Aşağıdaki satır kaç kayıt saklandığını gösterir.
- **Tüm geçmişi sil...**, onayınızdan sonra saklanan her sonucu kaldırır. Geri alınamaz. Geçmiş kapalıyken düğme devre dışıdır.

Nelerin saklandığı için Geçmiş kılavuzuna bakın.

## Bildirim alanı

- **Pencere kapatılınca bildirim alanında çalışmaya devam et** (varsayılan: kapalı).
- **Bağlantı çevrimdışı olunca bildir** (varsayılan: açık).

Simge yalnızca birinci seçenek açıkken vardır: pencere kapatılınca gizlenir ve uygulama bildirim alanında çalışmaya
devam eder. Simgenin ipucu bağlantı durumunu gösterir (Çevrimiçi, bağdaştırıcı ve adresle birlikte; Yalnızca yerel ağ; veya
Çevrimdışı). İkinci seçenek bağlantı koptuğunda ve geri geldiğinde bir ileti gösterir; yalnızca simge görünürken etkilidir.
Simgeye tıklamak (macOS'ta çift tıklamak) pencereyi yeniden gösterir; **Pencereyi göster** ve **Çık** simgenin menüsündedir.
**Dosya > Çıkış** (Ctrl+Q) uygulamayı tamamen kapatır.

Sistemde bildirim alanı yoksa ikisi de "Bu sistemde kullanılamıyor" notuyla devre dışı olur.

## Ayarlar nerede saklanır

Ayarlar, bilgisayarınızdaki uygulamanın kendi ayar deposuna kaydedilir (`NetworkTools / NetworkTestTool` deposunun `General` grubu: Windows'ta kayıt defteri, Linux ve macOS'ta bir ayar dosyası). Tema, kenar çubuğu seçimi (**Görünüm > Kenar çubuğunu göster**) ve sayfaların ayarları da orada tutulur. Hiçbir yere
hiçbir şey gönderilmez. Geçmiş veritabanı ayrı bir dosyadır; bkz. [Geçmiş](User-Guide-History.md).
