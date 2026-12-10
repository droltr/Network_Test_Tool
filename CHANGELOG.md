# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.10.1] - 2026-12-10

### Fixed
- **Portrait and narrow screens:** the window no longer needs 1200 px; it fits a portrait 1080 px monitor, also at 125 % display scaling (minimum 720 x 760). Side-by-side cards stack, toolbars and ready targets wrap onto more lines, page tabs move to a second row, long values shorten with "…" (full text in the tooltip), and anything that still does not fit scrolls instead of being cut off.
- Buttons with a set width are never narrower than their translated text (Diagnose host's Run button and Game connection's Scan Valve servers button were cut in Turkish), table captions are never cut, and tables whose columns do not fit scroll sideways.

## [0.10.0] - 2026-12-06

### Added
- **Ready targets:** Diagnose host offers the detected default gateway, Google DNS, Google and Claude as one-click targets, and Port scanner offers the gateway and This PC, so a first test needs no typing; a click fills the field and does not start the test.
- **Health scan report:** the Health scan tab has Copy report and Export report buttons.
- **VPN comparison (Advanced):** measure once without and once with your VPN and see what it changes (latency, packet loss, jitter, DNS speed, public address) with a verdict; the app never connects or disconnects the VPN and stores nothing.
- **iPerf3 UDP mode:** the client and the built-in server now run UDP tests with a bitrate per stream and report jitter and lost datagrams; tested between this app's own client and server only, not yet against the reference iperf3 program.
- **Game profiles (Game connection):** a Game list with Counter-Strike 2 (verified), Dota 2 and Deadlock (experimental); each game has its own relay list and the gap limit follows the game's tick rate.
- **Check for updates (Help menu):** on request only, asks GitHub once for the latest release of the public repository and says whether a newer version exists; it sends only the app name and version, downloads nothing and offers to open the releases page.
- **Scan local network (Advanced, ARP table):** pings each address of the PC's own private network (at most 254), then merges the ARP table and reverse DNS names into one device list that can be copied; devices that ignore ping can still appear through ARP.
- **Wi-Fi walk test (Network health):** walk around, press Mark spot in each room and get the signal per spot with a good, fair or weak rating plus every access point change; read-only, nothing is stored unless you copy the report or export CSV.
- **Internet address (Advanced):** shows the public address, the provider, whether the connection is direct, behind one router, behind carrier-grade NAT (CGNAT) or behind a double NAT, and whether IPv6 works; the summary can be copied.
- **DNS comparison (Advanced):** times the system DNS servers against Cloudflare, Google and Quad9, marks the fastest and says whether changing the DNS server would help.
- **Turkish interface:** the application window can be shown in Turkish; File > Settings and View > Language choose System default, English or Türkçe, and the window is rebuilt at once. The command line, the AI package instructions and log files stay English.
- **Turkish help, findings and reports:** with the Turkish interface, the built-in help pages, the findings, verdicts and advice of every tool and the exported HTML and text reports are Turkish too.
- **Keyboard navigation:** the sidebar can be used with Tab, the arrow keys and Enter, and the new Go menu opens every page with Ctrl+1 to Ctrl+9 and Ctrl+0 (History: Ctrl+Shift+H).
- **Settings:** File > Settings (Ctrl+,) sets the four test targets (ping hosts, DNS name, web address) and switches the local history on or off.
- **Notification-area icon:** optionally keep the app running in the notification area when the window is closed, with a tooltip for the connection state and a message when the connection is lost or restored.
- **Hide the sidebar:** View > Show sidebar (Ctrl+B) hides the sidebar for more room; the pages stay reachable from the Go menu.
- **Support bundle:** Help > Save support bundle (or `python main.py support-bundle`) writes one zip with the logs, a crash log, recent history and a settings summary for whoever helps you; public IPs, MAC addresses and the computer name are masked by default, and nothing is uploaded.
- **Command line mode:** `check`, `ping`, `ports` and `health` run without the window and print text or JSON (`--json`) with script-friendly exit codes; `--mask` hides MAC addresses, public IPs and the computer name.
- **History:** test results are kept in a local database; the new History page shows them in a table with a trend chart, and exports CSV.
- **Bufferbloat:** the speed test measures latency while downloading and uploading and grades the added delay from A to F.

### Fixed
- **Command line:** options may stand before the command (`--json check`), and `--help` works; these used to open the window. A host name that cannot be resolved is reported as such by `ping`, not as a timeout.
- **Internet address:** a private address on a later hop is no longer called double NAT outright; unless the evidence points to a second home router the result is "Possibly double NAT" with a way to confirm it, because providers often use private addresses inside their own network. Link-local addresses of unconnected adapters are left out.
- **Turkish capital letters:** upper-cased labels use the Turkish dotted and dotless I correctly (GEÇİDİ, BİLGİ).
- **iPerf3:** a connection closed by the server is explained in plain words, not as a raw system error; two bundled servers that refuse connections were removed from the list.
- **Start-up:** a large stale debug log left by 0.9.x versions is deleted.
- **Privacy:** the AI package, the support bundle and HTML reports now hide the user's home folder path and account name (seen in the saved monitor report path).
- **AI package:** a port scan lists the scanned ports as a range, not one number per line, and a note explains how each latency number was measured (ICMP ping, system resolver lookup, uncached DNS query).
- **Game connection:** a Valve relay that never answers ping is shown as "No reply", not as 100 % packet loss, and is left out of the ranking.
- **Unexpected errors:** an error in a background task could close the app without a message. The app now stays open, shows the error and writes it to the log.
- **Saving files:** choosing a folder that cannot be written to (read-only, removed drive) no longer crashes the app; it shows the reason.
- **Port scanner:** ports are scanned in parallel, so a scan of filtered ports finishes many times faster.
- **Network health:** closing the app or leaving the page during a scan no longer waits for the remaining checks.
- **Office reports:** a check that could not be verified was listed as "untested (untested: ...)" in the Markdown report; the word now appears once.

### Changed
- **Qt 6:** the app now uses PySide6 (Qt 6, LGPL) instead of PyQt5 (Qt 5, GPL). Qt 5 no longer receives open-source updates.
- **Logs:** one rotating log file (`network-test-tool.log`, 1 MB, three backups) replaces `network_detector_debug.log`; it no longer records MAC addresses, and debug detail is written only when `NTT_DEBUG=1` is set.
- **Third-party notices:** the bundled speedtest-cli file now carries the modification notice its Apache License 2.0 asks for, and THIRD_PARTY_NOTICES lists the local changes to it.
- **Trial builds:** a build made without a release tag shows the build commit after the version, for example `0.9.1+dev.3ce3dc8`; released versions are unchanged.
- **Help language:** the built-in help pages are shown in Turkish when the interface language is Turkish (Turkish pages in `docs/tr/`; a page without a translation stays English).

## [0.9.1] - 2026-11-14

### Added
- **Follow system theme:** View > Theme now offers Follow system, One Dark, Bauhaus light and Bauhaus dark. A chosen theme is remembered and is used instead of the system setting. The Linux and macOS system-setting readers are tested against sample output only.
- **Theme switch without restart:** a theme change applies at once. If a test or recording is running, the app asks first because switching stops it.

### Changed
- **Office apps:** the checks use Microsoft's current Microsoft 365 address list (downloaded from endpoints.office.com at most once a day, cached, with the built-in list as fallback) to decide which addresses count as Optimize for the VPN and proxy findings; the reports show where the list came from.
- **First start follows the system:** the app starts with the operating system's light or dark setting (Bauhaus light or Bauhaus dark), and with Bauhaus dark if the setting cannot be read. Before, it always started with Bauhaus light.
- **Quick check duration:** the Office apps page and its help now say "About 10 to 30 seconds (longer when the router does not answer ping)" instead of "About 10 seconds".

### Fixed
- **Dashboard startup:** malformed saved recent-test entries without a `kind` no longer prevent the app from opening.
- **Office recordings:** gateway changes could leave measurements labelled with the old router for up to 30 seconds. This delay is fixed.
- **Office verdicts:** brief loss and service failures while connecting or disconnecting a VPN could wrongly blame the internet provider or service. This is fixed.
- **Office exit:** a hung recording probe could stall closing the app, and failed exit saves went unreported. Both problems are fixed.
- **Office apps page:** when the router does not answer ping but the path beyond it is fine, the router card looked like a failure or said the router was "not measured". It now shows "No ping reply" as information, and findings of severity information are labelled "information".
- **Office reports:** a change of the default gateway during a recording was not visible. The card shows the gateways seen, the HTML report has a "Default gateway" fact and the Markdown report a "Gateway note".
- **Bauhaus dark:** section titles and secondary text are easier to read.

## [0.9.0] - 2026-11-14

### Added
- **Office apps page:** finds where Microsoft 365, Teams and Zoom problems come from. A 30-second quick check and a meeting recording measure the Wi-Fi link, the router, the internet, name lookups and every Microsoft 365, Teams and Zoom address, then name the layer with the problem (Wi-Fi, local network, internet provider, company network, the service or this computer) with a fix. The recording logs Wi-Fi roams, disconnects, outages and service failures with their times and links loss to Wi-Fi events. Teams call quality is estimated as a MOS value from the media relay. It also notes whether Microsoft's "Optimize" traffic goes through a VPN or proxy. Zoom checks that cannot be verified are shown as untested, never as failed.
- **Wi-Fi information:** network name, access point, signal in dBm, band, channel, link rates, nearby networks and channel congestion, read-only (Windows Native Wifi API, `nmcli`/`iw` on Linux, `system_profiler` on macOS). Windows 11 24H2 and later hide these without the Location permission; the page says so and opens the setting. The Linux and macOS readers are tested against sample output only.
- **Office HTML report:** quick checks and recordings are saved as a self-contained HTML report (offline, light and dark, printable) plus Markdown and JSON, with findings, a timeline, loss strips, service checks and a list of what was and was not verified. Public IPs, MAC addresses and the computer name are masked in the HTML and Markdown files. Recordings also write CSV logs under the app's state folder.
- **Run without installing:** `irm https://droltr.github.io/Network_Test_Tool/run.ps1 | iex` (Windows) and `curl -fsSL https://droltr.github.io/Network_Test_Tool/run.sh | sh` (Linux, macOS) download the latest release, verify its SHA-256 and start it. Releases now include `SHA256SUMS.txt` and stable-named binaries.

### Fixed
- **Office apps page:** it no longer blames the router or Wi-Fi when the router simply does not answer ping while traffic beyond it gets through.
- **Office apps recording:** after a change of the default gateway, replies from the old router could be counted for the new one and show a false router outage or loss finding. This is fixed.
