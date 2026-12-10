# Troubleshooting and FAQ

**Every ping shows "timeout" although the internet works.**
Ping may be blocked by a firewall on the path or on the target. Try another host (8.8.8.8,
1.1.1.1). On Linux the app runs system tools in English (`LC_ALL=C`) so their output can be
read on any system language; if you build your own version, keep that.

**Renew IP, Release IP or Flush DNS fails.**
These change system settings. On Linux they use NetworkManager and systemd-resolved and may
show a password dialog; without NetworkManager the app falls back to `dhclient`. On Windows,
run the app as administrator.

**"Traceroute command not found."**
Install it: `sudo dnf install traceroute` (Fedora), `sudo apt install traceroute`
(Debian/Ubuntu). On Windows `tracert` is always present.

**NetBIOS lookup is not available.**
Linux needs `nmblookup` from the `samba-client` package.

**The speed test result is much lower than my line speed.**
The app picks the nearest server from speedtest.net's current list. Lower results can come
from Wi-Fi, a busy server, or the speed test client itself on very fast lines. Compare with
an [iPerf3](User-Guide-iPerf3.md) test to a nearby server with 4 or more streams.

**iPerf3 says the server is busy.**
Public servers run one test at a time. The app tries the next port of the server's range
automatically; if all are busy, pick another server or try again later.

**Other devices cannot reach my iPerf3 server.**
Open the port in the firewall (for example `sudo firewall-cmd --add-port=5201/tcp`) and use
this computer's local IP address shown on the Server tab.

**The internet drops for a few seconds and a DNS flush or IP renew helps for a while.**
Run the [Network health](User-Guide-Network-Health.md) scan. Leftovers of a removed VPN
(routes, DNS servers, adapters) are a common cause. Then record a monitor session while the
problem happens to see which layer fails.

**Where are my logs and settings?**
See [Reports, exports and log files](Reporting.md) and the file table in
[Installation and setup](Installation.md).

**The window does not fit my screen.**
The minimum window size is 720 × 760 pixels, so the app also fits a portrait
(vertical) monitor. On a narrow window, side-by-side panels stack, toolbars wrap and
each page scrolls. If a screen is still too small, lower the display scaling.

**Is there a log file?**
Yes. The app writes `network-test-tool.log` (rotating, 1 MB with three backups) to its state folder. It does not record MAC addresses. Set the environment variable `NTT_DEBUG=1` before starting the app to add debug detail.

**On Linux the app does not start and the message mentions "xcb" or "Could not load the Qt platform plugin".**
Qt 6.5 and newer need `libxcb-cursor0` (package `xcb-util-cursor` on Fedora) and a few
other system libraries. See "Option 2: run from source" in [Installation and setup](Installation.md)
for the full list. Starting the app from a terminal shows the exact missing library.

**The ready targets show no default gateway.**
The gateway is read from the system's routing table. When none is found (no network, or on macOS
where the gateway lookup needs the optional `netifaces` package), only the fixed targets are offered;
type the address yourself.

**Scan local network does not list a device I know exists.**
The scan pings the private /24 network of the active adapter, then reads the ARP table. A device that is switched off,
on another network segment (a guest network, another VLAN) or outside the /24 that holds this computer's
address will not appear. See [Diagnostic tools](User-Guide-Diagnostic-Tools.md).

**A Valve relay shows "No reply" in the Game connection scan.**
That relay filters ping. It is not packet loss on your connection and is left out of the ranking; see
[Game connection](User-Guide-Game-Connection.md).

**The History page is empty.**
Results are kept only for finished tests, and only while **Keep test results in the local history** is on in
**File > Settings**. See [History](User-Guide-History.md).

**The window is in the wrong language.**
Choose **System default**, **English** or **Türkçe** in **View > Language** or **File > Settings**. The window is rebuilt at once.

**How do I know whether a newer version exists?**
Choose **Help > Check for updates...**. The app never checks by itself; see [Privacy and security](Security.md).

**I need to send logs to someone who helps me.**
Choose **Help > Save support bundle...**, review the zip and send it; see [Reports, exports and log files](Reporting.md).
