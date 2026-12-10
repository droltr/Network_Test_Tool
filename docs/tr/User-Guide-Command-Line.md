# Komut satırı modu

Komut satırı çıktısı İngilizcedir.

Network Test Tool penceresi olmadan çalışabilir. Bu, BT teknisyenleri ve betikler içindir: uzak bir oturumda bir kontrol çalıştırın, zamanlayın veya sonucu JSON olarak toplayın. Komutlar uygulamayla aynı testleri yeniden kullanır.

Oyun bağlantısı, Ofis uygulamaları, Hız testi ve iPerf3 özellikleri komut satırında henüz yoktur.

## Çalıştırma

Kaynak koddan (Python 3.9 veya üzeri, `pip install -r requirements.txt` ile):

```
python main.py check
python main.py ping example.com -c 4
python main.py ports 192.0.2.10 --ports 22,80,443
python main.py health --json
python main.py --version
```

Yayın ikilisinden, dosya adından sonra aynı sözcükleri kullanın:

```
NetworkTestTool.exe check --json
```

Windows'ta yayın sürümü kendi konsolu olmayan bir pencere uygulamasıdır. Çıktısı, başlatıldığı konsolda (Komut İstemi, PowerShell, Windows Terminal) görünür. PowerShell'de bitmesini `Start-Process -Wait -NoNewWindow` ile bekleyin veya çıktıyı yönlendirin (`NetworkTestTool.exe check | Out-String`); çünkü bir pencere uygulaması istemciye hemen döner. Çift tıklayarak başlatılırsa hiçbir şey yazdırmaz.

Bağımsız değişken yoksa normal pencere açılır. Satırda bir komut veya komut satırı seçeneklerinden biri (`--json`, `--mask`, `--quiet`, `--version`, `--help`, `-h`) varsa, nerede durursa dursun komut satırı çalışır. `python main.py --help` kullanımı ve komut listesini yazdırır. Komutsuz bilinmeyen bir `--seçenek` pencere açmaz; kullanım hatası yazdırır ve 64 koduyla çıkar.

## Komutlar

| Komut | Ne yapar |
| --- | --- |
| `check` | Ağ özeti (bilgisayar adı, ağ geçidi, DNS, bağdaştırıcılar, bağlantı yolu) ve algılanan sorunlar |
| `ping HOST [-c COUNT] [--timeout SECONDS]` | Echo istekleri; varsayılan 4 istek, yanıt başına 3 saniye |
| `ports HOST [--ports SPEC] [--timeout SECONDS]` | TCP port taraması; varsayılan "Yaygın" ön ayardır, port başına 1 saniye |
| `health` | Ağ sağlığı taraması (rotalar, DNS, sanal bağdaştırıcılar, proxy, MTU, IPv6 ve daha fazlası) |
| `support-bundle [--out PATH] [--no-mask]` | Size yardım eden kişiye gönderebileceğiniz tek bir zip dosyası yazar (günlükler, son geçmiş, sistem bilgileri). Varsayılan dosya: geçerli klasörde `ntt-support-DATE-TIME.zip`. `--no-mask` vermezseniz MAC adresleri, genel IP'ler ve bilgisayar adı maskelenir. Dosya yerel olarak oluşturulur ve hiçbir yere gönderilmez |

Örnek:

```
$ python main.py check
Network check
Computer: OFFICE-PC
Gateway: 192.0.2.1
DNS: 192.0.2.1
Interfaces:
  Ethernet Up 192.0.2.20 aa:bb:cc:dd:ee:ff
Connections:
  Internet Connection: Connected
Path:
  This PC ok 192.0.2.20
  Gateway ok 192.0.2.1 1.2 ms
Status: ok
```

### Port SPEC

Bir liste (`22,80,443`), bir aralık (`1-1024`) veya karışık (`22,80,8000-8100`). Bir ön ayar adı da çalışır: `common`, `web`, `ftp`, `mail`, `database`, `remote`. Portlar 1 ile 65535 arasında olmalıdır ve aynı anda en fazla 10000 port taranabilir.

## Çıkış kodları

| Kod | Anlamı |
| --- | --- |
| 0 | `check`: sorun yok. `ping`: en az bir yanıt. `ports`: tarama çalıştı (açık portlar veri olup başarısızlık değildir). `health`: her kontrol tamam veya bilgi |
| 1 | `check`: uyarılar. `ping`: yanıt yok. `health`: en az bir uyarı |
| 2 | `check`: kritik bir sorun (ağ geçidi yok, ağ geçidine ulaşılamıyor, DNS hatası). `health`: en az bir başarısız kontrol |
| 64 | Hatalı komut satırı (ileti stderr'de) |
| 70 | Beklenmeyen hata (ileti stderr'de), örneğin `support-bundle` dosyasını yazamıyor |
| 130 | Ctrl+C ile durduruldu |

## Her komut için seçenekler

- `--json`, stdout'a tam olarak bir JSON belgesi yazdırır, başka hiçbir şey yazdırmaz.
- `--mask`, uygulamanın raporlarındaki gizlilik maskesiyle aynı şekilde MAC adreslerini, genel IP adreslerini ve bilgisayar adını gizler. Özel adresler ve tanınmış genel DNS sunucuları okunabilir kalır.
- `--quiet` hiçbir şey yazdırmaz; yalnızca çıkış kodu ayarlanır. Hatalar yine stderr'e gider.

Seçenekler komuttan önce veya sonra yazılabilir: `python main.py check --json` ile `python main.py --json check` aynı işi yapar. `--mask` yalnızca MAC
adreslerini, genel IP adreslerini ve bilgisayar adını gizler; uygulamanın raporlarının ve destek paketinin gizlediği ana
klasör yolunuzu veya hesap adınızı gizlemez.

## JSON yapısı

```json
{
  "tool": "network-test-tool",
  "version": "0.9.1",
  "command": "check",
  "exit_code": 0,
  "result": { }
}
```

`result` komuta bağlıdır:

- `check`: `status`, `info` (hostname, gateway, dns, connections, interfaces, timestamp), `issues`, `path`
- `ping`: `host`, `count`, `responses`, `statistics`, `timestamp`. Ana bilgisayar adı çözümlenemezse yankı isteği gönderilmez, metin çıktısı `Could not resolve host AD` der, sonuçta bu iletiyi taşıyan bir `error` alanı bulunur ve çıkış kodu 1 olur
- `ports`: `host`, `scanned`, `open`, `closed`, `errors`
- `health`: `counts` (duruma göre kontroller) ve `checks`
- `support-bundle`: `path`, `files` (zip içindeki adlar) ve `masked`

`version`, Hakkında penceresinde görünen sürümdür; bu yüzden sürüm etiketi olmadan yapılmış bir derleme kendi derleme
etiketini de gösterir (örneğin `0.9.1+dev.3ce3dc8`).

Beklenmeyen bir hata olduğunda belgede `result` yerine bir `error` alanı bulunur ve `exit_code` 70 olur.

Bir betikte örnek:

```
python main.py check --json --mask > check.json
if ($LASTEXITCODE -ge 2) { Write-Host "Critical network problem" }
```
