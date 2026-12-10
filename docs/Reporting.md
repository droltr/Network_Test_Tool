# Reports, exports and log files

## Exports from each tool

| Where | Button | File |
|---|---|---|
| Dashboard | Generate report | `network_report_<date>_<time>.txt`: system information, detected issues with solutions, adapters, gateway, DNS, first 10 ARP entries, number of connections |
| Diagnose host | Export | `ping_test_results_<date>_<time>.txt`: every reply and the route |
| Port scanner | Export | `port_scan_results_<date>_<time>.txt`: open ports and a summary |
| Speed test | Export | `speed_test_results_<date>_<time>.txt`: the test log and results |
| iPerf3 | Export | `iperf_results_<date>_<time>.txt`: settings, results and per-second rates |
| Troubleshooter | Export log | `troubleshoot_log_<date>_<time>.txt` |
| Network health, Health scan | Copy report, Export report | the result as text on the clipboard, or `health-scan-<date>-<time>.txt`; the report starts with the application version and the date and time |
| Network health, Wi-Fi walk test | Copy report, Export CSV | the result as text on the clipboard, or `wifi-walk-<date>-<time>.csv` with every sample (network name and access point addresses included) |
| History | Export CSV | `network-test-history-<date>-<time>.csv`: the results of the selected type |
| Advanced | Copy list, Copy summary | plain text on the clipboard: the local network scan, the Internet address result, the DNS comparison, the VPN comparison; no file is written |
| Help menu | Save support bundle... | `ntt-support-<date>-<time>.zip` (see [Support bundle](#support-bundle)) |

You choose the place for each file when you save it.

## Files written automatically

| What | File | Default folder |
|---|---|---|
| Connection monitor | `connection-monitor-<date>-<time>.csv` (every probe) and `…-events.csv` (outages and changes) | `~/Documents/network-test-tool/` |
| Monitor session | `monitor-session-<date>-<time>.html` (report), `.md` (report as text) and `.csv` (samples) | same |
| Game connection | `game-connection-<date>-<time>.html` (report), `.md` (report as text) and `.json` (all measurements), when you press Save report | same as the monitor folder |
| Test history | `history.sqlite3`, one row per finished test (see [History](User-Guide-History.md)) | `~/.local/state/network-test-tool/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\`) |
| Office apps | `office-quick-<date>-<time>` or `office-session-<date>-<time>` with `.html` (report), `.md` (report as text) and `.json` (all measurements), when you press Open report | same as the monitor folder |
| Office apps recording | `office-<date>-<time>.csv` (every sample) and `office-<date>-<time>-events.csv` (events), written while recording | `~/.local/state/network-test-tool/office-logs/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\office-logs\`) |
| Ask AI agent | `network-diagnostics-<date>-<time>.md` | same, when you press Save to folder |
| Debug and crash logs | `network-test-tool.log` (rotating, 1 MB, three backups, no MAC addresses; debug detail only with `NTT_DEBUG=1`), `crash_log.txt` (startup crashes) | `~/.local/state/network-test-tool/` (Windows: `%LOCALAPPDATA%\NetworkTestTool\`) |

The monitor and AI folders can be changed in their pages (Browse...). The same folder is used for the
Game connection and Office apps reports. CSV files open in any
spreadsheet program; the `time` column is local time in ISO format.

## HTML reports

Monitor sessions, the Game connection diagnosis and the Office apps checks are also saved as an HTML page. It is
the report meant for reading and sharing: the result first, then key facts, a timeline,
loss over time, the detailed tables, what was and was not measured, and next steps.

- **One file, offline.** The page has its styles built in, contains no scripts and loads
  nothing from the internet. It opens in any browser, also without a connection.
- **Light and dark.** It follows the light or dark mode of your system.
- **Masked by default.** Public IP addresses, MAC addresses, the computer name, your home folder path and
  your account name are hidden in the HTML and Markdown files; the `.json` and `.csv` files hold the raw measurements.
- **Share or print.** Mail it or attach it to a support ticket as it is, or print it (or
  save it as PDF) from the browser; the print layout keeps sections together.
- **Open report** on the Game connection and Office apps pages and in the monitor session window opens it
  in your default browser.

The `.md` and `.csv` / `.json` files next to it hold the same results as text and the raw
measurements.

## Recent tests

The latest 30 results of Diagnose host, Port scanner, Speed test, iPerf3 and monitor
sessions are stored in the app settings and listed on the Dashboard. They stay on this
computer.

## Support bundle

One zip file you can send to whoever helps you. It holds a README, a summary of this computer and
the app version, the app logs, the crash log, the recent test history and a short settings
summary (theme choice, window size, current page, Qt and PySide6 versions). It is created only on request and saved on this
computer; nothing is uploaded.

Create it from **Help > Save support bundle...**, or from a terminal:

```
python main.py support-bundle [--out PATH] [--no-mask]
```

By default MAC addresses, public IP addresses, the computer name, your home folder path and your account name
are masked. Masking has
limits: host names you typed (in tests or the history) and private addresses such as 192.168.x.x
are not masked. Open the zip and review it before you send it.
