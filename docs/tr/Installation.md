# Kurulum ve yapılandırma

## Seçenek 1: uygulamayı indirme

Sisteminize uygun dosyayı
[Releases sayfasından](https://github.com/droltr/Network_Test_Tool/releases) indirin ve çalıştırın.
Kurulum gerekmez.

- **Linux:** dosyayı çalıştırılabilir yapın (`chmod +x NetworkTestTool-*-linux-x86_64`) ve çalıştırın.
- **Windows:** `NetworkTestTool-*-windows-x86_64.exe` dosyasını çalıştırın.
- **macOS:** arşivi açın ve `Network Test Tool.app` uygulamasını açın.

Sürüm dosyaları, indirmeyi doğrulamak için kullanabileceğiniz `SHA256SUMS.txt` ile birlikte listelenir.

Uygulama güncellemeleri kendiliğinden aramaz. **Yardım > Güncellemeleri denetle...** siz seçtiğinizde GitHub'a en son
sürümü sorar ([Gizlilik ve güvenlik](Security.md) sayfasına bakın).

### Kurmadan çalıştırma

Aşağıdaki iki komut en son sürümü kullanıcıya özel bir önbelleğe (`%LOCALAPPDATA%\NetworkTestTool\bin` veya
`~/.cache/network-test-tool/bin`) indirir, SHA-256 değerini sürümün `SHA256SUMS.txt` dosyasıyla denetler ve başlatır.
Yönetici hakkı gerektirmezler ve sistemde başka hiçbir şeyi değiştirmezler. Şirket güvenlik ilkeleri `irm | iex`
komutunu engelleyebilir; bu durumda yukarıdaki indirmeyi kullanın.

Windows (PowerShell 5.1 veya 7):

```powershell
irm https://droltr.github.io/Network_Test_Tool/run.ps1 | iex
```

Linux x86_64 ve macOS Apple silicon:

```bash
curl -fsSL https://droltr.github.io/Network_Test_Tool/run.sh | sh
```

## Seçenek 2: kaynaktan çalıştırma

Gereksinimler: Python 3.9 veya daha yenisi ve `requirements.txt` içindeki iki paket: PySide6 (Qt 6) ve `psutil`.

```bash
git clone https://github.com/droltr/Network_Test_Tool.git
cd Network_Test_Tool
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python main.py                         # Windows: .venv\Scripts\python main.py
```

Linux'ta `./run.sh` bunların hepsini yapar: ilk başlatmada `.venv` oluşturur ve uygulamayı
başlatır.

Uygulama, `pip`'in `requirements.txt` dosyasından kurduğu PySide6'yı (Qt 6) kullanır (`PySide6-Essentials` paketi, sürüm 6.5 veya daha yenisi). Linux'ta
Qt 6.5 ve daha yenisinin başlaması için birkaç sistem kitaplığı gerekir. Pencere açılmazsa
bunları kurun (Debian/Ubuntu adlarıyla):

```bash
sudo apt install libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1 \
    libglib2.0-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
    libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xfixes0
```

## Seçenek 3: tek dosyalık uygulama derleme

PyInstaller, çalıştığı sistem için derleme yapar; Linux'ta Windows uygulaması ya da tersini
derleyemez. Aynı komutu her sistemde çalıştırın:

```bash
pip install -r requirements.txt pyinstaller
python build.py              # add --clean to start from scratch
```

| Sistem | `dist/` içindeki çıktı |
|---|---|
| Linux | `NetworkTestTool-<version>-linux-x86_64` |
| Windows | `NetworkTestTool-<version>-windows-x86_64.exe` |
| macOS | `Network Test Tool.app` |

Yazı tipleri, iPerf3 sunucu listesi, kullanım kılavuzu, `THIRD_PARTY_NOTICES.md` ve lisans
metinleri uygulamanın içine eklenir. `v` ile başlayan ve `version.py` içindeki sürümle eşleşen bir etiket göndermek
GitHub Actions iş akışını çalıştırır; bu iş akışı üçünü de derler ve bir sürüme ekler.

### Deneme derlemelerinin sürüm etiketi

Yayımlanmış bir sürüm, Hakkında penceresinde, komut satırındaki `--version` çıktısında ve destek paketinde yalnızca sürüm
numarasını gösterir (örneğin `0.9.1`). Sürüm etiketi olmadan yapılmış bir derleme, sürümden sonra derleme işlemesini gösterir
(örneğin `0.9.1+dev.3ce3dc8`); böylece deneme derlemesi yayımlanmış sürümle karıştırılmaz.

## Uygulamanın kullandığı sistem araçları

Uygulama, sisteminizde zaten bulunan araçları çağırır. Eksik araçlar yalnızca onlara ihtiyaç
duyan özelliği devre dışı bırakır.

| Özellik | Linux | Windows | macOS |
|---|---|---|---|
| Ping, gecikme | `ping` | `ping` | `ping` |
| Yol izleme | `traceroute` | `tracert` | `traceroute` |
| Ağ geçidi, DNS sunucuları | `/proc/net/route`, `resolvectl` | `ipconfig` | `/etc/resolv.conf`; ağ geçidi için isteğe bağlı `netifaces` paketi gerekir |
| ARP tablosu | `ip neigh` | `arp -a` | `arp -an` |
| IP yenileme / bırakma | NetworkManager (`nmcli`) veya `dhclient` | `ipconfig` | `ipconfig set` |
| DNS temizleme | `resolvectl flush-caches` | `ipconfig /flushdns` | `killall -HUP mDNSResponder` |
| NetBIOS sorgusu | `nmblookup` (paket `samba-client`) | `nbtstat` | `nmblookup` |

iPerf3 ve hız testi uygulamaya yerleşiktir; `iperf3` veya `speedtest-cli` kurmanız gerekmez.

### İzinler

- **Linux:** IP yenile, IP bırak ve DNS temizle bir polkit parola penceresi gösterebilir.
- **Windows:** bu eylemler yönetici hesabı gerektirir; başarısız olurlarsa uygulamayı yönetici olarak çalıştırın.
- **iPerf3 sunucusu:** diğer cihazlar yalnızca güvenlik duvarında port (varsayılan 5201) açıksa
  bağlanabilir; TCP için ve UDP testlerinde UDP için de; örneğin Fedora'da `sudo firewall-cmd --add-port=5201/tcp --add-port=5201/udp`.

## Uygulama dosyalarını nerede tutar

| Ne | Linux | Windows | macOS |
|---|---|---|---|
| Ayarlar ve son sonuçlar | `~/.config/NetworkTools/` | Kayıt defteri: `HKCU\Software\NetworkTools` | `~/Library/Preferences/` içinde bir tercih dosyası |
| Test geçmişi (`history.sqlite3`) | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| Günlük ve çökme günlüğü, Oyun röle listeleri, Microsoft 365 adres listesi önbelleği | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| Ofis uygulamaları kayıt günlükleri (içinde `office-logs`) | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| İzleme günlükleri, oturum raporları, Oyun ve Ofis raporları, yapay zekâ paketleri | `~/Documents/network-test-tool/` (değiştirilebilir) | `Documents\network-test-tool\` | `~/Documents/network-test-tool/` (değiştirilebilir) |

Linux'ta `XDG_STATE_HOME` tanımlıysa durum klasörü onu izler. Destek paketleri ve dışa aktarmalar seçtiğiniz yere kaydedilir.
Geçmişi **Geçmişi temizle** ile veya **Dosya > Ayarlar**'dan silin; bkz. [Geçmiş](User-Guide-History.md).
