"""Qt-free helpers for the help dialog: which Markdown file or built-in text a topic uses.

The English pages live in docs/<name>.md; translations live in docs/<language>/<name>.md (for example
docs/tr/Home.md). A translation is used when the interface language is not English and the file exists;
everything else falls back to the English page, so a missing translation never leaves a topic empty.
"""
import os

from utils import i18n
from utils.paths import resource_path

DEFAULT_LANGUAGE = "en"

BUILTIN_TOPICS = {
    "User-Guide-Office-Apps.md": """# Office apps

Finds where problems with **Microsoft 365, Teams and Zoom** come from: your Wi-Fi, the local network and
router, the internet provider, the company network (VPN, proxy, firewall) or the service itself.

## Quick check

About 10 to 30 seconds (longer when the router does not answer ping). Measures the Wi-Fi link, pings the router and the internet, looks up names, and tests
every Microsoft 365, Teams and Zoom address once, including the UDP ports calls use. The result names the
layer with the problem and says what to do.

## Record a meeting

Press **Start recording** before a call and **Stop recording** after it. While it runs you see the
latency to the router, the internet and the call relays, the Wi-Fi signal and every event (roams,
disconnects, signal drops, outages, service failures). After you stop, the report lists the findings and
which losses happened at the same time as a Wi-Fi event.

## Organization domain (optional)

Your company's Microsoft 365 name, for example `contoso` or `contoso.sharepoint.com`. It adds your
SharePoint and OneDrive addresses to the checks. It is saved on this computer only.

## Reading the result

- **Wi-Fi**: signal in dBm (-70 or lower is weak), band and channel, how crowded the channel is, roams.
- **Local network** and **Internet**: packet loss, average delay and jitter.
- **Microsoft 365, Teams, Zoom**: each tested address with its time; for calls, the delay, jitter and
  loss to the media relays and an estimated call quality (MOS). The estimate uses network numbers only.

If Windows hides the Wi-Fi details, turn on *Settings > Privacy & security > Location > Let desktop
apps access your location* (the page has a button for it).

**Open report** saves the report as HTML, Markdown and JSON in your report folder and opens it.
**Copy summary** copies it as Markdown, for example for a ticket to IT. Nothing on your computer is changed.
""",
}

# Turkish versions of the built-in fallback pages (same rule: a file in docs/tr/ or docs/ always wins)
BUILTIN_TOPICS_TR = {
    "User-Guide-Office-Apps.md": """# Ofis uygulamaları

**Microsoft 365, Teams ve Zoom** sorunlarının nereden geldiğini bulur: Wi-Fi, yerel ağ ve yönlendirici,
internet sağlayıcı, şirket ağı (VPN, proxy, güvenlik duvarı) veya hizmetin kendisi.

## Hızlı kontrol

Yaklaşık 10 ile 30 saniye sürer (yönlendirici ping'e yanıt vermiyorsa daha uzun). Wi-Fi bağlantısını ölçer,
yönlendiriciye ve internete ping atar, adları çözer ve aramaların kullandığı UDP portları dahil her Microsoft 365,
Teams ve Zoom adresini bir kez dener. Sonuç sorunlu katmanı söyler ve ne yapılacağını anlatır.

## Toplantıyı kaydet

Aramadan önce **Kaydı başlat**, sonra **Kaydı durdur** düğmesine basın. Kayıt sürerken yönlendiriciye, internete
ve arama aktarma sunucularına gecikmeyi, Wi-Fi sinyalini ve her olayı (dolaşım, bağlantı kopması, sinyal düşüşü,
kesinti, hizmet hatası) görürsünüz. Durdurduktan sonra rapor bulguları ve hangi kayıpların bir Wi-Fi olayıyla aynı
anda olduğunu listeler.

## Kuruluş alan adı (isteğe bağlı)

Şirketinizin Microsoft 365 adı, örneğin `contoso` veya `contoso.sharepoint.com`. SharePoint ve OneDrive adreslerinizi
kontrollere ekler. Yalnızca bu bilgisayarda saklanır.

## Sonucu okuma

- **Wi-Fi**: dBm cinsinden sinyal (-70 veya daha düşüğü zayıftır), bant ve kanal, kanalın ne kadar kalabalık olduğu, dolaşım.
- **Yerel ağ** ve **İnternet**: paket kaybı, ortalama gecikme ve jitter.
- **Microsoft 365, Teams, Zoom**: her adres süresiyle; aramalar için medya aktarma sunucularına gecikme, jitter ve
  kayıp ile tahmini arama kalitesi (MOS). Tahmin yalnızca ağ sayılarını kullanır.

Windows Wi-Fi ayrıntılarını gizliyorsa *Ayarlar > Gizlilik ve güvenlik > Konum > Masaüstü uygulamalarının konumuma
erişmesine izin ver* seçeneğini açın (sayfada bunun için bir düğme var).

**Raporu aç** raporu rapor klasörünüze HTML, Markdown ve JSON olarak kaydeder ve açar.
**Özeti kopyala** özeti Markdown olarak kopyalar, örneğin BT'ye göndereceğiniz bir talep için. Bilgisayarınızda hiçbir şey değiştirilmez.
""",
}


def docs_dir():
    return resource_path("docs")


def topic_path(filename, language=None):
    """Absolute path of the Markdown file to show for `filename` (a bare name such as "Home.md").

    Uses docs/<language>/<filename> when the language is not English and that file exists, otherwise
    docs/<filename>. `language` defaults to the current interface language.
    """
    if language is None:
        language = i18n.language()
    if language and language != DEFAULT_LANGUAGE:
        localized = os.path.join(docs_dir(), language, filename)
        if os.path.isfile(localized):
            return localized
    return os.path.join(docs_dir(), filename)


def builtin_text(filename, language=None):
    """Built-in fallback text for a topic missing from docs/, in the language when there is a version of it."""
    if language is None:
        language = i18n.language()
    if language == "tr" and filename in BUILTIN_TOPICS_TR:
        return BUILTIN_TOPICS_TR[filename]
    return BUILTIN_TOPICS.get(filename)
