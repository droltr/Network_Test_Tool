# Privacy and security

## What stays on your computer

Settings, recent results, reports, monitor logs and AI packages are stored only on this
computer (see [Reports, exports and log files](Reporting.md)). The app has no account, no
telemetry and no AI service of its own.

## What the app contacts

Only what you test, plus a few fixed addresses for reachability:

| Feature | Contacts |
|---|---|
| Dashboard, Troubleshooter, Connection monitor | your gateway, your DNS servers, 8.8.8.8, 1.1.1.1, google.com (name lookup and a small web request); the last three are the defaults of the test targets in [Settings](User-Guide-Settings.md), and `http://www.google.com` is the default web test address |
| Diagnose host, Port scanner, Advanced | the host you enter. The ready targets under the host field only fill it in: Diagnose host lists your detected default gateway, `8.8.8.8`, `google.com` and `claude.ai`; Port scanner lists the gateway and this PC (`127.0.0.1`). A host is contacted only when you press Run or Scan, and the gateway is read from the routing table without sending anything |
| Speed test | speedtest.net (server list and the chosen test server) |
| iPerf3 | the iperf3 server you choose (TCP, or UDP on the same port number when you pick UDP); `export.iperf3serverlist.net` when you press Refresh list |
| Advanced, Internet address | the Teams STUN server `worldaz.tr.teams.microsoft.com` (UDP 3478); up to four trace hops toward the internet test target (see Settings); TCP 53 to Cloudflare's IPv6 resolver `2606:4700:4700::1111`, only when this computer has a global IPv6 address; the provider lookup through Team Cymru's DNS service (`origin.asn.cymru.com`, `asn.cymru.com`), only when a public address was found |
| Advanced, DNS comparison | UDP 53 queries for the DNS test name (Settings), `microsoft.com`, `cloudflare.com` and `wikipedia.org` to your system DNS servers, 1.1.1.1, 8.8.8.8 and 9.9.9.9 (Quad9 is contacted only by this tool); one query at a time, nothing stored |
| Office apps | your gateway, 1.1.1.1 (8.8.8.8 if that does not answer), your DNS server, and the Microsoft 365, Teams and Zoom hosts: `login.microsoftonline.com`, `outlook.office365.com`, `microsoft.sharepoint.com`, `oneclient.sfx.ms`, `www.microsoft365.com`, `teams.microsoft.com`, `teams.cloud.microsoft`, `worldaz.tr.teams.microsoft.com` (STUN on UDP 3478 and TCP 443) and `zoom.us` (ports 443, 8801); with an organization domain also `<name>.sharepoint.com` and `<name>-my.sharepoint.com` |
| Office apps, Microsoft's address list | `endpoints.office.com`, at most once a day (see [Office apps](#office-apps)) |
| Advanced, VPN comparison | per measurement: the Teams STUN server `worldaz.tr.teams.microsoft.com` (UDP 3478); Team Cymru's DNS service (`origin.asn.cymru.com`, `asn.cymru.com`) when a public address was found; 10 pings (ICMP echo) to the internet ping target (see Settings); UDP 53 queries for the DNS test name (Settings), `microsoft.com`, `cloudflare.com` and `wikipedia.org` to your system DNS servers only. Nothing is stored; the app never connects or disconnects a VPN |
| Game connection | `api.steampowered.com`: one HTTPS GET of `/ISteamApps/GetSDRConfig/v1/?appid=<id>` for the relay list of the chosen game (730 Counter-Strike 2, 570 Dota 2, 1422450 Deadlock), sent with `User-Agent: network-test-tool`; the answer is cached in the app's state folder, one file per game. Then pings to Valve relays and to the routers on the path to the chosen server. See [Game connection](User-Guide-Game-Connection.md) |
| Advanced, ARP table, Scan local network | one ping (ICMP echo) to each address of this computer's own private /24 network (at most 254), then name lookups (reverse DNS) for the devices found, sent to your system's DNS server; the ARP table is only read from the system |
| Network health, Wi-Fi walk test | nothing: the Wi-Fi details are read from the system once per second and no packet is sent |
| Help, Check for updates | `api.github.com`: one HTTPS GET for the latest release of the public repository, only when you choose the menu entry |
| Ask AI agent | nothing — you copy or save the package yourself |

## Office apps

The checks are one name lookup, one connection, one handshake, one page request (through your
system proxy, no sign-in, no cookies, response body not read) or one 20-byte STUN request per
address; a recording sends at most one probe per second per target and repeats the service
checks every 60 seconds. Your organization domain is only used to form the two SharePoint host
names and is saved on this computer. The Wi-Fi information is read from Windows, `nmcli`/`iw` or
`system_profiler`; the app never connects, disconnects or scans. Report files go to the report
folder; a recording also writes CSV logs to `office-logs` in the app's state folder (see
[Reports, exports and log files](Reporting.md)). The HTML and Markdown reports mask public IPs,
MAC addresses, the computer name, your home folder path and your account name; the JSON file and the CSV logs do not.

To know which Microsoft 365 addresses Microsoft currently marks as "Optimize", the Office apps page
downloads Microsoft's public endpoint list once per quick test or recording, and at most once a day:
a single HTTPS GET to `https://endpoints.office.com/endpoints/worldwide?clientrequestid=<GUID>`
with the header `User-Agent: network-test-tool`, a 5-second time limit and no cookies, no body and
no sign-in. The GUID is random, is created once on this computer (file `m365-client-request-id.txt`
in the app's state folder) and is the request id Microsoft's web service asks for; it is not
derived from your name, computer, network or organization, and the organization domain is not
sent. The answer is cached in the state folder (`m365-endpoints.json`). The page works without
it: when the download fails, the last cached copy or the list bundled with the app is used and the
report says which one was used.

## Update check

Help > Check for updates... is the only way the app looks for a new version. It never runs on its
own, at start-up or in the background. One HTTPS GET goes to
`https://api.github.com/repos/droltr/Network_Test_Tool/releases/latest` with a 6-second time limit.
The only identifying header is `User-Agent: NetworkTestTool/<version>` (the app name and its version);
there is no account, no cookie, no computer name and no id of any kind. The answer is compared with
the installed version and then discarded; nothing is stored. Nothing is downloaded or installed: if a
newer version exists, a button opens the releases page in your browser, and only when you click it.

## Wi-Fi walk test

The samples (network name, access point address, signal, channel, band and link rates, one per
second, at most two hours) are kept in memory only while the page shows them. A new walk, or closing
the app, discards them. A file is written only when you press **Export CSV** and choose a place, and
text leaves the app only when you press **Copy report**. The CSV holds the network name (SSID) and
the access point addresses (BSSID); the copied report holds the access point addresses. Share them
like any network inventory. The test only reads what the Wi-Fi adapter already reports; it does not
scan for networks or change any setting. On Windows 11 24H2 and later the system shows these
details to the app only when the Location permission for desktop apps is on; the app does not read
your location.

## Test history and the support bundle

Test history is stored in `history.sqlite3` in the app's state folder on this computer only; the
app never sends it anywhere. Results older than one year are removed automatically, only the
newest 5000 are kept, and **Clear history** on the History page deletes everything (see
[History](User-Guide-History.md)).

The support bundle (Help > Save support bundle) is created only when you ask for it, is saved
on this computer and is never uploaded. You decide who receives it; read
[Reports, exports and log files](Reporting.md) (section "Support bundle") first.

## Actions that change your system

Renew IP, Release IP and Flush DNS run system commands (NetworkManager, systemd-resolved,
`ipconfig`). They run only when you press their buttons, ask for confirmation where the
effect is disruptive (Release IP) and go through the system's own password prompt.
Everything else only reads and measures.

## Port scanning and iPerf3 server

- Only scan hosts you own or have permission to test.
- **Scan local network** (Advanced > ARP table) pings every address of your own network, so use it
  only on networks you are allowed to scan. It accepts private networks only (10.x, 172.16-31.x,
  192.168.x) and at most 254 addresses.
- The iPerf3 server listens only while you run it and accepts one test at a time, like the
  official iperf3. It listens on the TCP port you chose and, during a UDP test, on the same UDP
  port number. Stop it when you are done, and close the firewall port if you opened it.

## Ask AI agent

MAC addresses, public IP addresses, the computer name, your home folder path and your account name are masked by default. Check the
preview before you share the package; process names and local addresses stay visible.

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).

The app log `network-test-tool.log` (rotating, 1 MB x 3, in the app's state folder) does not record MAC addresses; `NTT_DEBUG=1` adds debug detail.
