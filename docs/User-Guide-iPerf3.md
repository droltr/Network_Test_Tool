# iPerf3 client and server

iPerf3 measures the maximum throughput between two computers. Unlike a speed test, you
choose both ends: a public server on the internet, another computer in your home or
office, or this computer acting as the server.

The app contains its own iperf3-compatible client and server (TCP and UDP), so you do not need
to install iperf3. TCP works with the official `iperf3` program on the other side. UDP has been
tested only between this app's own client and server; see [UDP mode](#udp-mode).

## Client

1. **Pick a server.** The list shows public iperf3 servers by location, provider and link
   speed (Gb/s). Filter by text or region, or type your own server under **Server**.
   **Refresh list** downloads the current list.
2. **Port.** One port (`5201`) or a range (`5201-5209`). Public servers allow one test at
   a time; when a port is busy the app moves to the next one in the range by itself.
3. **Direction.**
   - **Download**: the server sends to you (`iperf3 -R`).
   - **Upload**: you send to the server.
   - **Both**: download first, then upload.
4. **Streams.** Parallel connections. In TCP mode, 4 or more fill fast lines (1 Gbps and up)
   better.
5. **Duration.** 5–60 seconds per direction.
6. **Protocol.** TCP (default) or UDP; see [UDP mode](#udp-mode). The **Bitrate** field appears
   only for UDP.
7. Press **Run test**. The gauge and chart show Mbps per second; the result cards show the
   **receiver** rate (what actually arrived), the sender rate, the amount of data and, when
   the server reports them, TCP retransmits.

Under the settings, **Same test in a terminal** shows the matching `iperf3` command;
**Copy command** copies it.

Tips:

- Pick a server close to you and at least as fast as your line.
- Results far below your line speed on several servers point to your own line or Wi-Fi;
  results that differ a lot between servers point to the route to those servers.

### UDP mode

Choose **UDP** under **Protocol** to send a fixed stream of datagrams instead of filling the line.
It shows what TCP hides: how many datagrams are lost and how unevenly they arrive, which is what
voice and video calls and online games feel.

- **Bitrate** is the rate the app tries to send, in Mbit/s (0.1 to 1000, default 10), and it
  applies to **each stream**. With 4 streams at 10 Mbit/s the test sends 40 Mbit/s in total. The
  datagrams are spread evenly over time, 1460 bytes of payload each.
- Download (the server sends) and Upload work as in TCP mode; **Both** runs download first.
- Results: the usual rates, plus a line `UDP · jitter ... ms · lost X/Y datagrams (Z%)`. The
  numbers come from the receiving side: this computer when you download, the server when you upload.
  Jitter is the average over the streams; lost and total datagrams are summed.
- The equivalent command is shown under the settings, for example
  `iperf3 -c <server> -t 10 -u -b 10M` (add `-R` for download and `-P <n>` for several streams).

How to read the numbers:

- **Lost** counts datagrams whose sequence number never arrived. Because the sender does not
  slow down, loss is expected when the bitrate is higher than the slowest part of the path can
  carry. Choose a bitrate below your line speed first; loss at a low rate points to a bad link,
  for example weak Wi-Fi.
- **Jitter** is the smoothed variation of the delay between consecutive datagrams (the RFC 1889
  estimate, in milliseconds). It does not need the two clocks to agree. A steady link shows
  jitter near zero; Wi-Fi interference and busy routers raise it.
- Calls and games send a modest, steady stream and need it to arrive evenly: as a common rough
  guide, loss under about 1% and jitter under a few tens of milliseconds is fine for voice,
  and games notice any loss and any jitter above a few milliseconds. These are general rules
  of thumb, not limits set by the app.

Limits:

- UDP mode was tested between this app's own client and server only. It has **not yet been
  tested against the reference `iperf3` program**, so results against a public iperf3 server
  may differ or the test may fail.
- Not supported: the datagram size (`-l`, fixed at 1460 bytes in the client), bidirectional mode,
  SCTP and authentication. A bitrate above 1000 Mbit/s per stream is refused.
- A firewall or router that drops UDP makes the test fail with a "No UDP reply" message after 5 seconds.

## Server

The **Server** tab turns this computer into an iperf3 server so you can test between two
devices on your own network (for example a laptop on Wi-Fi and this PC on cable).

1. Choose the TCP port (default 5201) and press **Start server**. UDP tests use the same port
   number: the server opens that UDP port when a UDP test starts.
2. On the other device run one of the commands shown under **Connect from another device**:
   - `iperf3 -c <this PC's IP>`: the other device uploads to this one;
   - `iperf3 -c <this PC's IP> -R`: this computer sends;
   - add `-u -b 10M` for a UDP test (the app's own client is recommended, see
     [UDP mode](#udp-mode)).
3. Each finished test appears in the sessions table with its rate.

If nothing connects, open the port in the firewall, for TCP and for UDP if you test UDP (for
example `sudo firewall-cmd --add-port=5201/tcp --add-port=5201/udp`).

Supported: TCP and UDP, upload and download (`-R`), parallel streams (`-P`), duration (`-t`),
and for UDP the bitrate (`-b`, up to 1000 Mbit/s per stream; 0 means that maximum).
Not supported yet: bidirectional (`--bidir`), SCTP and authentication; a client that asks for
them gets a "not implemented" error.
