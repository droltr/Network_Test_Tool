# Third-Party Notices

Network Test Tool is licensed under the MIT License (see `LICENSE`). It includes or
depends on the third-party components below. Each keeps its own license; the full
license texts are in `licenses/`.

## Bundled in this repository

### speedtest-cli

- File: `utils/speedtest.py` (version 2.1.4b1)
- Source: https://github.com/sivel/speedtest-cli (copied from the `master` branch,
  with local modifications by the Network Test Tool project):
  - 2026-10-10: Bundled upstream master (2.1.4b1), with blank-line formatting.
  - 2026-10-19: Catch `AttributeError` as well as `OSError` when wrapping stdout
    and stderr, allowing startup without console streams in windowed builds.
  - 2026-11-14: Added a modification notice; no executable code changed.
- Copyright 2012 Matt Martz
- License: Apache License 2.0 — `licenses/speedtest-cli-apache-2.0.txt`
- Used by `network/speed_test.py` to run the download, upload and ping test against
  speedtest.net servers.

### IBM Plex Sans

- Files: `assets/fonts/IBMPlexSans-*.ttf`
- Source: https://github.com/IBM/plex
- Copyright © 2017 IBM Corp. with Reserved Font Name "Plex"
- License: SIL Open Font License 1.1 — `licenses/ibm-plex-ofl-1.1.txt`

### JetBrains Mono

- Files: `assets/fonts/JetBrainsMono-*.ttf`
- Source: https://github.com/JetBrains/JetBrainsMono
- Copyright 2020 The JetBrains Mono Project Authors
- License: SIL Open Font License 1.1 — `licenses/jetbrains-mono-ofl-1.1.txt`

### Jost

- Files: `assets/fonts/Jost-400-Book.ttf`, `Jost-500-Medium.ttf`, `Jost-600-Semi.ttf`,
  `Jost-700-Bold.ttf` (UI font of the Bauhaus themes; font family name "Jost*")
- Source: https://github.com/indestructible-type/Jost
- Copyright 2020 The Jost Project Authors
- License: SIL Open Font License 1.1 — `licenses/jost-ofl-1.1.txt`

### Public iPerf3 server list

- File: `assets/data/iperf3-servers.json` (snapshot of 2026-10-10, normalized to this app's
  field names); the in-app "Refresh list" downloads the current export.
- Source: "Public iPerf3 Serverlist" by R0GGER — https://github.com/R0GGER/public-iperf3-servers,
  export https://export.iperf3serverlist.net/listed_iperf3_servers.json
- Copyright (c) 2022 R0GGER
- License: MIT — `licenses/public-iperf3-servers-mit.txt`

The JSON export is linked from the repository README as part of the project and is provided
under the repository's MIT license.

## Protocol compatibility (no code included)

### iperf3

- `network/iperf.py` is an independent Python implementation of the iperf3 control
  protocol (TCP). It was written by reading ESnet's iperf3 source
  (https://github.com/esnet/iperf, BSD-3-Clause, `src/iperf_api.c`, `iperf_client_api.c`,
  `iperf_server_api.c`, `iperf_tcp.c`); no iperf3 code is copied. "iperf" is credited to
  ESnet / The Regents of the University of California.

## Installed as dependencies (not bundled in the source tree)

| Package | License | Source |
|---|---|---|
| PySide6 (Qt for Python) | LGPL v3 (also available under GPL v3 or a commercial license from The Qt Company) | https://code.qt.io/cgit/pyside/pyside-setup.git |
| Qt 6 (QtCore, QtGui, QtWidgets, QtSvg and the platform plugins) | LGPL v3 (also available under GPL v3 or a commercial license) | https://download.qt.io/official_releases/qt/ |
| psutil | BSD-3-Clause | https://github.com/giampaolo/psutil |

Note on Qt: PySide6 and Qt 6 are used unmodified and linked dynamically (shared libraries).
The binaries built with PyInstaller (the single-file executable) bundle the unmodified
PySide6 and Qt 6 libraries, which the user can replace with other builds of the same
libraries. PySide6 is the Qt for Python project of The Qt Company. The source code of
PySide6 is available at https://code.qt.io/cgit/pyside/pyside-setup.git and the source code
of Qt 6 at https://download.qt.io/official_releases/qt/. The LGPL v3 applies to these
libraries only; Network Test Tool itself stays under the MIT License.
