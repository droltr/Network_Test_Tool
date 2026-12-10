# Network Test Tool

![Build Status](https://img.shields.io/github/actions/workflow/status/droltr/Network_Test_Tool/build.yml?branch=master)
![License](https://img.shields.io/github/license/droltr/Network_Test_Tool)
![Python Version](https://img.shields.io/badge/python-3.9%2B-blue)
![Release](https://img.shields.io/github/v/release/droltr/Network_Test_Tool)

**Version:** 0.10.0
**GitHub:** [https://github.com/droltr/Network_Test_Tool](https://github.com/droltr/Network_Test_Tool)

A modern, comprehensive network diagnostic and troubleshooting utility built with Python and PySide6 (Qt 6).

## 📥 Download

**[Download Latest Release (Windows, Linux & macOS)](https://github.com/droltr/Network_Test_Tool/releases/latest)**

No installation required. Just download and run.

### Run without installing

Windows (PowerShell 5.1 or 7): open PowerShell, copy the whole line below and press Enter.
```powershell
irm https://droltr.github.io/Network_Test_Tool/run.ps1 | iex
```
Copy the complete line, including `irm` at the start and `| iex` at the end. The address alone does nothing useful: pasted into PowerShell it gives an error, and pasted into a browser it only shows the script text.

Linux x86_64 / macOS Apple silicon:
```bash
curl -fsSL https://droltr.github.io/Network_Test_Tool/run.sh | sh
```

The command downloads the latest release into a per-user cache (`%LOCALAPPDATA%\NetworkTestTool\bin` or `~/.cache/network-test-tool/bin`), checks its SHA-256 against the release's `SHA256SUMS.txt`, and starts it. It needs no administrator rights and changes nothing else on the system. Read [run.ps1](site/run.ps1) or [run.sh](site/run.sh) first if you like. Optional environment variables: `NTT_VERSION=v0.10.0` pins a release, `NTT_NO_LAUNCH=1` only downloads and verifies, and `NTT_SKIP_HASH=1` runs a release that has no `SHA256SUMS.txt` without verification (not recommended). Company security policies may block `irm | iex`; use the download link above instead.

## Features

**Everyday checks**

*   **Dashboard:** Real-time monitoring of network adapters (Active/APIPA first), the connection path This PC > Gateway > DNS > Internet, a live gateway latency chart, detected issues (APIPA, DNS failure, gateway unreachable) with solution suggestions, and quick actions (Renew IP, Flush DNS, Release IP) for one adapter or all.
*   **Diagnose host:** Ping and trace route to one host at once, with a live latency chart and hop-by-hop result. Ready targets (your detected default gateway, Google DNS, Google, Claude) fill the field so the first test needs no typing.
*   **Port scanner:** Multi-threaded TCP port scanner with presets or a custom range, a port map and a table of open ports. Ready targets: the gateway and this PC.
*   **Speed test:** Download, upload and ping against the nearest speedtest.net server, plus a latency-only test. The speed test also grades **bufferbloat** (latency under load) from A to F, with a fix hint for a bad grade.
*   **iPerf3:** Built-in iperf3-compatible client and server (no iperf3 install needed). Pick from a list of public iperf3 servers or enter your own; the equivalent iperf3 command is shown for every test. TCP and **UDP** mode (bitrate per stream, jitter and lost datagrams; UDP was tested only between the app's own client and server).
*   **Troubleshooter:** A fixed, automated sequence (device information, gateway, DNS, internet, trace route) with suggestions and a button for the matching fix.

**Wi-Fi, services and games**

*   **Network health:** A health scan for leftover VPN settings, routes, DNS, proxy, MTU and IPv6 problems (copy or export the report), a connection monitor that classifies every outage by layer and records sessions as HTML reports, and a **Wi-Fi walk test** that rates the signal room by room and lists every access point change.
*   **Office apps (Microsoft 365, Teams, Zoom):** A quick check and a meeting recorder measure the Wi-Fi link, the router, the internet and every Microsoft 365, Teams and Zoom address, then say whether the problem is the Wi-Fi, the local network, the internet provider, the company network (VPN, proxy) or the service, with an estimated Teams call quality.
*   **Game connection:** A game list with Counter-Strike 2 (verified), Dota 2 and Deadlock (experimental). Finds the Valve server the game is connected to (Windows, passive capture with administrator permission), scans Valve locations and diagnoses the path hop by hop to show whether packet loss starts at home, at the internet provider, on the way to Valve or at Valve. A relay that never answers ping is shown as "No reply", not as loss. Never touches the game process, its files or its traffic.

**Advanced tools** (six tabs)

*   **ARP table** with **Scan local network:** pings your own private network (at most 254 addresses) and lists the devices with name, MAC address and whether they answered.
*   **Connections:** open connections with process, protocol, addresses and state, with a filter.
*   **NetBIOS:** Windows name lookup of an IP address.
*   **Internet address:** Public IP, provider, whether you are behind CGNAT or a double NAT, and IPv6 status.
*   **DNS comparison:** Times your DNS servers against Cloudflare, Google and Quad9 and recommends keeping or switching.
*   **VPN comparison:** Measures latency, packet loss, jitter and DNS speed once without and once with your VPN and says what the VPN changes; it never connects the VPN itself and stores nothing.

**History, reports and support**

*   **History:** Every finished test is kept in a local database on your computer. The History page lists the results with a trend chart (speed, latency, packet loss, open ports, bufferbloat) and exports them as CSV. It can be turned off in Settings.
*   **Reporting:** Text, JSON and CSV exports from each tool, plus self-contained HTML reports for game diagnoses, Office apps checks and Network health recording sessions. Public IPs, MAC addresses, the computer name, your home folder path and your account name are masked in the HTML and Markdown reports.
*   **Ask AI agent:** Packages your results as Markdown with instructions for the AI assistant you already use. The app has no AI of its own and sends nothing.
*   **Support bundle:** Help > Save support bundle (or `python main.py support-bundle`) writes one zip with the logs, a crash log, recent history and a settings summary, masked by default and never uploaded.
*   **Command line:** `check`, `ping`, `ports`, `health` and `support-bundle` run without the window and print text or JSON (`--json`) with script-friendly exit codes; `--mask` hides MAC addresses, public IPs and the computer name.

**Application**

*   **Settings:** File > Settings sets the language, the four test targets (ping hosts, DNS name, web address), the local history and the notification-area options.
*   **Languages:** English and Turkish (System default, English or Türkçe in View > Language). The window, the built-in help pages, the findings and the exported reports follow it; the command line, the AI package instructions and the log files stay English.
*   **Themes:** Follow system (default), One Dark, Bauhaus light and Bauhaus dark; a change applies at once.
*   **Keyboard and layout:** the sidebar works with Tab, the arrow keys and Enter; the Go menu opens every page with Ctrl+1 to Ctrl+9 and Ctrl+0 (History: Ctrl+Shift+H); View > Show sidebar (Ctrl+B) hides the sidebar.
*   **Notification-area icon:** optionally keeps the app running there when the window is closed, with a tooltip for the connection state and a message when the connection is lost or restored.
*   **Update check:** Help > Check for updates asks GitHub for the latest release only when you choose it; it sends only the app name and version and downloads nothing.

## What's new

Recent additions and fixes, release by release, are listed in [CHANGELOG.md](CHANGELOG.md).

## 📚 Documentation

Full documentation is available in the [docs/](docs/) directory. The guide is also shown inside the app
(Help > User guide, F1), and it is available in Turkish: the pages in [docs/tr/](docs/tr/) are shown when the
interface language is Turkish.

*   [Home](docs/Home.md)
*   [Installation & Setup](docs/Installation.md)
*   [User Guide: Network Status (Dashboard)](docs/User-Guide-Network-Status.md)
*   [User Guide: Diagnostic Tools](docs/User-Guide-Diagnostic-Tools.md) (Diagnose host, Port scanner, Speed test, Advanced, Troubleshooter)
*   [User Guide: iPerf3](docs/User-Guide-iPerf3.md)
*   [User Guide: Game Connection](docs/User-Guide-Game-Connection.md)
*   [User Guide: Office Apps](docs/User-Guide-Office-Apps.md)
*   [User Guide: Network Health](docs/User-Guide-Network-Health.md)
*   [User Guide: History](docs/User-Guide-History.md)
*   [User Guide: Ask AI agent](docs/User-Guide-Ask-AI.md)
*   [User Guide: Settings](docs/User-Guide-Settings.md)
*   [User Guide: Command Line](docs/User-Guide-Command-Line.md)
*   [Reporting & Exporting](docs/Reporting.md)
*   [Troubleshooting & FAQ](docs/Troubleshooting.md)
*   [Security & Privacy](docs/Security.md)

## Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/droltr/Network_Test_Tool.git
    cd Network_Test_Tool
    ```

2.  **Install dependencies** (a virtual environment is recommended):
    ```bash
    python -m venv .venv
    .venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
    ```

## Usage

Run the application:
```bash
python main.py
```

On Linux, `./run.sh` creates the virtual environment on first start and launches the app. The command line
mode (`python main.py check`, `ping`, `ports`, `health`, `support-bundle`, `--version`) needs no window; see
[User Guide: Command Line](docs/User-Guide-Command-Line.md).

### Linux notes

*   Uses `ip`, `ping`, `traceroute`, NetworkManager (`nmcli`) and systemd-resolved (`resolvectl`)
    when available. Renew/Release IP and Flush DNS may show a polkit password prompt.
*   NetBIOS lookups need `nmblookup` (package `samba-client`).
*   To accept iPerf3 clients from other devices, open the server port in the firewall,
    e.g. `sudo firewall-cmd --add-port=5201/tcp`.

## Building a single-file app

PyInstaller builds for the operating system it runs on (it cannot cross-compile).
Run the same command on each OS:

```bash
pip install -r requirements.txt pyinstaller
python build.py            # add --clean to start from scratch
```

| OS | Output in `dist/` |
|---|---|
| Linux | `NetworkTestTool-<version>-linux-x86_64` (make it executable and run it) |
| Windows | `NetworkTestTool-<version>-windows-x86_64.exe` |
| macOS | `Network Test Tool.app` |

The fonts, the iPerf3 server list, `THIRD_PARTY_NOTICES.md` and the license texts are bundled
into the executable. Pushing a `v*` tag runs the GitHub Actions workflow, which builds all
three and attaches them to a release.

## Requirements

*   Python 3.9 or newer (to run from source)
*   PySide6 (Qt 6.5 or newer; `requirements.txt` installs `PySide6-Essentials`)
*   psutil

On Linux, Qt 6.5 and newer need a few system libraries; the list is in
[Installation & Setup](docs/Installation.md). The downloadable apps include everything and need no Python.

## Security issues

Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## Third-Party Components

This project bundles [speedtest-cli](https://github.com/sivel/speedtest-cli) by Matt Martz
(Apache 2.0, with the small local modifications listed in THIRD_PARTY_NOTICES.md, in `utils/speedtest.py`), the IBM Plex Sans, JetBrains Mono and Jost
fonts (SIL OFL 1.1) and a snapshot of the [public iPerf3 server list](https://github.com/R0GGER/public-iperf3-servers)
by R0GGER (MIT). The iPerf3 feature is an independent implementation of the iperf3 protocol
(no ESnet code included). It depends on PySide6 (LGPL v3), which uses Qt 6 (LGPL v3), and psutil (BSD-3-Clause). See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the `licenses/` folder.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
