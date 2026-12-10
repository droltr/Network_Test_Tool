# History

The **History** page (open it with the **History** button in the header of the Dashboard; **Back to Dashboard** in its header returns) lists the results of your past tests and shows how a value changes over time. Use it to answer "was it always this slow?" or "did the packet loss start last week?".

## What is stored

Every time a test finishes, one entry is added:

| Test | Stored for trends |
| --- | --- |
| Speed test | download, upload, ping, and the added delay from the bufferbloat test when it was measured |
| Diagnose host | average latency, packet loss (%), number of hops |
| iPerf3 | throughput in Mbps per direction |
| Port scanner | number of open ports, number of ports scanned |

Each entry also keeps the time, the target (server, host or address), a one-line summary and the full result, so the details are still there later. Nothing is stored while a test is running or if it was stopped or failed.

## Where the data lives

The history is a single SQLite file named `history.sqlite3` in the per-user folder of the app:

- Windows: `%LOCALAPPDATA%\NetworkTestTool\`
- Linux: `~/.local/state/network-test-tool/` (or `$XDG_STATE_HOME/network-test-tool/`)
- macOS: `~/.local/state/network-test-tool/`

It stays on your computer. The app never sends it anywhere. It contains the hosts you tested and your results, so keep that in mind before you share the file. If the file cannot be written (read-only disk, no space), tests still work; the entry is just not kept.

## Using the page

- **Type** shows all results or only one kind of test.
- **Range** shows the last 7 days, 30 days, 1 year or everything.
- **Trend** picks the value drawn in the chart. Only values that exist for the selected type are listed.
- The table lists the newest 500 results with the time in your local time zone.

## Export and clear

- **Export CSV** saves the results currently selected by the Type filter (all ranges) with the columns time (UTC), type, target, summary and one column per value. Open it in a spreadsheet.
- **Clear history** deletes every saved result after you confirm. It cannot be undone. The short list of recent results on the Dashboard is separate and is not changed.

## Retention

To keep the file small, results older than one year are removed automatically, and only the newest 5000 results are kept. Export the data first if you need it for longer.
