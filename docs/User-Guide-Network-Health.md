# Network health

## Health scan

The page has three tabs: **Health scan**, **Connection monitor** and **Wi-Fi walk test**.

Press **Run scan** to look for configuration problems that ping tests miss. It takes 5–15 seconds and changes
nothing. Each check shows **OK**, **Info**, **Check** (worth a look) or **Problem**, the
evidence, and a fix.

| Check | What it finds |
|---|---|
| Routing table | No default route; routes that point to an adapter that is down; `0.0.0.0/1` + `128.0.0.0/1` routes or extra routing rules left by a VPN. |
| DNS servers | Sends a real DNS query to every configured server and reports the ones that do not answer (a common VPN leftover that causes multi-second stalls). |
| VPN and virtual adapters | VPN adapters (tun, tap, WireGuard, Wintun…) and VPN profiles that are present but not connected. |
| Proxy settings | System or environment proxies; an unreachable proxy breaks web traffic while ping still works. |
| Packet size (MTU) | Large packets dropped silently (MTU black hole). A correctly reported path MTU such as 1492 (normal on PPPoE) is shown as Info. |
| IPv6 connectivity | An IPv6 route without working IPv6, which makes connections wait before falling back to IPv4. |
| resolv.conf (Linux) | A `/etc/resolv.conf` written by a VPN tool instead of the system resolver. |
| Winsock catalog (Windows) | Non-Windows network providers registered by VPN or security software. |

Checks with a fix offer a **Renew IP** or **Flush DNS** button. Run the scan again afterwards.

When a scan has finished, **Copy report** copies the result as text and **Export report** saves it as a
`.txt` file (default name `health-scan-<date>-<time>.txt`). The report starts with the application
version and the date and time. Both buttons are unavailable while a scan runs.

Typical case: a VPN was uninstalled, and the internet now drops for a few seconds every
now and then, and a DNS flush or IP renew helps for a while. The scan shows the leftover
route, DNS server or adapter that causes it.

## Connection monitor

Watches the connection continuously and records every outage.

- **Probe every** 1–10 seconds: the gateway (ping), the DNS server (a real DNS query) and
  the internet (ping to 1.1.1.1 or 8.8.8.8). An **Extra host** (for example a game or work
  server) can be added.
- **Outage after** 1–3 failed probes in a row. Single lost probes count as loss, not as an
  outage.
- Every outage is classified by layer:
  - **Local network**: the gateway did not answer (cable, Wi-Fi, adapter or router);
  - **Internet provider**: the gateway answered but the internet did not;
  - **DNS**: the internet answered but name lookups failed.
- Adapter state, IP address and default gateway changes are recorded as events.
- The availability chart shows the last 600 probes per target (green answered, red not).
- Everything is written to CSV files in the log folder (under **Save CSV log to**; **Browse...** changes it, **Open log folder**
  opens it): `connection-monitor-<date>-<time>.csv` and `…-events.csv`. With the log folder field left empty,
  no CSV is written.

Start it with **Start monitor**. It keeps running when you switch pages.

## Recording sessions

To get a report for a specific time, for example during a video call:

1. Optionally type a label, then press **Start recording**. If the monitor is not running,
   it starts and stops again with the session.
2. Press **Stop recording** when you are done.
3. The report opens: duration; per target the loss, min / average / p95 / max latency and
   jitter; every outage with start, end, duration and layer; adapter changes; and a
   verdict (stable, packet loss, latency spikes or unstable).

The report is saved as `monitor-session-<date>-<time>.html` (the report to read and
share), `.md` (the same as plain text) and `.csv` (every sample). The report window shows
the file names; **Open report** opens the HTML report in your browser, **Open file** the
Markdown file and **Open folder** the folder.

The HTML report has these sections: **Result** (the verdict and its explanation), key
facts, a **Timeline** of outages and adapter changes, **Loss over time** (one strip per
target showing when probes failed; each square is one probe, and on long sessions several
probes share a square, at most 120 squares per strip), **Targets** (loss, latency and jitter per target),
**What we know, what we don't**, and **Next steps**. It is a single file that works
offline (no scripts, nothing loaded from the internet), follows your system's light or
dark mode, and can be mailed as it is or printed (or saved as PDF) from the browser.

Past sessions are listed in the **Sessions** table and under Recent tests on
the Dashboard. If you close the app during a recording, what was recorded so far is saved.

## Wi-Fi walk test

Shows how strong the Wi-Fi signal is in each room and where this computer switched to another
access point. Use it on a laptop that is connected to the Wi-Fi network you want to test. The test
only reads what the Wi-Fi adapter already reports; it sends no traffic and does not scan.

1. Open the **Wi-Fi walk test** tab and press **Start walk**. The first spot is called "Start".
2. Walk to a room. Type its name (for example "Kitchen") and press **Mark spot**. Do this in
   every room; the samples taken after the press belong to the new spot.
3. Press **Stop** when you are done. The app takes one sample per second and stops by itself after
   two hours.
4. Read the result. **Copy report** copies it as text and **Export CSV** saves every sample.

The walk does not start when the computer is not connected to Wi-Fi, has no Wi-Fi adapter, or
cannot read the details. On Windows 11 24H2 and later, Windows hides the network name and access
point from desktop apps unless **Let desktop apps access your location** is on; the page then shows
a notice with a button that opens the location settings.

How to read the result: the chart shows the signal in dBm over time with marks for spots and
access point changes. The table gives each spot's average and weakest signal and a quality, based
on the average:

| Quality | Average signal | Meaning |
|---|---|---|
| Good | -60 dBm or higher | fast and stable, fine for video calls |
| Fair | -70 dBm up to -60 dBm | works, but speed and calls can suffer |
| Weak | below -70 dBm | drops and slow transfers are likely |

Closer to zero is stronger. The roams table lists each time the computer moved from one access
point to another, with the time and the spot. Moving between access points while walking is
normal when the network has several; switching back and forth in one place, or a long weak stretch
before the switch, means the computer holds on to a distant access point.

If a spot is weak:
- Move the router or access point closer to that area, and away from walls, metal and appliances.
- Add an access point (or a mesh node) between the router and the weak area, connected by cable if
  you can.
- Near the router, prefer the 5 GHz band: it is usually faster there. Farther away, 2.4 GHz usually
  reaches further through walls but is slower and more crowded.

Data stays in memory and is discarded when you start a new walk or close the app, unless you export
it. The CSV contains the network name and the access point addresses, and the copied report contains
the access point addresses, so think before you send them to someone else (see
[Privacy and security](Security.md)).
