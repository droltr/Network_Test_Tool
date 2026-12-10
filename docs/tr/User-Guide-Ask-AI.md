# Yapay zekâya sor

**Yapay zekâya sor** (menünün altında veya **Git > Yapay zekâya sor**), sonuçlarınızı hâlihazırda kullandığınız yapay zekâ
asistanı için hazırlar: ChatGPT, Claude, Gemini veya başka biri. Uygulamanın kendi yapay zekâsı
yoktur ve hiçbir yere bir şey göndermez; paketi kendiniz yapıştırır veya eklersiniz.

## Pakete neler girer

- **Sistem, ağ bilgileri ve algılanan sorunlar:** işletim sistemi, ağ bağdaştırıcıları,
  ağ geçidi, DNS sunucuları, gecikmeleriyle bağlantı yolu ve Pano'daki sorunlar.
- İşaretlediğiniz **son test sonuçları**: Sunucu tanılama, Port taraması, Hız testi, iPerf3 ve
  izleme oturumları.
- **Bu oturumdaki günlükler:** varsa Sorun giderici günlüğü, Ağ sağlığı taraması,
  Bağlantı izleme özeti ve son oturum raporu.
- **Asistan için yönergeler:**
  - **Basit açıklama:** sade bir dille sonuç, kanıtlarıyla sorunlar, adım adım çözümler
    (en kolayı önce) ve sıradaki çalıştırılacak test.
  - **Uzman analizi:** katman katman inceleme, kanıtlarla sıralanmış kök neden adayları,
    anormallikler (VPN kalıntıları, ölü DNS, yeniden iletimler, MTU) ve kesin komutlar.
- **Sorunuz** (isteğe bağlı) ve yanıtın hangi **dilde** olacağı.

Paket, tüm verileri bir JSON bloğunda taşıyan bir Markdown dosyasıdır; bunu tüm büyük
asistanlar iyi okur.

## Gizlilik

Varsayılan olarak açık olanlar:

- **MAC adreslerini maskele** → `MAC_1`, `MAC_2`…
- **Genel IP adreslerini maskele** → `PUBLIC_IP_1`… Yerel adresler (192.168.x.x, 10.x.x.x)
  ve bilinen genel DNS sunucuları (8.8.8.8, 1.1.1.1…) analiz için önemli olduğundan görünür kalır.
- **Bilgisayar adını maskele** → `HOSTNAME`.

Ana klasör yolunuz ve hesap adınız pakette her zaman gizlenir (örneğin kaydedilmiş bir izleme raporunun yolunda);
bunun için bir anahtar yoktur.

Önizleme, nelerin paylaşılacağını tam olarak gösterir.

## Gönderme

- **Panoya kopyala**, ardından asistanınıza yapıştırın.
- **Klasöre kaydet**, `network-diagnostics-<date>-<time>.md` dosyasını kayıt klasörüne yazar.
- **Farklı kaydet…** dosya adını ve konumu seçmenizi sağlar.

Ardından dosyayı asistanınıza ekleyin veya metni yapıştırıp gönderin. Yanıtı verilerle
karşılaştırarak kontrol edin: yönergeler asistandan kanıtı varsayımdan ayırmasını ister,
ancak yine de yanılabilir.
