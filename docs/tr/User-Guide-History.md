# Geçmiş

**Geçmiş** sayfası (Pano'nun başlığındaki **Geçmiş** düğmesiyle açın; başlığındaki **Panoya dön** geri götürür) geçmiş testlerinizin sonuçlarını listeler ve bir değerin zaman içinde nasıl değiştiğini gösterir. "Hep bu kadar yavaş mıydı?" veya "paket kaybı geçen hafta mı başladı?" sorularını yanıtlamak için kullanın.

## Neler saklanır

Bir test her bittiğinde bir kayıt eklenir:

| Test | Eğilimler için saklananlar |
| --- | --- |
| Hız testi | indirme, yükleme, ping ve ölçüldüyse bufferbloat testindeki eklenen gecikme |
| Sunucu tanılama | ortalama gecikme, paket kaybı (%), atlama sayısı |
| iPerf3 | yön başına Mbps cinsinden verim |
| Port tarayıcı | açık port sayısı, taranan port sayısı |

Her kayıt ayrıca saati, hedefi (sunucu veya adres), tek satırlık bir özeti ve tam sonucu da tutar; böylece ayrıntılar sonradan da erişilebilir. Bir test çalışırken veya durdurulduysa ya da başarısız olduysa hiçbir şey saklanmaz.

## Veriler nerede durur

Geçmiş, uygulamanın kullanıcıya özel klasöründe `history.sqlite3` adlı tek bir SQLite dosyasıdır:

- Windows: `%LOCALAPPDATA%\NetworkTestTool\`
- Linux: `~/.local/state/network-test-tool/` (veya `$XDG_STATE_HOME/network-test-tool/`)
- macOS: `~/.local/state/network-test-tool/`

Bilgisayarınızda kalır. Uygulama onu hiçbir yere göndermez. Test ettiğiniz sunucuları ve sonuçlarınızı içerir; bu nedenle dosyayı paylaşmadan önce bunu aklınızda tutun. Dosya yazılamazsa (salt okunur disk, yer yok) testler yine çalışır; yalnızca kayıt saklanmaz.

## Sayfayı kullanma

- **Tür**, tüm sonuçları veya yalnızca bir test türünü gösterir.
- **Aralık**, son 7 günü, 30 günü, 1 yılı veya her şeyi gösterir.
- **Eğilim**, grafikte çizilen değeri seçer. Yalnızca seçilen tür için bulunan değerler listelenir.
- Tablo en yeni 500 sonucu, yerel saat diliminizde saatle birlikte listeler.

## Dışa aktarma ve temizleme

- **CSV dışa aktar**, Tür filtresiyle seçili sonuçları (tüm aralıklar) saat (UTC), tür, hedef, özet ve değer başına bir sütunla kaydeder. Bir e-tabloda açın.
- **Geçmişi temizle**, onayınızdan sonra kaydedilmiş her sonucu siler. Geri alınamaz. Pano'daki son sonuçların kısa listesi ayrıdır ve değişmez.

## Saklama süresi

Dosyayı küçük tutmak için bir yıldan eski sonuçlar otomatik olarak kaldırılır ve yalnızca en yeni 5000 sonuç tutulur. Daha uzun süre gerekiyorsa önce verileri dışa aktarın.
