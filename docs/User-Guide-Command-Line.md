# Command line mode

Network Test Tool can run without its window. This is meant for IT technicians and scripts: run a check on a remote session, schedule it, or collect the result as JSON. The commands reuse the same tests as the app.

The game connection, Office apps, speed test and iPerf3 features are not in the command line yet.

## Running it

From source (Python 3.9 or newer, with `pip install -r requirements.txt`):

```
python main.py check
python main.py ping example.com -c 4
python main.py ports 192.0.2.10 --ports 22,80,443
python main.py health --json
python main.py --version
```

From the release binary, use the same words after the file name:

```
NetworkTestTool.exe check --json
```

On Windows the release build is a window app without a console of its own. Its output appears in the console (Command Prompt, PowerShell, Windows Terminal) it was started from. In PowerShell, wait for it to finish with `Start-Process -Wait -NoNewWindow` or pipe the output (`NetworkTestTool.exe check | Out-String`), because a window app returns to the prompt at once. Started by double-click, it prints nothing.

With no arguments the normal window opens. The command line runs when the line contains a command or one of its options (`--json`, `--mask`, `--quiet`, `--version`, `--help`, `-h`), wherever they stand. `python main.py --help` prints the usage and the list of commands. An unknown `--option` without a command prints a usage error and exits with 64 instead of opening the window.

## Commands

| Command | What it does |
| --- | --- |
| `check` | Network summary (computer name, gateway, DNS, adapters, connection path) and the detected issues |
| `ping HOST [-c COUNT] [--timeout SECONDS]` | Echo requests; default 4 requests, 3 seconds per reply |
| `ports HOST [--ports SPEC] [--timeout SECONDS]` | TCP port scan; default is the "Common" preset, 1 second per port |
| `health` | The Network health scan (routes, DNS, virtual adapters, proxy, MTU, IPv6 and more) |
| `support-bundle [--out PATH] [--no-mask]` | Writes one zip file (logs, recent history, system facts) that you can send to whoever helps you. Default file: `ntt-support-DATE-TIME.zip` in the current folder. MAC addresses, public IPs and the computer name are masked unless you pass `--no-mask`. The file is created locally and sent nowhere |

Example:

```
$ python main.py check
Network check
Computer: OFFICE-PC
Gateway: 192.0.2.1
DNS: 192.0.2.1
Interfaces:
  Ethernet Up 192.0.2.20 aa:bb:cc:dd:ee:ff
Connections:
  Internet Connection: Connected
Path:
  This PC ok 192.0.2.20
  Gateway ok 192.0.2.1 1.2 ms
Status: ok
```

### Port SPEC

A list (`22,80,443`), a range (`1-1024`) or a mix (`22,80,8000-8100`). A preset name also works: `common`, `web`, `ftp`, `mail`, `database`, `remote`. Ports must be 1 to 65535 and at most 10000 ports can be scanned at once.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | `check`: no issues. `ping`: at least one reply. `ports`: the scan ran (open ports are data, not failure). `health`: every check is ok or info |
| 1 | `check`: warnings. `ping`: no reply. `health`: at least one warning |
| 2 | `check`: a critical issue (no gateway, gateway unreachable, DNS failure). `health`: at least one failed check |
| 64 | Wrong command line (message on stderr) |
| 70 | Unexpected error (message on stderr), for example `support-bundle` cannot write its file |
| 130 | Stopped with Ctrl+C |

## Options for every command

- `--json` prints exactly one JSON document on stdout and nothing else.
- `--mask` hides MAC addresses, public IP addresses and the computer name, the same way as the privacy mask of the app's reports. Private addresses and well-known public DNS servers stay readable.
- `--quiet` prints nothing; only the exit code is set. Errors still go to stderr.

The options may stand before or after the command: `python main.py check --json` and `python main.py --json check` do the same. `--mask` hides MAC addresses, public IPs and the computer name only; it does not hide your home
folder path or account name, which the app's reports and the support bundle do hide.

## JSON shape

```json
{
  "tool": "network-test-tool",
  "version": "0.9.1",
  "command": "check",
  "exit_code": 0,
  "result": { }
}
```

`result` depends on the command:

- `check`: `status`, `info` (hostname, gateway, dns, connections, interfaces, timestamp), `issues`, `path`
- `ping`: `host`, `count`, `responses`, `statistics`, `timestamp`. When the host name cannot be resolved, no echo request is sent, the text output says `Could not resolve host NAME`, the result has an `error` field with that message, and the exit code is 1
- `ports`: `host`, `scanned`, `open`, `closed`, `errors`
- `health`: `counts` (checks per status) and `checks`
- `support-bundle`: `path`, `files` (names inside the zip) and `masked`

`version` is the version people see in the About window, so a build made without a release tag shows its
build label too (for example `0.9.1+dev.3ce3dc8`).

When an unexpected error happens, the document has an `error` field instead of `result` and `exit_code` is 70.

Example in a script:

```
python main.py check --json --mask > check.json
if ($LASTEXITCODE -ge 2) { Write-Host "Critical network problem" }
```
