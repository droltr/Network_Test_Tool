# Network Test Tool

## What this tool is for

Network Test Tool helps you find **where** a network connection breaks and **why** — on your
own computer, in your local network, at your internet provider, or at the service you are
trying to reach. It is a desktop app for Linux, Windows and macOS that puts the usual
command-line tools (ping, traceroute, port checks, speed tests, iperf3) behind one
interface, adds checks those tools cannot do on their own, and explains the results.

Use it when:

- the internet is slow, drops for a few seconds, or works for some sites but not others;
- you want to measure your real line speed, or the speed between two computers;
- you removed a VPN or changed network settings and something stopped working;
- you need a clear report to send to your internet provider, IT support or an AI assistant.

Tests only read and measure. Nothing on your system changes unless you press an action
button such as Renew IP or Flush DNS, and those ask for your password first.

## Where to start

1. Open the **Dashboard**. The connection path (This PC → Gateway → DNS → Internet)
   shows at a glance which link is failing.
2. If a link fails or the connection feels unstable, run the **Network health** scan, then
   start the **Connection monitor** and record a session while the problem happens.
3. To check one service or address, use **Diagnose host**.
4. To measure throughput, use **Speed test** (internet) or **iPerf3** (any two points).
5. If Microsoft 365, Teams or Zoom is slow or drops calls, run the **Office apps** quick check, or record the next meeting.
6. Press **Ask AI agent** to package everything for the AI assistant you already use.

## User guide

- [Installation and setup](Installation.md)
- [Dashboard](User-Guide-Network-Status.md)
- [Diagnostic tools: Diagnose host, Port scanner, Speed test (with bufferbloat), Advanced (ARP table and local network scan, Connections, NetBIOS, Internet address, DNS comparison, VPN comparison), Troubleshooter](User-Guide-Diagnostic-Tools.md)
- [iPerf3 client and server](User-Guide-iPerf3.md)
- [Game connection: find where Counter-Strike 2, Dota 2 or Deadlock lag comes from](User-Guide-Game-Connection.md)
- [Office apps: find where Microsoft 365, Teams and Zoom problems come from](User-Guide-Office-Apps.md)
- [Network health: health scan, connection monitor and Wi-Fi walk test](User-Guide-Network-Health.md)
- [History: past results with a trend chart](User-Guide-History.md)
- [Ask AI agent](User-Guide-Ask-AI.md)
- [Settings: language, test targets, history, notification-area icon](User-Guide-Settings.md)
- [Command line mode: run checks without the window, for scripts](User-Guide-Command-Line.md)
- [Reports, exports and log files](Reporting.md)
- [Troubleshooting and FAQ](Troubleshooting.md)
- [Privacy and security](Security.md)

## Using the interface

- The menu on the left lists every page. Group titles (Overview, Tools, System) are labels;
  the entries under them open pages. A dot or tag next to an entry means a test is running
  there; tests keep running when you switch pages. **Ask AI agent** sits at the bottom of the menu.
- Results of Diagnose host, Port scanner, Speed test, iPerf3 and monitor sessions are kept
  under **Recent tests** on the Dashboard; **Open** shows them again. Finished tests are also kept
  in the local history (the **History** button in the Dashboard header; see
  [History](User-Guide-History.md)).
- **View > Theme** lists **Follow system** (the default), One Dark, Bauhaus light and Bauhaus dark. Follow system starts the app with the operating system's light or dark setting, and with the dark theme if that setting cannot be read. A theme you choose is remembered and is used instead of the system setting. A change applies at once, without a restart; if a test or recording is running, the app asks first because switching stops it.
- **View > Language** (also in **File > Settings**) switches the application window between
  **System default**, **English** and **Türkçe**. The window is rebuilt at once; if a test is running, the
  app asks first. The built-in help pages and the exported reports follow the language too; the
  command line, the AI package instructions and the log files stay English.
- **View > Show sidebar** (Ctrl+B) hides the menu on the left for more room; the pages stay
  reachable from the Go menu. The choice is remembered.
- The window can keep running in the notification area when it is closed; this is optional and is
  switched on in **File > Settings** (see [Settings](User-Guide-Settings.md)).

## Menus and keyboard

| Menu | Entries |
|---|---|
| File | **Settings...** (Ctrl+,), **Exit** (Ctrl+Q) |
| View | **Theme**, **Language**, **Show sidebar** (Ctrl+B) |
| Go | every page: Dashboard (Ctrl+1), Diagnose host (Ctrl+2), Port scanner (Ctrl+3), Speed test (Ctrl+4), iPerf3 (Ctrl+5), Game connection (Ctrl+6), Office apps (Ctrl+7), Network health (Ctrl+8), Advanced (Ctrl+9), Troubleshooter (Ctrl+0); **History** (Ctrl+Shift+H); **Ask AI agent** |
| Help | **Purpose of this tool**, **User guide** (F1), **Save support bundle...**, **Check for updates...**, **About** |

The sidebar works from the keyboard too: Tab moves into the menu, the Up and Down arrow keys move
between entries, and Enter (or Space) opens the entry.

## Help menu

- **Help > Purpose of this tool** opens this page inside the app; **Help > User guide** (F1)
  opens the guide at the Dashboard page. The topic list on the left of the help window reaches
  every other page. The guide is also available in Turkish: with the Turkish interface the help window shows
  the pages from `docs/tr/`.
- **Help > Save support bundle...** asks whether to mask public IP addresses, MAC addresses and
  the computer name, then saves one zip with the logs, the crash log, recent history and a settings
  summary for whoever helps you. Nothing is uploaded; see
  [Reports, exports and log files](Reporting.md).
- **Help > Check for updates...** asks GitHub once for the latest release and tells you whether
  yours is the newest. It runs only when you choose it, sends only the app name and version, and
  downloads nothing; if a newer version exists, a button opens the releases page.
- **Help > About** shows the version, the license and the third-party parts the app includes. A build
  made without a release tag shows the build commit after the version, for example `0.9.1+dev.3ce3dc8`;
  released versions show only the version number.

## Download

Ready-made single-file apps for Windows, Linux and macOS are on the
[Releases page](https://github.com/droltr/Network_Test_Tool/releases). To build one yourself,
see [Installation and setup](Installation.md).
