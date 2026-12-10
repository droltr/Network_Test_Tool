"""iperf3-compatible TCP client and server written in Python.

This is an independent implementation of the iperf3 control protocol, written from the
protocol as implemented in ESnet's iperf3 (https://github.com/esnet/iperf, BSD-3-Clause):
a TCP control connection with one-byte state messages and length-prefixed JSON, plus one
TCP connection per data stream. No iperf3 code is copied. See THIRD_PARTY_NOTICES.md.

Supported: TCP and UDP, upload (client sends) and download (-R, server sends), parallel streams,
fixed duration; the server also takes byte and block count tests (-n, -k). Not supported yet:
bidirectional mode, SCTP, authentication.

UDP follows iperf3's iperf_udp.c: each stream starts with a 4-byte connect datagram (123456789, host byte
order, little-endian here) answered by 987654321; data datagrams carry seconds, microseconds and a sequence
number (32 or 64 bit, network byte order) in front of the filler. The receiver counts loss from sequence
gaps and computes jitter as in RFC 1889. The bitrate (-b) applies to each stream, as in iperf3.

The server differs from iperf3 internally: iperf3 connect()s the UDP socket of each stream to its client and
binds a fresh listener on the same port. That relies on how the operating system picks one of several
sockets bound to the same port, which is undefined on Windows (SO_REUSEADDR) and needs SO_REUSEPORT on
macOS and the BSDs. This server binds ONE unconnected UDP socket per test and tells the streams apart by the
client's source address (ip, port) from recvfrom(). What a client sees on the wire is the same: one port,
the same connect reply, headers and results. The client keeps one connected socket per stream.
"""
import errno
import json
import math
import os
import secrets
import select
import socket
import struct
import threading
import time

from utils.i18n import _, N_

DEFAULT_PORT = 5201
DEFAULT_BLKSIZE = 128 * 1024
COOKIE_SIZE = 37
COOKIE_CHARS = "abcdefghijklmnopqrstuvwxyz234567"
CLIENT_VERSION = "3.17 (network-test-tool)"
MAX_PARAMS_JSON = 8 * 1024
MAX_BLKSIZE = 1024 * 1024      # iperf3's MAX_BLOCKSIZE
MAX_STREAMS = 128              # iperf3's MAX_STREAMS
POLL = 0.2                     # control sockets wake up this often to notice stop()

# UDP (iperf_udp.c, iperf_api.h)
UDP_CONNECT_MSG = 123456789            # 0x075bcd15, sent by the client as the first datagram of a stream
UDP_CONNECT_REPLY = 987654321          # 0x3ade68b1, the server's answer
# Newer iperf3 versions use the values 0x36373839 / 0x39383736 and keep 123456789 / 987654321 as "legacy"
# (recalled from iperf_api.h, not confirmed). Both are accepted in either byte order when receiving.
_MESSAGE_VALUES = {UDP_CONNECT_MSG, 0x36373839}
_REPLY_VALUES = {UDP_CONNECT_REPLY, 0x39383736}
DEFAULT_UDP_BITRATE = 1_000_000        # iperf3's default for -u is 1 Mbit/s
DEFAULT_UDP_LENGTH = 1460              # datagram payload when the MSS is unknown (IPv4, MTU 1500)
MIN_UDP_LENGTH = 16                    # room for the 16-byte header of the 64-bit counter
MAX_UDP_LENGTH = 65507                 # largest IPv4 UDP payload (65535 - 20 IP - 8 UDP)
MAX_UDP_BITRATE = 1_000_000_000        # per stream, bits per second
UDP_HANDSHAKE_TIMEOUT = 5.0
UDP_MAX_LAG = 0.1                      # a sender that falls further behind its schedule does not burst to catch up
STOPPED_TEXT = N_("The test was stopped.")

# Control states (iperf_api.h)
TEST_START = 1
TEST_RUNNING = 2
TEST_END = 4
PARAM_EXCHANGE = 9
CREATE_STREAMS = 10
SERVER_TERMINATE = 11
CLIENT_TERMINATE = 12
EXCHANGE_RESULTS = 13
DISPLAY_RESULTS = 14
IPERF_START = 15
IPERF_DONE = 16
ACCESS_DENIED = -1
SERVER_ERROR = -2

# Error numbers sent with SERVER_ERROR (iperf_api.h)
IEDURATION = 5
IENUMSTREAMS = 6
IEBLOCKSIZE = 7
IEUNIMP = 13
IEUDPLISTEN = 21   # not an iperf3 code: the server could not open a UDP socket for a stream
ERROR_TEXT = {
    IEDURATION: N_("invalid test duration"),
    IENUMSTREAMS: N_("number of parallel streams must be 1 to {max_streams}"),
    IEBLOCKSIZE: N_("block size must be 1 to {max_blksize} bytes"),
    IEUNIMP: N_("an option you are trying to set is not implemented yet"),
    IEUDPLISTEN: N_("the server could not open a UDP socket for the next stream"),
    119: N_("the client has terminated"),
    120: N_("the server has terminated"),
    121: N_("the server is busy running a test. try again later"),
}


def error_text(code, default=None):
    """The text of an error number sent with SERVER_ERROR, in the language in effect."""
    if code not in ERROR_TEXT:
        return default if default is not None else _("server error {code}").format(code=code)
    return _(ERROR_TEXT[code]).format(max_streams=MAX_STREAMS, max_blksize=MAX_BLKSIZE)


class IperfError(Exception):
    pass


def make_cookie():
    """36 random characters from iperf's alphabet plus a terminating NUL."""
    return ("".join(secrets.choice(COOKIE_CHARS) for _ in range(COOKIE_SIZE - 1)) + "\0").encode("ascii")


def stream_ids(count):
    """iperf3 numbers streams 1, 3, 4, 5, ... (kept for compatibility, see iperf_add_stream)."""
    return [1] + list(range(3, count + 2))


def recv_exact(sock, size, cancel=None, timeout=15):
    """Read exactly size bytes.

    With cancel (a callable), sock must have a short timeout such as POLL: the read then gives up
    with IperfError when cancel() turns true, or with socket.timeout after timeout seconds without data.
    """
    data = bytearray()
    deadline = time.monotonic() + timeout
    while len(data) < size:
        try:
            chunk = sock.recv(size - len(data))
        except socket.timeout:
            if cancel is None:
                raise
            if cancel():
                raise IperfError(_(STOPPED_TEXT))
            if time.monotonic() >= deadline:
                raise
            continue
        if not chunk:
            if cancel and cancel():
                raise IperfError(_(STOPPED_TEXT))
            raise IperfError(_("the connection was closed by the other side"))
        data += chunk
        deadline = time.monotonic() + timeout
    return bytes(data)


def send_state(sock, state):
    sock.sendall(struct.pack("b", state))


def recv_state(sock, cancel=None, timeout=15):
    return struct.unpack("b", recv_exact(sock, 1, cancel, timeout))[0]


def send_json(sock, obj):
    payload = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    sock.sendall(struct.pack("!I", len(payload)) + payload)


def recv_json(sock, max_size=0, cancel=None, timeout=15):
    size = struct.unpack("!I", recv_exact(sock, 4, cancel, timeout))[0]
    if size == 0 or (max_size and size > max_size):
        raise IperfError(_("unexpected JSON message size {size}").format(size=size))
    return json.loads(recv_exact(sock, size, cancel, timeout).decode("utf-8"))


def _shutdown(sock):
    """Wake up any thread blocked on sock; the owner still closes it."""
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _server_error_message(code, errno_value):
    return _("Server error: {text}").format(text=error_text(code)) + (
        _(" (errno {errno})").format(errno=errno_value) if errno_value > 0 else "")


_RESET_ERRNOS = {errno.ECONNRESET, 10054}
_ABORT_ERRNOS = {errno.ECONNABORTED, 10053}
_REFUSED_ERRNOS = {errno.ECONNREFUSED, 10061}
_TIMEOUT_ERRNOS = {errno.ETIMEDOUT, 10060}


def describe_os_error(error, host, port):
    """A clear message for a socket error, chosen by exception type and error number, never by OS text."""
    codes = {getattr(error, "errno", None), getattr(error, "winerror", None)}
    if isinstance(error, ConnectionRefusedError) or codes & _REFUSED_ERRNOS:
        return _("Connection refused by {host}:{port}. No iperf3 server is listening there.").format(
            host=host, port=port)
    if isinstance(error, ConnectionResetError) or codes & _RESET_ERRNOS:
        return _("The server closed the connection during the test (connection reset). Try another server.")
    if isinstance(error, ConnectionAbortedError) or codes & _ABORT_ERRNOS:
        return _("The connection was aborted during the test (connection aborted). Try another server.")
    if isinstance(error, (socket.timeout, TimeoutError)) or codes & _TIMEOUT_ERRNOS:
        return _("The server did not respond in time.")
    if isinstance(error, socket.gaierror):
        return _("Could not resolve {host}.").format(host=host)
    detail = getattr(error, "strerror", None) or str(error)
    return _("Network error ({error}).").format(error=detail.strip())


def _error_text(code):
    if os.name == "nt":
        import ctypes
        return ctypes.FormatError(code).strip()
    return os.strerror(code)


def mbps(byte_count, seconds):
    return byte_count * 8 / seconds / 1_000_000 if seconds > 0 else 0.0


class _SendBudget:
    """Bytes the sending streams of a byte or block count test (iperf3 -n / -k) may still send together."""

    def __init__(self, total):
        self.remaining = total
        self._lock = threading.Lock()

    def take(self, size):
        with self._lock:
            size = min(size, self.remaining)
            self.remaining -= size
            return size

    def give_back(self, size):
        with self._lock:
            self.remaining += size


class _Stream:
    """One TCP data connection with a sender or receiver thread.

    A sending stream with a budget (_SendBudget) stops once the budget is used up.
    """

    def __init__(self, sock, stream_id, sending, blksize, budget=None):
        self.sock = sock
        self.id = stream_id
        self.sending = sending
        self.blksize = blksize
        self.budget = budget
        self.bytes = 0
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.start_time = None
        self.end_time = None
        self.error = None

    def start(self):
        self.start_time = time.monotonic()
        self.thread.start()

    def _run(self):
        self.sock.settimeout(0.5)
        try:
            if self.sending:
                buffer = memoryview(os.urandom(self.blksize))
                while not self.stop.is_set():
                    size = self.budget.take(self.blksize) if self.budget else self.blksize
                    if size == 0:
                        break   # byte / block count reached; the client ends the test with TEST_END
                    try:
                        sent = self.sock.send(buffer[:size])
                    except socket.timeout:
                        sent = 0
                    except OSError:
                        if self.budget:
                            self.budget.give_back(size)
                        raise
                    self.bytes += sent
                    if self.budget and sent < size:
                        self.budget.give_back(size - sent)
            else:
                buffer = bytearray(self.blksize)
                while not self.stop.is_set():
                    try:
                        received = self.sock.recv_into(buffer)
                    except socket.timeout:
                        continue
                    if received == 0:
                        break
                    self.bytes += received
        except OSError as e:
            if not self.stop.is_set():
                self.error = str(e)
        finally:
            self.end_time = time.monotonic()

    def finish(self):
        self.stop.set()
        if self.thread.is_alive():      # a stream that was never started has no thread to join
            self.thread.join(timeout=2)
        if self.end_time is None:
            self.end_time = time.monotonic()
        self._close()

    def _close(self):
        if self.sock is None:
            return
        try:
            self.sock.close()
        except OSError:
            pass

    def result(self):
        """Per-stream entry for the EXCHANGE_RESULTS message (send_results in iperf_api.c)."""
        return {
            "id": self.id,
            "bytes": self.bytes,
            "retransmits": -1,
            "jitter": 0,
            "errors": 0,
            "omitted_errors": 0,
            "packets": 0,
            "omitted_packets": 0,
            "start_time": 0,
            "end_time": round((self.end_time or time.monotonic()) - (self.start_time or time.monotonic()), 6),
        }


def _results_message(streams, sender):
    return {
        "cpu_util_total": 0,
        "cpu_util_user": 0,
        "cpu_util_system": 0,
        # 0: sender without retransmit counters, -1: receiver (iperf_api.c send_results)
        "sender_has_retransmits": 0 if sender else -1,
        "streams": [s.result() for s in streams],
    }


def _peer_totals(peer_results):
    streams = peer_results.get("streams", []) if isinstance(peer_results, dict) else []
    total = sum(int(s.get("bytes", 0)) for s in streams)
    seconds = max((float(s.get("end_time", 0)) - float(s.get("start_time", 0)) for s in streams), default=0.0)
    retrans = [int(s.get("retransmits", -1)) for s in streams]
    retransmits = sum(r for r in retrans if r >= 0) if any(r >= 0 for r in retrans) else None
    return total, seconds, retransmits


# ---------------------------------------------------------------------------- UDP helpers

def udp_connect_message():
    """The 4-byte datagram that opens a UDP stream (iperf3 writes the integer in host byte order)."""
    return struct.pack("<I", UDP_CONNECT_MSG)


def udp_connect_reply():
    return struct.pack("<I", UDP_CONNECT_REPLY)


def _either_order(data, values):
    return len(data) == 4 and (struct.unpack("<I", data)[0] in values or struct.unpack(">I", data)[0] in values)


def is_udp_connect_message(data):
    return _either_order(data, _MESSAGE_VALUES)


def is_udp_connect_reply(data):
    return _either_order(data, _REPLY_VALUES)


def udp_header_size(counters64):
    return 16 if counters64 else 12


def pack_udp_header(seconds, microseconds, sequence, counters64=False):
    """Datagram header in network byte order: seconds, microseconds, packet number (32 or 64 bit)."""
    return struct.pack("!IIQ" if counters64 else "!III", seconds & 0xFFFFFFFF, microseconds, sequence)


def unpack_udp_header(data, counters64=False):
    """(seconds, microseconds, sequence), or None when the datagram is too short."""
    size = udp_header_size(counters64)
    if len(data) < size:
        return None
    return struct.unpack("!IIQ" if counters64 else "!III", data[:size])


class UdpReceiveStats:
    """Loss, out-of-order and jitter accounting of one receiving UDP stream (iperf_udp_recv).

    A packet number above the highest seen one counts the gap as lost; a lower or equal number is out of
    order and takes one packet back from the lost count. Jitter is the RFC 1889 estimate
    J += (|D| - J) / 16 over the transit times (receive time minus send time), in seconds.
    """

    def __init__(self):
        self.highest = 0
        self.received = 0
        self.lost = 0
        self.out_of_order = 0
        self.jitter = 0.0
        self._previous_transit = None

    def add(self, sequence, sent_at, received_at):
        transit = received_at - sent_at
        if self._previous_transit is not None:
            self.jitter += (abs(transit - self._previous_transit) - self.jitter) / 16.0
        self._previous_transit = transit
        self.received += 1
        if sequence > self.highest:
            self.lost += sequence - 1 - self.highest
            self.highest = sequence
        else:
            self.out_of_order += 1
            if self.lost > 0:
                self.lost -= 1


class UdpPacer:
    """Send schedule of a UDP sender: one datagram of `length` bytes every length*8/bitrate seconds.

    delay(now) is how long to wait before the next datagram (zero or less: send now); sent(now) moves the
    schedule on. A sender that is more than UDP_MAX_LAG behind restarts from now instead of bursting.
    """

    def __init__(self, bitrate, length, now):
        self.interval = length * 8 / bitrate
        self._base = now
        self._count = 0
        self.next = now

    def delay(self, now):
        return self.next - now

    def sent(self, now):
        self._count += 1
        self.next = self._base + self._count * self.interval   # no rounding drift over long tests
        if now - self.next > UDP_MAX_LAG:
            self._base, self._count, self.next = now, 0, now


def check_udp_settings(bitrate, length):
    """Validate a UDP test; returns (bitrate, length) as numbers or raises ValueError with the reason."""
    if isinstance(bitrate, bool) or not isinstance(bitrate, (int, float)) or not math.isfinite(bitrate):
        raise ValueError(_("The UDP bitrate must be a number."))
    if not 0 < bitrate <= MAX_UDP_BITRATE:
        raise ValueError(_("The UDP bitrate must be above 0 and at most {max} Mbit/s.").format(
            max=MAX_UDP_BITRATE // 1_000_000))
    if isinstance(length, bool) or not isinstance(length, int) or not MIN_UDP_LENGTH <= length <= MAX_UDP_LENGTH:
        raise ValueError(_("The UDP datagram length must be {min} to {max} bytes.").format(
            min=MIN_UDP_LENGTH, max=MAX_UDP_LENGTH))
    return bitrate, length


def udp_totals(stream_results):
    """Sum up per-stream result entries of a UDP test: (jitter_seconds, lost, packets, out_of_order).

    Jitter is the mean over the streams; packets is what the receiver expected (highest packet number).
    out_of_order is None when the peer did not report it (iperf3 does not).
    """
    entries = [s for s in stream_results if isinstance(s, dict)]
    if not entries:
        return None, 0, 0, None
    jitter = sum(float(s.get("jitter", 0) or 0) for s in entries) / len(entries)
    lost = sum(int(s.get("errors", 0) or 0) for s in entries)
    packets = sum(int(s.get("packets", 0) or 0) for s in entries)
    ooo = [int(s["out_of_order"]) for s in entries if "out_of_order" in s]
    return jitter, lost, packets, sum(ooo) if ooo else None


class _UdpStream(_Stream):
    """One UDP stream with a paced sender or a receiver.

    Client: owns a socket connected to the server and a thread that sends or receives on it.
    Server: peer is the client's address; the socket is the test's single shared socket (not owned, never
    closed here). Datagrams go out with sendto(peer) and incoming ones are handed over by _UdpPort.feed().

    The sender numbers its datagrams from 1; with a budget (_SendBudget) it stops once the budget is gone.
    """

    def __init__(self, sock, stream_id, sending, length, bitrate, counters64, budget=None, peer=None):
        super().__init__(sock, stream_id, sending, length, budget)
        self.bitrate = bitrate
        self.counters64 = counters64
        self.peer = peer
        self.packets = 0            # sender: datagrams sent
        self.stats = UdpReceiveStats()
        self._stats_lock = threading.Lock()

    def _close(self):
        if self.peer is None:       # the shared server socket belongs to _UdpPort
            super()._close()

    def _run(self):
        if self.peer is None:
            self.sock.settimeout(0.2)
        try:
            if self.sending:
                self._send_loop()
            else:
                self._receive_loop()
        except OSError as e:
            if not self.stop.is_set():
                self.error = str(e)
        finally:
            self.end_time = time.monotonic()

    def _send_loop(self):
        length = self.blksize
        packet = bytearray(os.urandom(length))
        header = udp_header_size(self.counters64)
        pacer = UdpPacer(self.bitrate, length, time.monotonic())
        while not self.stop.is_set():
            delay = pacer.delay(time.monotonic())
            if delay > 0.0005:
                self.stop.wait(delay)
                continue
            if self.budget and self.budget.take(length) < length:
                break   # byte / block count reached; the client ends the test with TEST_END
            now = time.time()
            seconds, microseconds = divmod(int(now * 1_000_000), 1_000_000)
            packet[:header] = pack_udp_header(seconds, microseconds, self.packets + 1, self.counters64)
            try:
                if self.peer is None:
                    self.sock.send(packet)
                else:
                    self.sock.sendto(packet, self.peer)
            except ConnectionResetError:
                if self.peer is None:
                    raise
                # Windows reports an ICMP "port unreachable" of an earlier datagram on the shared socket;
                # UDP does not care, so the datagram counts as sent
            except socket.timeout:
                if self.budget:
                    self.budget.give_back(length)
                continue
            except OSError:
                if self.budget:
                    self.budget.give_back(length)
                raise
            self.packets += 1
            self.bytes += length
            pacer.sent(time.monotonic())

    def _receive_loop(self):
        if self.peer is not None:
            self.stop.wait()        # the server's _UdpPort receiver thread feeds this stream
            return
        buffer = bytearray(MAX_UDP_LENGTH + 1)
        while not self.stop.is_set():
            try:
                received = self.sock.recv_into(buffer)
            except socket.timeout:
                continue
            self.feed(buffer, received, time.time())

    def feed(self, buffer, size, received_at):
        """Account one received datagram; connect datagrams and anything too short for a header are ignored."""
        header = udp_header_size(self.counters64)
        if self.sending or size < header or size == 4:
            return
        seconds, microseconds, sequence = unpack_udp_header(bytes(buffer[:header]), self.counters64)
        with self._stats_lock:
            if self.stop.is_set():
                return
            self.bytes += size
            self.stats.add(sequence, seconds + microseconds / 1_000_000, received_at)

    def result(self):
        entry = super().result()
        if self.sending:
            entry["packets"] = self.packets
        else:
            with self._stats_lock:
                entry.update({"jitter": round(self.stats.jitter, 9), "errors": self.stats.lost,
                              "packets": self.stats.highest, "out_of_order": self.stats.out_of_order})
        return entry


class _UdpPort:
    """The single unconnected UDP socket of one server test, shared by all of its streams.

    The streams are told apart by the client's source address (ip, port). handshake() registers one stream
    per new address of the control connection's client and answers its connect datagram with sendto();
    after add() and start(), one receiver thread dispatches every datagram to the stream of its source address.
    Datagrams from other addresses and 4-byte connect datagrams during the test are ignored.
    """

    def __init__(self, sock, client):
        self.sock = sock
        self.client = client        # IP address of the control connection's client, without ::ffff:
        self.streams = {}           # (ip, port) -> _UdpStream
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._receive_loop, daemon=True)

    @staticmethod
    def key(address):
        return address[0].removeprefix("::ffff:"), address[1]

    def handshake(self, count, deadline, cancelled):
        """Wait for connect datagrams from `count` different source addresses of the client.

        Each one is answered at once; a repeated datagram from a known address is answered again (the reply
        may have been lost) and not counted. Returns the addresses in the order they appeared.
        """
        addresses = {}
        while len(addresses) < count:
            if time.monotonic() >= deadline or cancelled():
                raise IperfError(_("the client did not open its UDP data streams"))
            try:
                data, address = self.sock.recvfrom(65535)
            except (socket.timeout, ConnectionResetError):
                continue
            key = self.key(address)
            if key[0] != self.client or not is_udp_connect_message(data):
                continue
            addresses.setdefault(key, address)
            self.sock.sendto(udp_connect_reply(), address)
        return list(addresses.values())

    def add(self, stream):
        self.streams[self.key(stream.peer)] = stream

    def start(self):
        self.thread.start()

    def _receive_loop(self):
        buffer = bytearray(MAX_UDP_LENGTH + 1)
        while not self.stop.is_set():
            try:
                size, address = self.sock.recvfrom_into(buffer)
            except (socket.timeout, ConnectionResetError):
                continue
            except OSError:
                break
            stream = self.streams.get(self.key(address))
            if stream is not None:
                stream.feed(buffer, size, time.time())

    def close(self):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join(timeout=2)
        try:
            self.sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------- client

class IperfClient:
    """Run one iperf3 test (TCP, or UDP with udp=True) against a server.

    UDP: bitrate is the target in bits per second for each stream, length the datagram payload in bytes
    (None: DEFAULT_UDP_LENGTH). Invalid values raise ValueError. interval_callback(dict) gets {'t': seconds, 'mbps': value} about once per second;
    log_callback(str) gets progress lines.
    """

    def __init__(self, host, port=DEFAULT_PORT, duration=10, parallel=1, reverse=False,
                 blksize=DEFAULT_BLKSIZE, connect_timeout=8, interval_callback=None, log_callback=None,
                 udp=False, bitrate=DEFAULT_UDP_BITRATE, length=None):
        self.host = host
        self.port = int(port)
        self.duration = max(1, int(duration))
        self.parallel = max(1, min(int(parallel), 64))
        self.reverse = bool(reverse)
        self.udp = bool(udp)
        self.bitrate = bitrate
        self.length = length
        self.counters64 = True
        if self.udp:
            self.length = DEFAULT_UDP_LENGTH if length is None else length
            check_udp_settings(self.bitrate, self.length)
            blksize = self.length
        self.blksize = int(blksize)
        self.connect_timeout = connect_timeout
        self.interval_callback = interval_callback or (lambda data: None)
        self.log = log_callback or (lambda text: None)
        self._stop = threading.Event()
        self._forced = False
        self._graceful = False      # True while the test runs: stop() then still exchanges the results
        self._lock = threading.Lock()
        self._sockets = []
        self.ctrl = None
        self.streams = []

    def stop(self, force=False):
        """End the test early.

        While the test is running the results so far are still exchanged. During setup, or with
        force=True, the sockets are shut down so run() returns within a fraction of a second.
        """
        self._forced = self._forced or force
        self._stop.set()
        if self._cancelled():
            with self._lock:
                sockets = list(self._sockets)
            for sock in sockets:
                _shutdown(sock)

    def _cancelled(self):
        return self._stop.is_set() and (self._forced or not self._graceful)

    def _check_cancel(self):
        if self._cancelled():
            raise IperfError(_(STOPPED_TEXT))

    def _connect(self):
        """Non-blocking connect that notices stop() and gives up after connect_timeout."""
        deadline = time.monotonic() + self.connect_timeout
        last_error = None
        for family, kind, proto, _name, address in socket.getaddrinfo(self.host, self.port, 0, socket.SOCK_STREAM):
            self._check_cancel()
            sock = socket.socket(family, kind, proto)
            with self._lock:
                self._sockets.append(sock)
            try:
                sock.setblocking(False)
                code = sock.connect_ex(address)
                if code not in (0, errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY):
                    raise OSError(code, _error_text(code))
                while code != 0:
                    self._check_cancel()
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise socket.timeout("timed out")
                    _ready, writable, failed = select.select([], [sock], [sock], min(POLL, remaining))
                    if writable or failed:
                        code = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                        if code:
                            raise OSError(code, _error_text(code))
                        break
                self._check_cancel()
                sock.settimeout(POLL)
                return sock
            except (OSError, IperfError) as e:
                with self._lock:
                    self._sockets.remove(sock)
                sock.close()
                if isinstance(e, (IperfError, socket.timeout)):
                    raise
                last_error = e
        raise last_error or OSError(_("Could not resolve {host}.").format(host=self.host))

    def _udp_connect(self):
        """Open one UDP stream: send the connect datagram and wait for the server's reply."""
        sock = socket.socket(self.ctrl.family, socket.SOCK_DGRAM)
        with self._lock:
            self._sockets.append(sock)
        try:
            sock.settimeout(POLL)
            sock.connect(self.ctrl.getpeername())
            sock.send(udp_connect_message())
            deadline = time.monotonic() + UDP_HANDSHAKE_TIMEOUT
            while True:
                self._check_cancel()
                try:
                    if is_udp_connect_reply(sock.recv(65535)):
                        return sock
                except socket.timeout:
                    self._check_server_error()   # the server may have failed to open its UDP socket
                    if time.monotonic() >= deadline:
                        raise IperfError(_("No UDP reply from {host}:{port}. A firewall may block UDP, "
                                           "or the server does not support UDP tests.").format(
                            host=self.host, port=self.port))
                except ConnectionRefusedError:
                    raise IperfError(_("UDP port {port} on {host} refused the connection.").format(
                        port=self.port, host=self.host))
        except BaseException:
            with self._lock:
                if sock in self._sockets:
                    self._sockets.remove(sock)
            sock.close()
            raise

    def _recv_state(self):
        return recv_state(self.ctrl, self._cancelled)

    def _check_server_error(self):
        """Raise when the server has sent an error on the control connection (no data: return at once)."""
        if not select.select([self.ctrl], [], [], 0)[0]:
            return
        state = self._recv_state()
        if state == SERVER_ERROR:
            code, errno_value = struct.unpack("!ii", recv_exact(self.ctrl, 8, self._cancelled))
            raise IperfError(_server_error_message(code, errno_value))
        if state == SERVER_TERMINATE:
            raise IperfError(_("The server terminated the test."))

    def run(self):
        result = {
            'host': self.host, 'port': self.port, 'duration': self.duration, 'parallel': self.parallel,
            'direction': 'download' if self.reverse else 'upload', 'intervals': [], 'error': None,
            'protocol': 'udp' if self.udp else 'tcp',
        }
        if self.udp:
            result.update({'bitrate_mbps': round(self.bitrate / 1_000_000, 3), 'length': self.length})
        cookie = make_cookie()
        try:
            self.log(_("Connecting to {host} port {port}").format(host=self.host, port=self.port))
            self.ctrl = self._connect()
            self.ctrl.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            result['remote_address'] = self.ctrl.getpeername()[0]
            self.ctrl.sendall(cookie)
            test_started = None

            while True:
                self._check_cancel()
                state = self._recv_state()
                if state == PARAM_EXCHANGE:
                    params = {"tcp": True, "omit": 0, "time": self.duration, "num": 0, "blockcount": 0,
                              "parallel": self.parallel, "len": self.blksize, "client_version": CLIENT_VERSION}
                    if self.udp:
                        del params["tcp"]
                        params.update({"udp": True, "bandwidth": int(self.bitrate), "udp_counters_64bit": 1})
                    if self.reverse:
                        params["reverse"] = True
                    send_json(self.ctrl, params)
                elif state == CREATE_STREAMS:
                    for stream_id in stream_ids(self.parallel):
                        self._check_cancel()
                        if self.udp:
                            self.streams.append(_UdpStream(self._udp_connect(), stream_id, not self.reverse,
                                                           self.length, self.bitrate, self.counters64))
                            continue
                        sock = self._connect()
                        sock.sendall(cookie)
                        self.streams.append(_Stream(sock, stream_id, sending=not self.reverse,
                                                    blksize=self.blksize))
                    direction = _("server sends (download)") if self.reverse else _("client sends (upload)")
                    self.log(_("Connected {streams} stream(s), {direction}").format(
                        streams=self.parallel, direction=direction))
                elif state == TEST_START:
                    pass
                elif state == TEST_RUNNING:
                    self._graceful = True
                    test_started = time.monotonic()
                    for stream in self.streams:
                        stream.start()
                    self._run_test(test_started, result)
                    send_state(self.ctrl, TEST_END)
                    elapsed = time.monotonic() - test_started
                    for stream in self.streams:
                        if not self.reverse:
                            stream.finish()
                    result['elapsed'] = elapsed
                elif state == EXCHANGE_RESULTS:
                    if self.reverse:
                        for stream in self.streams:
                            stream.finish()
                    send_json(self.ctrl, _results_message(self.streams, sender=not self.reverse))
                    result['server_results'] = recv_json(self.ctrl, cancel=self._cancelled)
                elif state == DISPLAY_RESULTS:
                    send_state(self.ctrl, IPERF_DONE)
                    break
                elif state == IPERF_DONE:
                    break
                elif state == ACCESS_DENIED:
                    raise IperfError(_("The server is busy running a test. Try again later or pick another server."))
                elif state == SERVER_ERROR:
                    code, errno_value = struct.unpack("!ii", recv_exact(self.ctrl, 8, self._cancelled))
                    raise IperfError(_server_error_message(code, errno_value))
                elif state == SERVER_TERMINATE:
                    raise IperfError(_("The server terminated the test."))
                else:
                    raise IperfError(_("Unexpected message {state} from the server.").format(state=state))
        except (IperfError, ValueError) as e:
            result['error'] = str(e)
        except OSError as e:
            result['error'] = describe_os_error(e, self.host, self.port)
        finally:
            for stream in self.streams:
                stream.finish()
            with self._lock:
                sockets, self._sockets = self._sockets, []
            for sock in sockets:
                try:
                    sock.close()
                except OSError:
                    pass
        if result['error'] and self._cancelled():
            result['error'] = _(STOPPED_TEXT)

        self._summarize(result)
        return result

    def _run_test(self, started, result):
        """Wait for the duration while sampling throughput once per second."""
        last_time, last_bytes = started, 0
        deadline = started + self.duration
        while not self._stop.is_set():
            now = time.monotonic()
            if now >= deadline:
                break
            # Watch the control socket for an early server message without consuming the test time
            readable, _w, _x = select.select([self.ctrl], [], [], min(0.2, deadline - now))
            if readable:
                state = self._recv_state()
                if state == SERVER_TERMINATE:
                    raise IperfError(_("The server terminated the test."))
                if state == SERVER_ERROR:
                    code, _errno = struct.unpack("!ii", recv_exact(self.ctrl, 8, self._cancelled))
                    raise IperfError(_("Server error: {text}").format(text=error_text(code, str(code))))
            now = time.monotonic()
            if now - last_time >= 1.0:
                total = sum(s.bytes for s in self.streams)
                sample = {'t': round(now - started, 2), 'mbps': round(mbps(total - last_bytes, now - last_time), 2)}
                result['intervals'].append(sample)
                self.interval_callback(sample)
                last_time, last_bytes = now, total
        now = time.monotonic()
        total = sum(s.bytes for s in self.streams)
        if now - last_time > 0.2:
            sample = {'t': round(now - started, 2), 'mbps': round(mbps(total - last_bytes, now - last_time), 2)}
            result['intervals'].append(sample)
            self.interval_callback(sample)

    def _summarize(self, result):
        local_bytes = sum(s.bytes for s in self.streams)
        local_seconds = max((s.end_time - s.start_time for s in self.streams
                             if s.start_time and s.end_time), default=result.get('elapsed', 0) or 0)
        peer_bytes, peer_seconds, retransmits = _peer_totals(result.get('server_results'))
        if self.reverse:
            sent, sent_s, received, received_s = peer_bytes, peer_seconds, local_bytes, local_seconds
        else:
            sent, sent_s, received, received_s = local_bytes, local_seconds, peer_bytes, peer_seconds
        result.update({
            'sent_bytes': sent,
            'received_bytes': received,
            'sender_mbps': round(mbps(sent, sent_s), 2),
            'receiver_mbps': round(mbps(received, received_s), 2) if received_s else None,
            'retransmits': retransmits,
        })
        if not self.udp:
            return
        # The receiver's view: this side when downloading, else the server's results
        if self.reverse:
            entries = [s.result() for s in self.streams]
        else:
            peer = result.get('server_results')
            entries = peer.get('streams', []) if isinstance(peer, dict) else []
        jitter, lost, packets, out_of_order = udp_totals(entries)
        result.update({
            'jitter_ms': round(jitter * 1000, 3) if jitter is not None else None,
            'lost_packets': lost,
            'packets': packets,
            'lost_percent': round(lost * 100 / packets, 2) if packets else 0.0,
            'out_of_order': out_of_order,
        })


# ---------------------------------------------------------------------------- server

class IperfServer:
    """iperf3-compatible TCP and UDP server; one test at a time, like iperf3 itself.

    event_callback(kind, data) receives: 'listening', 'client', 'interval', 'result', 'error', 'stopped'.
    """

    def __init__(self, port=DEFAULT_PORT, bind_address="", event_callback=None, max_duration=3600):
        self.port = int(port)
        self.bind_address = bind_address
        self.event = event_callback or (lambda kind, data: None)
        self.max_duration = max_duration
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._handshakes = set()    # sockets that may sit in a blocking read; stop() shuts them down
        self.listener = None

    def stop(self):
        """Stop serving. A running test is ended with SERVER_TERMINATE; serve_forever() returns within a
        fraction of a second, even while a client is half-way through its handshake."""
        self._stop.set()
        with self._lock:
            sockets = list(self._handshakes)
        for sock in sockets:
            _shutdown(sock)

    def _track(self, sock, active=True):
        with self._lock:
            if active:
                self._handshakes.add(sock)
            else:
                self._handshakes.discard(sock)
        if active and self._stop.is_set():
            _shutdown(sock)

    def _stopped(self):
        return self._stop.is_set()

    def _listen(self):
        try:
            if self.bind_address and ":" not in self.bind_address:
                raise OSError("an IPv4 bind address needs an IPv4 socket")
            sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)   # accept IPv4 too
        except (OSError, AttributeError):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.bind_address, self.port))
        sock.listen(16)
        sock.settimeout(0.5)
        self.port = sock.getsockname()[1]   # differs from the requested port when that was 0
        return sock

    def _open_udp_port(self, client):
        """Bind the test's one UDP socket on the TCP listener's port."""
        sock = socket.socket(self.listener.family, socket.SOCK_DGRAM)
        try:
            if self.listener.family == socket.AF_INET6:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            if os.name == "nt":
                # SO_REUSEADDR would let another program share (and steal) the port on Windows
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self.bind_address, self.port))
            sock.settimeout(POLL)
        except OSError:
            sock.close()
            raise
        return _UdpPort(sock, client)

    def serve_forever(self):
        try:
            self.listener = self._listen()
        except OSError as e:
            self.event('error', _("Could not listen on port {port}: {error}").format(port=self.port, error=e))
            self.event('stopped', None)
            return
        self.event('listening', {'port': self.port})
        try:
            while not self._stop.is_set():
                try:
                    conn, addr = self.listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                self._track(conn)
                try:
                    self._handle_test(conn, addr)
                except (IperfError, OSError, ValueError) as e:
                    if self._stop.is_set():
                        e = _("the server was stopped")
                    self.event('error', _("Test from {client} failed: {error}").format(
                        client=addr[0].removeprefix("::ffff:"), error=e))
                finally:
                    self._track(conn, False)
                    try:
                        conn.close()
                    except OSError:
                        pass
        finally:
            self.listener.close()
            self.event('stopped', None)

    def _accept_stream(self, cookie, deadline):
        while time.monotonic() < deadline and not self._stop.is_set():
            try:
                conn, _addr = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.settimeout(POLL)
            self._track(conn)
            try:
                received = recv_exact(conn, COOKIE_SIZE, self._stopped, timeout=5)
                if received == cookie:
                    return conn
                send_state(conn, ACCESS_DENIED)   # someone else while we are busy
            except (IperfError, OSError):
                pass
            finally:
                self._track(conn, False)
            conn.close()
        raise IperfError(_("the client did not open its data streams"))

    def _udp_step(self, ctrl, number, step, *args, **kwargs):
        """Run a UDP stream setup step; a socket error is sent to the client as SERVER_ERROR, then raised."""
        try:
            return step(*args, **kwargs)
        except OSError as e:
            try:
                send_state(ctrl, SERVER_ERROR)
                ctrl.sendall(struct.pack("!ii", IEUDPLISTEN, e.errno or 0))
            except OSError:
                pass
            raise IperfError(_("could not set up the UDP socket for stream {number}: {error}").format(
                number=number, error=e)) from e

    def _reject(self, ctrl, code, message):
        send_state(ctrl, SERVER_ERROR)
        ctrl.sendall(struct.pack("!ii", code, 0))
        raise IperfError(message)

    def _check_params(self, ctrl, client, params):
        """Validate the client's test parameters; returns
        (parallel, reverse, duration, blksize, clamped, byte_limit).

        Invalid values are answered with SERVER_ERROR. A duration above max_duration is clamped: the
        server then ends the test with SERVER_TERMINATE when max_duration has passed. byte_limit is the
        total of a byte or block count test (iperf3 -n / -k, sent with time 0), else 0: the client ends
        such a test with TEST_END, and in reverse mode the server stops sending at the limit.
        """
        def number(key, default, integer):
            value = params.get(key, default)
            if value is None:
                return default
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(key)
            if integer and value != int(value):
                raise ValueError(key)
            return int(value) if integer else float(value)

        if not isinstance(params, dict):
            self._reject(ctrl, IEUNIMP, _("{client} sent invalid test parameters").format(client=client))
        udp = bool(params.get("udp")) and not params.get("tcp")
        if not (params.get("tcp") or udp) or (params.get("tcp") and params.get("udp")) \
                or params.get("sctp") or params.get("bidirectional"):
            kind = "SCTP" if params.get("sctp") else "bidirectional" if params.get("bidirectional") else "this"
            self._reject(ctrl, IEUNIMP, _("{client} asked for a {kind} test, which this server does not support yet").format(
                client=client, kind=kind))
        try:
            parallel = number("parallel", 1, True)
        except ValueError:
            parallel = 0
        if not 1 <= parallel <= MAX_STREAMS:
            self._reject(ctrl, IENUMSTREAMS, _("{client} asked for an invalid number of streams").format(client=client))
        try:
            blksize = number("len", DEFAULT_UDP_LENGTH if udp else DEFAULT_BLKSIZE, True) \
                or (DEFAULT_UDP_LENGTH if udp else DEFAULT_BLKSIZE)
        except ValueError:
            blksize = -1
        if not (MIN_UDP_LENGTH if udp else 1) <= blksize <= (MAX_UDP_LENGTH if udp else MAX_BLKSIZE):
            self._reject(ctrl, IEBLOCKSIZE, _("{client} asked for an invalid block size").format(client=client))
        try:
            duration = number("time", 10, False)
        except ValueError:
            duration = -1
        if duration < 0:
            self._reject(ctrl, IEDURATION, _("{client} asked for an invalid test duration").format(client=client))
        try:
            byte_count = number("bytes", 0, True)
            block_count = number("blockcount", 0, True)
        except ValueError:
            byte_count = block_count = -1
        if byte_count < 0 or block_count < 0:
            self._reject(ctrl, IEUNIMP, _("{client} asked for an invalid byte or block count").format(client=client))
        # Both set: whichever is reached first ends the test, as in iperf3
        byte_limit = min([limit for limit in (byte_count, block_count * blksize) if limit > 0], default=0)
        # time 0 is a byte / block count test, or an endless one (iperf3 -t 0); neither may run longer
        # than max_duration
        if duration == 0 or duration > self.max_duration:
            return parallel, bool(params.get("reverse")), float(self.max_duration), blksize, True, byte_limit
        return parallel, bool(params.get("reverse")), duration, blksize, False, byte_limit

    def _udp_settings(self, ctrl, client, params):
        """(bitrate, 64-bit counters) of a UDP test; a bitrate above MAX_UDP_BITRATE is rejected, 0 (unlimited)
        is limited to the maximum."""
        try:
            bitrate = params.get("bandwidth", DEFAULT_UDP_BITRATE)
            if bitrate is None:
                bitrate = DEFAULT_UDP_BITRATE
            if isinstance(bitrate, bool) or not isinstance(bitrate, (int, float)) or not math.isfinite(bitrate) \
                    or bitrate < 0 or bitrate > MAX_UDP_BITRATE:
                raise ValueError
        except ValueError:
            self._reject(ctrl, IEUNIMP, _("{client} asked for a UDP bitrate above {max} Mbit/s or an invalid one").format(
                client=client, max=MAX_UDP_BITRATE // 1_000_000))
        return float(bitrate or MAX_UDP_BITRATE), bool(params.get("udp_counters_64bit"))

    def _handle_test(self, ctrl, addr):
        client = addr[0].removeprefix("::ffff:")
        ctrl.settimeout(POLL)
        ctrl.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        cookie = recv_exact(ctrl, COOKIE_SIZE, self._stopped, timeout=10)
        send_state(ctrl, PARAM_EXCHANGE)
        params = recv_json(ctrl, MAX_PARAMS_JSON, self._stopped, timeout=10)
        parallel, reverse, duration, blksize, clamped, byte_limit = self._check_params(ctrl, client, params)
        if clamped and params.get("time"):
            self.event('error', _("{client}: test limited to the server maximum of {seconds:.0f} s").format(
                client=client, seconds=duration))
        udp = bool(params.get("udp"))
        bitrate, counters64 = self._udp_settings(ctrl, client, params) if udp else (0, False)
        self.event('client', {'address': client, 'parallel': parallel, 'reverse': reverse, 'duration': duration,
                              'bytes': byte_limit, 'version': str(params.get("client_version", ""))[:80],
                              'protocol': 'udp' if udp else 'tcp', 'bitrate_mbps': round(bitrate / 1_000_000, 3)})
        budget = _SendBudget(byte_limit) if byte_limit and reverse else None

        udp_port = None
        streams = []
        try:
            if udp:
                udp_port = self._udp_step(ctrl, 1, self._open_udp_port, client)   # bound before the client is told to connect
            send_state(ctrl, CREATE_STREAMS)
            deadline = time.monotonic() + 10
            if udp:
                addresses = self._udp_step(ctrl, 1, udp_port.handshake, parallel, deadline, self._stopped)
                for stream_id, address in zip(stream_ids(parallel), addresses):
                    streams.append(_UdpStream(udp_port.sock, stream_id, reverse, blksize, bitrate, counters64,
                                              budget, peer=address))
                    udp_port.add(streams[-1])
            else:
                for stream_id in stream_ids(parallel):
                    conn = self._accept_stream(cookie, deadline)
                    streams.append(_Stream(conn, stream_id, sending=reverse, blksize=blksize, budget=budget))

            send_state(ctrl, TEST_START)
            send_state(ctrl, TEST_RUNNING)
            started = time.monotonic()
            for stream in streams:
                stream.start()
            if udp:
                udp_port.start()

            # A clamped test ends at max_duration; otherwise the client gets some slack to send TEST_END
            limit = started + duration + (0 if clamped else 10)
            last_time, last_bytes = started, 0
            self._track(ctrl, False)   # the loop below polls; stop() lets it send SERVER_TERMINATE
            while True:
                if self._stop.is_set():
                    send_state(ctrl, SERVER_TERMINATE)
                    raise IperfError(_("the server was stopped"))
                if time.monotonic() > limit:
                    send_state(ctrl, SERVER_TERMINATE)
                    raise IperfError(_("the test reached the server's maximum of {seconds:.0f} s").format(seconds=duration)
                                     if clamped else _("the client did not end the test in time"))
                readable, _w, _x = select.select([ctrl, self.listener], [], [], POLL)
                if self.listener in readable:
                    try:
                        extra, _addr = self.listener.accept()
                        send_state(extra, ACCESS_DENIED)
                        extra.close()
                    except OSError:
                        pass
                now = time.monotonic()
                if now - last_time >= 1.0:
                    total = sum(s.bytes for s in streams)
                    self.event('interval', {'address': client, 't': round(now - started, 2),
                                            'mbps': round(mbps(total - last_bytes, now - last_time), 2),
                                            'reverse': reverse, 'protocol': 'udp' if udp else 'tcp'})
                    last_time, last_bytes = now, total
                if ctrl in readable:
                    state = recv_state(ctrl, self._stopped)
                    if state == TEST_END:
                        break
                    if state == CLIENT_TERMINATE:
                        raise IperfError(_("the client terminated the test"))
                    if state in (IPERF_DONE,):
                        raise IperfError(_("the client ended the session early"))
            self._track(ctrl)

            for stream in streams:
                stream.finish()
            send_state(ctrl, EXCHANGE_RESULTS)
            client_results = recv_json(ctrl, MAX_PARAMS_JSON * 16, self._stopped, timeout=10)
            send_json(ctrl, _results_message(streams, sender=reverse))
            send_state(ctrl, DISPLAY_RESULTS)
            try:
                recv_state(ctrl, self._stopped, timeout=5)   # IPERF_DONE
            except (IperfError, OSError):
                pass

            local_bytes = sum(s.bytes for s in streams)
            local_seconds = max((s.end_time - s.start_time for s in streams), default=0)
            peer_bytes, peer_seconds, _rest = _peer_totals(client_results)
            summary = {
                'address': client, 'reverse': reverse, 'parallel': parallel,
                'direction': _('server sent (client download)') if reverse else _('server received (client upload)'),
                'local_bytes': local_bytes, 'local_mbps': round(mbps(local_bytes, local_seconds), 2),
                'peer_bytes': peer_bytes, 'peer_mbps': round(mbps(peer_bytes, peer_seconds), 2),
                'seconds': round(local_seconds, 2), 'protocol': 'udp' if udp else 'tcp',
            }
            if udp:
                # The receiver's view: the client's results when the server sent, else the local streams
                entries = (client_results.get("streams", []) if isinstance(client_results, dict) else []) \
                    if reverse else [s.result() for s in streams]
                jitter, lost, packets, out_of_order = udp_totals(entries)
                summary.update({
                    'bitrate_mbps': round(bitrate / 1_000_000, 3),
                    'jitter_ms': round(jitter * 1000, 3) if jitter is not None else None,
                    'lost_packets': lost, 'packets': packets,
                    'lost_percent': round(lost * 100 / packets, 2) if packets else 0.0,
                    'out_of_order': out_of_order,
                })
            self.event('result', summary)
        finally:
            for stream in streams:
                stream.finish()
            if udp_port:
                udp_port.close()
