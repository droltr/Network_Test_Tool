# Installation and setup

## Option 1: download the app

Download the file for your system from the
[Releases page](https://github.com/droltr/Network_Test_Tool/releases) and run it. No
installation is needed.

- **Linux:** make the file executable (`chmod +x NetworkTestTool-*-linux-x86_64`) and run it.
- **Windows:** run `NetworkTestTool-*-windows-x86_64.exe`.
- **macOS:** unzip and open `Network Test Tool.app`.

Release files are listed next to `SHA256SUMS.txt`, which you can use to check the download.

The app does not look for updates by itself. **Help > Check for updates...** asks GitHub for the latest
release when you choose it (see [Privacy and security](Security.md)).

### Run without installing

The two commands below download the latest release into a per-user cache (`%LOCALAPPDATA%\NetworkTestTool\bin`
or `~/.cache/network-test-tool/bin`), check its SHA-256 against the release's `SHA256SUMS.txt` and start it.
They need no administrator rights and change nothing else on the system. Company security policies
may block `irm | iex`; use the download above instead.

Windows (PowerShell 5.1 or 7):

```powershell
irm https://droltr.github.io/Network_Test_Tool/run.ps1 | iex
```

Linux x86_64 and macOS Apple silicon:

```bash
curl -fsSL https://droltr.github.io/Network_Test_Tool/run.sh | sh
```

## Option 2: run from source

Requirements: Python 3.9 or newer, and the two packages in `requirements.txt`: PySide6 (Qt 6) and
`psutil`.

```bash
git clone https://github.com/droltr/Network_Test_Tool.git
cd Network_Test_Tool
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python main.py                         # Windows: .venv\Scripts\python main.py
```

On Linux, `./run.sh` does all of this: it creates `.venv` on the first start and launches
the app.

The app uses PySide6 (Qt 6), which `pip` installs from `requirements.txt` (the `PySide6-Essentials`
package, version 6.5 or newer). On Linux, Qt 6.5
and newer need a few system libraries to start. If the window does not open, install them
(Debian/Ubuntu names):

```bash
sudo apt install libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1 \
    libglib2.0-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
    libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xfixes0
```

## Option 3: build a single-file app

PyInstaller builds for the system it runs on; it cannot build a Windows app on Linux or the
other way round. Run the same command on each system:

```bash
pip install -r requirements.txt pyinstaller
python build.py              # add --clean to start from scratch
```

| System | Output in `dist/` |
|---|---|
| Linux | `NetworkTestTool-<version>-linux-x86_64` |
| Windows | `NetworkTestTool-<version>-windows-x86_64.exe` |
| macOS | `Network Test Tool.app` |

Fonts, the iPerf3 server list, the user guide, `THIRD_PARTY_NOTICES.md` and the license
texts are bundled into the app. Pushing a tag that starts with `v` and matches the version in
`version.py` runs the GitHub Actions workflow, which builds all three and attaches them to a release.

### Version label of trial builds

A release shows only its version number (for example `0.9.1`) in the About window, the command line
`--version` and the support bundle. A build made without a release tag shows the build commit after the
version, for example `0.9.1+dev.3ce3dc8`, so a trial build is never mistaken for a release.

## System tools the app uses

The app calls the tools your system already has. Missing tools only disable the feature
that needs them.

| Feature | Linux | Windows | macOS |
|---|---|---|---|
| Ping, latency | `ping` | `ping` | `ping` |
| Trace route | `traceroute` | `tracert` | `traceroute` |
| Gateway, DNS servers | `/proc/net/route`, `resolvectl` | `ipconfig` | `/etc/resolv.conf`; the gateway needs the optional `netifaces` package |
| ARP table | `ip neigh` | `arp -a` | `arp -an` |
| Renew / Release IP | NetworkManager (`nmcli`) or `dhclient` | `ipconfig` | `ipconfig set` |
| Flush DNS | `resolvectl flush-caches` | `ipconfig /flushdns` | `killall -HUP mDNSResponder` |
| NetBIOS lookup | `nmblookup` (package `samba-client`) | `nbtstat` | `nmblookup` |

iPerf3 and the speed test are built in; you do not need to install `iperf3` or
`speedtest-cli`.

### Permissions

- **Linux:** Renew IP, Release IP and Flush DNS may show a polkit password dialog.
- **Windows:** these actions need an administrator account; run the app as administrator
  if they fail.
- **iPerf3 server:** other devices can only connect if the port (default 5201) is open in
  the firewall, for TCP and, for UDP tests, UDP; for example `sudo firewall-cmd --add-port=5201/tcp --add-port=5201/udp` on Fedora.

## Where the app keeps its files

| What | Linux | Windows | macOS |
|---|---|---|---|
| Settings and recent results | `~/.config/NetworkTools/` | Registry: `HKCU\Software\NetworkTools` | a preferences file in `~/Library/Preferences/` |
| Test history (`history.sqlite3`) | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| Log and crash log, Game relay lists, Microsoft 365 address list cache | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| Office apps recording logs (`office-logs` inside) | `~/.local/state/network-test-tool/` | `%LOCALAPPDATA%\NetworkTestTool\` | `~/.local/state/network-test-tool/` |
| Monitor logs, session reports, Game and Office reports, AI packages | `~/Documents/network-test-tool/` (changeable) | `Documents\network-test-tool\` | `~/Documents/network-test-tool/` (changeable) |

On Linux the state folder follows `XDG_STATE_HOME` when it is set. Support bundles and exports are saved
where you choose. Delete the history with **Clear history** or in **File > Settings**; see
[History](User-Guide-History.md).
