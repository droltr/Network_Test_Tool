# Raporlar, dışa aktarmalar ve günlük dosyaları

## Her aracın dışa aktarmaları

| Yer | Düğme | Dosya |
|---|---|---|
| Pano | Rapor oluştur | `network_report_<date>_<time>.txt`: sistem bilgileri, çözümleriyle algılanan sorunlar, bağdaştırıcılar, ağ geçidi, DNS, ilk 10 ARP kaydı, bağlantı sayısı |
| Sunucu tanılama | Dışa aktar | `ping_test_results_<date>_<time>.txt`: her yanıt ve rota |
| Port tarayıcı | Dışa aktar | `port_scan_results_<date>_<time>.txt`: açık portlar ve bir özet |
| Hız testi | Dışa aktar | `speed_test_results_<date>_<time>.txt`: test günlüğü ve sonuçlar |
| iPerf3 | Dışa aktar | `iperf_results_<date>_<time>.txt`: ayarlar, sonuçlar ve saniye başına hızlar |
| Sorun giderici | Günlüğü dışa aktar | `troubleshoot_log_<date>_<time>.txt` |
| Ağ sağlığı, Sağlık taraması | Raporu kopyala, Raporu dışa aktar | sonuç panoda metin olarak veya `health-scan-<date>-<time>.txt`; rapor uygulama sürümüyle ve tarih ile saatle başlar |
| Ağ sağlığı, Wi-Fi yürüyüş testi | Raporu kopyala, CSV dışa aktar | sonuç panoda metin olarak veya her örneği içeren `wifi-walk-<date>-<time>.csv` (ağ adı ve erişim noktası adresleri dahil) |
| Geçmiş | CSV dışa aktar | `network-test-history-<date>-<time>.csv`: seçili türün sonuçları |
| Gelişmiş | Listeyi kopyala, Özeti kopyala | panoda düz metin: yerel ağ taraması, İnternet adresi sonucu, DNS karşılaştırması, VPN karşılaştırması; dosya yazılmaz |
| Yardım menüsü | Destek paketini kaydet... | `ntt-support-<date>-<time>.zip` (bkz. [Destek paketi](#destek-paketi)) |

Her dosyanın yerini kaydederken siz seçersiniz.

## Otomatik yazılan dosyalar

| Ne | Dosya | Varsayılan klasör |
|---|---|---|
| Bağlantı izleme | `connection-monitor-<date>-<time>.csv` (her yoklama) ve `…-events.csv` (kesintiler ve değişiklikler) | `~/Documents/network-test-tool/` |
| İzleme oturumu | `monitor-session-<date>-<time>.html` (rapor), `.md` (rapor metin olarak) ve `.csv` (örnekler) | aynı |
| Oyun bağlantısı | **Raporu kaydet** düğmesine bastığınızda `game-connection-<date>-<time>.html` (rapor), `.md` (rapor metin olarak) ve `.json` (tüm ölçümler) | izleme klasörüyle aynı |
| Ofis uygulamaları | **Raporu aç** düğmesine bastığınızda `.html` (rapor), `.md` (rapor metin olarak) ve `.json` (tüm ölçümler) uzantılı `office-quick-<date>-<time>` veya `office-session-<date>-<time>` | izleme klasörüyle aynı |
| Ofis uygulamaları kaydı | Kayıt sırasında yazılan `office-<date>-<time>.csv` (her örnek) ve `office-<date>-<time>-events.csv` (olaylar) | `~/.local/state/network-test-tool/office-logs/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\office-logs\`) |
| Yapay zekâya sor | **Klasöre kaydet** düğmesine bastığınızda `network-diagnostics-<date>-<time>.md` | aynı |
| Test geçmişi | `history.sqlite3`, biten her test için bir satır (bkz. [Geçmiş](User-Guide-History.md)) | `~/.local/state/network-test-tool/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\`) |
| Hata ayıklama ve çökme günlükleri | `network-test-tool.log` (döner, 1 MB, üç yedek, MAC adresi yok; hata ayıklama ayrıntısı yalnızca `NTT_DEBUG=1` ile), `crash_log.txt` (başlangıç çökmeleri) | `~/.local/state/network-test-tool/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\`) |

İzleme ve yapay zekâ klasörleri kendi sayfalarında değiştirilebilir (Gözat...). Oyun bağlantısı ve Ofis uygulamaları
raporları da aynı klasörü kullanır. CSV dosyaları herhangi bir
e-tablo programında açılır; `time` sütunu ISO biçiminde yerel saattir.

## HTML raporları

İzleme oturumları, Oyun bağlantısı tanılaması ve Ofis uygulamaları kontrolleri ayrıca bir HTML
sayfası olarak kaydedilir. Okumak ve paylaşmak için tasarlanmış rapordur: önce sonuç, ardından
temel bilgiler, bir zaman çizelgesi, zaman içindeki kayıp, ayrıntılı tablolar, neyin ölçülüp
ölçülmediği ve sonraki adımlar.

- **Tek dosya, çevrimdışı.** Sayfanın stilleri içine gömülüdür, betik içermez ve internetten hiçbir
  şey yüklemez. Herhangi bir tarayıcıda, bağlantı olmadan da açılır.
- **Açık ve koyu.** Sisteminizin açık veya koyu moduna uyar.
- **Varsayılan olarak maskelenir.** Genel IP adresleri, MAC adresleri, bilgisayar adı, ana klasör yolunuz ve hesap
  adınız HTML ve Markdown dosyalarında gizlenir; `.json` ve `.csv` dosyaları ham ölçümleri içerir.
- **Paylaşın veya yazdırın.** Olduğu gibi e-postayla gönderin veya bir destek kaydına ekleyin ya da
  tarayıcıdan yazdırın (veya PDF olarak kaydedin); yazdırma düzeni bölümleri bir arada tutar.
- Oyun bağlantısı ve Ofis uygulamaları sayfalarındaki ve izleme oturumu penceresindeki **Raporu aç**
  düğmesi, raporu varsayılan tarayıcınızda açar.

Yanındaki `.md` ve `.csv` / `.json` dosyaları aynı sonuçları metin olarak ve ham ölçümleri tutar.

## Son testler

Sunucu tanılama, Port tarayıcı, Hız testi, iPerf3 ve izleme oturumlarının son 30 sonucu uygulama
ayarlarında saklanır ve Pano'da listelenir. Bu bilgisayarda kalırlar.

## Destek paketi

Size yardım eden kişiye gönderebileceğiniz tek bir zip dosyası. Bir README, bu bilgisayarın ve
uygulama sürümünün özeti, uygulama günlükleri, çökme günlüğü, son test geçmişi ve kısa bir ayar
özeti (tema seçimi, pencere boyutu, geçerli sayfa, Qt ve PySide6 sürümleri) içerir. Yalnızca istek üzerine oluşturulur ve bu
bilgisayara kaydedilir; hiçbir şey yüklenmez.

**Yardım > Destek paketini kaydet...** ile veya bir terminalden oluşturun:

```
python main.py support-bundle [--out PATH] [--no-mask]
```

Varsayılan olarak MAC adresleri, genel IP adresleri, bilgisayar adı, ana klasör yolunuz ve hesap adınız maskelenir. Maskelemenin
sınırları vardır: yazdığınız sunucu adları (testlerde veya geçmişte) ve 192.168.x.x gibi özel
adresler maskelenmez. Göndermeden önce zip dosyasını açıp gözden geçirin.
