# Diagnostic tools

## Diagnose host

Checks one address or name with **ping** (20 replies) and **trace route** (up to 15 hops)
at the same time.

1. Type a host name or IP address (for example `8.8.8.8` or `example.com`) and press
   **Run** (or Enter). Switch **Ping** or **Trace** off to run only one of them. Hosts you tested
   before are offered while you type.
2. While it runs, the latency chart fills in reply by reply and the route grows hop by hop.
   **Stop** ends both.
3. Results: sent / received / lost, min / avg / max latency, number of hops and hops that
   did not reply.

**Ready targets** under the host field offer your default gateway (when one is detected),
Google DNS (`8.8.8.8`), `google.com` and `claude.ai`. Click one to fill the host field, then press
**Run**; nothing starts by itself, and a host is contacted only when you run the test. With an empty
field, the detected gateway is shown as a hint.

Reading the results:

- **Lost replies** (yellow) mean packet loss on the way to that host.
- A hop marked **timeout** followed by hops that answer is usually harmless: many routers
  do not answer trace probes. The note under the route says so when it happens.
- If the name cannot be resolved, the app checks your gateway and DNS server and offers
  **Flush DNS and retry**, **Run troubleshooter** or **Try 8.8.8.8 instead**.

**Export** saves the replies and the route as a text file; **Run again** repeats the test. Each finished
test is added to [History](User-Guide-History.md) and to **Recent tests** on the Dashboard.

## Port scanner

Checks which TCP ports accept connections on a host.

- Type the host, pick a preset (Common, Web, FTP, Mail, Database, Remote, All Common (1-1024)) or
  **Custom range...** (a first and a last port), set the timeout per port (0.1 to 10 seconds, default 1)
  and press **Scan** (or Enter in the host field). Ports are scanned in parallel; **Stop** ends the scan.
- Up to 64 ports are shown as tiles; larger scans as a port map (green = open).
- The table lists open ports with their usual service name; **Copy** copies `host:port`. **Export**
  saves the open ports and a summary as a text file.
- **Ready targets** offer your default gateway (when detected) and this PC (`127.0.0.1`); click one to
  fill the host field. Google and Claude are not offered for port scans.

Only scan systems you own or are allowed to test.

## Speed test

Measures download, upload and ping to the nearest speedtest.net server.

- **Start speed test** runs the full test: server selection, ping, download, upload. The
  gauge and the throughput chart update live; **Stop** cancels.
- **Latency only** sends 10 pings to the internet ping host (8.8.8.8 unless changed in
  [Settings](User-Guide-Settings.md)) and charts them live.
- After a test, **Run again** repeats the same kind of test, **Speed test** and **Latency test** in the
  header switch to the other kind, and **Export** saves the log as a text file.

The live chart shows the traffic of your network interface (sampled every 0.5 s), so short
peaks can be higher than the final result, which is speedtest.net's own measurement. For
the most accurate throughput between two points, use [iPerf3](User-Guide-iPerf3.md).

### Bufferbloat

Bufferbloat is the extra delay a busy connection adds when a router queues too much data.
It shows as lag in games and choppy calls while someone downloads or uploads.

The full speed test measures it without extra traffic: while the download and upload run,
a ping to the internet ping target is sent about four times a second, and its median is
compared with the idle median measured before the test. The larger of the two increases
(download or upload) is graded with the scale commonly used by public bufferbloat tests:

| Grade | Added latency |
| --- | --- |
| A | under 5 ms |
| B | under 30 ms |
| C | under 60 ms |
| D | under 200 ms |
| F | 200 ms or more |

With fewer than 3 idle or 3 loaded replies the result is shown as "not measured". The
result appears as one row below the server details and in the exported log.

For grade C or worse, turn on SQM / Smart Queue / QoS on your router (for example fq_codel
or CAKE) and set its speed limits a little below your real line speed.

## Advanced

The page has six tabs. The first five only read from your system or look something up; the VPN
comparison pings the internet ping target.

- **ARP table:** devices this computer has talked to on the local network (IP, MAC,
  dynamic or static, interface). **Refresh** reads the table again; **Ping** on a row opens Diagnose host
  for that address.

  **Scan local network** (below the table) lists the devices on your own network, including ones
  this computer has not talked to yet:
  1. Press **Scan local network**. The app finds the private network of an active adapter and
     sends one ping to each of its addresses (at most 254, a /24; a larger network is narrowed to
     the /24 that holds this computer's address). If this computer has several networks, the app asks
     you to choose one from the list and to press the button again.
  2. It then reads the ARP table and looks up a name for each device (reverse DNS, asked of your
     system DNS server, for about three seconds in total). **Cancel** stops the scan.
  3. The table shows IP address, name, MAC address, whether the device **Responded** to the ping,
     and a note for **This PC** and the **Gateway**. **Copy list** copies it as plain text.

  A device that ignores ping can still appear through the ARP table (with **No** under Responded),
  because the ping makes this computer ask for its hardware address; a device that is switched off or
  on another network segment will not appear. A missing name means the DNS server does not know that address. Use the scan only on
  networks you own or are allowed to scan: pinging a network without permission can be against its
  owner's rules or the law.
- **Connections:** open network connections with process, PID, protocol, local and remote
  address and state. The filter field matches process, PID, address, port or state; the **All** /
  **Established** / **Listening** chips show the count of each and narrow the list. **Refresh** reads
  the connections again. The process name is shown as a dash when the system does not let the app see it.
- **NetBIOS:** type an IP address and press **Lookup** to read the Windows name table of that address;
  **Ping this IP** opens Diagnose host. It needs `nmblookup` on Linux (the page says so when it is missing).
- **Internet address:** press **Check** to see the public address the internet sees for this
  computer (with the provider name when it can be found, and a **Copy** button), what kind of
  connection you have, whether IPv6 works, and this computer's local addresses and gateway.
  **Copy summary** copies the result as plain text. How to read the connection type:
  - *Direct public address:* this computer holds the public address itself. Incoming connections
    reach it unless a firewall blocks them.
  - *Behind one router (normal):* one router shares the public address. Games and remote access need
    a port forward on the router or UPnP. No sign of carrier-grade NAT was found.
  - *Carrier-grade NAT (CGNAT):* your provider shares one public address between many customers
    (the address of this device or of an early hop is in 100.64.0.0/10). Port forwarding on your own
    router cannot work. Ask the provider for a public (static) address, or use a relay or VPN service.
  - *Double NAT:* the first hop behind your router is a 192.168.x.x address from a different
    network than this computer's own, so a second home router translates the traffic. Forward the
    ports on both, or put the second router in bridge or access-point mode.
  - *Possibly double NAT:* a private address (for example 10.x or 172.16-31.x) was seen behind the
    router. That can be a second router at home, but it is also common inside a provider's own
    network on PPPoE and fiber lines, so it is not proof. To confirm, open the router's status page
    and compare its WAN or Internet address with the public address shown here: if they are the same,
    there is no double NAT and nothing needs to change. Only if the WAN address is private, put the
    second device in bridge or access-point mode, or forward the ports on both.
  - *Could not determine:* the public address was not found (check the internet connection and that
    UDP port 3478 is not blocked).

  Limits: everything is seen from the inside. A carrier-grade NAT that does not answer traceroute, or
  one that uses public-looking addresses, cannot be seen, so "Behind one router" means "no sign of
  CGNAT", not proof that there is none. The check asks the Microsoft Teams STUN server for the public
  address, looks at the first four hops toward the internet test target, and tests IPv6 only when the
  computer has a global IPv6 address.
- **DNS comparison:** press **Start** to time the system's DNS servers against Cloudflare (1.1.1.1),
  Google (8.8.8.8) and Quad9 (9.9.9.9). Each server is asked for the DNS test name from Settings,
  microsoft.com, cloudflare.com and wikipedia.org, three rounds each, one query at a time. The table
  shows the median, average, fastest and slowest answer and how many queries failed; the system DNS
  rows are marked, the fastest row is highlighted, and a sentence under the table says whether to keep
  the system DNS or try a public one. DNS speed affects how fast names resolve, not download speed, so
  a faster DNS server will not raise your Mbps. **Cancel** stops the run and keeps what was measured.
- **VPN comparison:** shows what a VPN changes on your connection. You measure once without the
  VPN and once with it; the app compares the two. The app never connects or disconnects a VPN, you
  do that yourself between the two measurements.
  1. With the VPN off, press **Measure** under **Without VPN** and wait for it to finish. **Cancel** stops it; a cancelled measurement is not kept.
  2. Connect your VPN, then press **Measure** under **With VPN**.
  3. The card **What the VPN changes** shows a verdict, the change in latency, packet loss, jitter and
     DNS speed, and whether the public address and the provider changed. **Copy summary** copies
     both measurements and the verdict as plain text; **Clear** discards both.

  What one measurement does:
  - Asks the Microsoft Teams STUN server for the public address and, when one is found, asks Team
    Cymru's DNS service for the provider name (the same lookups as **Internet address**, without the
    trace route).
  - Lists the VPN or virtual adapters that are up and hold a real IPv4 address (not 169.254.x.x).
  - Sends 10 pings, 0.2 seconds apart (1 second wait for each reply), to the internet ping target
    from Settings (8.8.8.8 by default) and works out packet loss, average, minimum and maximum
    latency and jitter.
  - Times the fastest of your system DNS servers: 2 rounds over the DNS test name from Settings,
    microsoft.com, cloudflare.com and wikipedia.org. Public resolvers are not asked.

  How the verdict is chosen (after minus before, checked in this order):

  | Verdict | When |
  | --- | --- |
  | Not enough data | The two measurements cannot be compared: one is missing, packet loss is missing, or neither the public address nor a new VPN adapter can be compared. |
  | No VPN effect seen | The public address did not change and no new VPN adapter appeared. |
  | VPN loses packets | Packet loss is up by 2 percentage points or more. |
  | VPN is much slower | Average latency is up by 100 ms or more. |
  | VPN is slower | Average latency is up by 30 ms or more. |
  | VPN works well | None of the above. |

  Limits:
  - A split-tunnel VPN sends only some traffic through the tunnel. The public address may then stay
    the same although the VPN is connected, and the result reads "No VPN effect seen".
  - VPN adapters are recognised by their name (for example `tun`, `wg`, `ppp`, `tailscale`,
    `nordlynx`); on Windows the adapter description is checked as well. On Linux only the name is
    used, so an adapter with an unusual name is not seen. The public address still shows a change.
  - If a VPN adapter is already active during the first measurement, the result says so; disconnect
    the VPN before measuring without it.
  - Ping goes to one target only and one measurement is a few seconds long. Treat it as a sample, not
    a benchmark; measure again if the result surprises you.
  - Nothing is written to disk and nothing is added to History. Both measurements stay in memory until
    you press **Clear** or close the app.

## Troubleshooter

Press **Start troubleshooting** to run a fixed sequence in about 30 seconds: device and network
information, ping to the gateway, the primary DNS server and the internet ping host (8.8.8.8 by
default), and a trace route to the secondary ping host (1.1.1.1 by default; both are set in
[Settings](User-Guide-Settings.md)). The checklist shows each step's result; the log shows the raw
output; **Suggestions** explain failed steps with a button for the matching fix (**Flush DNS**,
**Open Diagnose host**). **Run again** repeats it and **Export log** saves the log.
