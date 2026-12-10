"""Network health scan: finds configuration problems that ping tests miss.

Typical case: a VPN client was uninstalled but left routes, DNS servers, virtual adapters
or proxy settings behind, causing drops that a DNS flush or DHCP renew temporarily fixes.

Each check returns {'id', 'title', 'status', 'summary', 'details', 'fix', 'action'} where
status is 'ok', 'info', 'warn' or 'fail', and action names a quick action the GUI can offer.
Linux checks use NetworkManager and systemd-resolved when present. Windows data comes from the
IP Helper API, the registry and the numeric columns of `route print`, never from translated
command text, so it does not depend on the system language.

The macOS branches have not been verified on a real macOS system; compare with `netstat -rn`
and `scutil --dns` there.
"""
import json
import os
import platform
import random
import re
import shutil
import socket
import struct
import subprocess
import time

import psutil

from network import targets
from network.detector import NetworkDetector
from network.ping import parse_ping_output, ping_command
from utils import winnet
from utils.i18n import _, N_
from utils.paths import run_command

PLATFORM = platform.system().lower()
VPN_NAME_RE = re.compile(r"^(tun|tap|wg|ppp|utun|ipsec|vpn|nordlynx|proton|mullvad|tailscale|zt|cscotun|gpd|"
                         r"wintun|openvpn|wireguard|forticlient|globalprotect|anyconnect|expressvpn|surfshark)",
                         re.IGNORECASE)
VPN_DESC_RE = re.compile(r"(tap-windows|tap adapter|sophos|wintun|wireguard|openvpn|vpn|fortinet|cisco anyconnect|"
                         r"juniper|pulse secure|globalprotect|nordlynx|tailscale|zerotier)", re.IGNORECASE)


def _run(command, timeout=8):
    try:
        result = run_command(command, timeout=timeout)
        return result.returncode, result.stdout + result.stderr
    except (OSError, subprocess.SubprocessError) as e:
        return -1, str(e)


def _check(check_id, title, status, summary, details=None, fix="", action=None):
    return {"id": check_id, "title": title, "status": status, "summary": summary,
            "details": details or [], "fix": fix, "action": action}


# ------------------------------------------------------------------ DNS query

def dns_query(server, timeout=2.0):
    """Send one real DNS query to `server`, bypassing local caches.

    Asks for a random name under example.com, so the answer cannot come from a cache.
    Any reply (NOERROR or NXDOMAIN) proves the server answers. Returns (answered, ms, rcode).
    """
    query_id = random.randint(0, 0xFFFF)
    name = f"ntt{random.randint(0, 10**9)}.example.com"
    question = b"".join(bytes([len(part)]) + part.encode() for part in name.split(".")) + b"\0"
    packet = struct.pack("!HHHHHH", query_id, 0x0100, 1, 0, 0, 0) + question + struct.pack("!HH", 1, 1)
    try:
        # getaddrinfo gives the right sockaddr for both families (IPv6 needs a 4-tuple)
        family, _type, _proto, _name, sockaddr = socket.getaddrinfo(server, 53, type=socket.SOCK_DGRAM,
                                                                    flags=socket.AI_NUMERICHOST)[0]
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            start = time.perf_counter()
            sock.sendto(packet, sockaddr)
            while True:
                data, _addr = sock.recvfrom(512)
                if len(data) >= 4 and struct.unpack("!H", data[:2])[0] == query_id:
                    rcode = struct.unpack("!H", data[2:4])[0] & 0x0F
                    return True, (time.perf_counter() - start) * 1000, rcode
    except (OSError, ValueError, UnicodeError):   # unreachable, timeout or a malformed address
        return False, None, None


# ------------------------------------------------------------------ data sources

def _linux_routes():
    code, out = _run(["ip", "-j", "-4", "route", "show", "table", "all"])
    try:
        return json.loads(out) if code == 0 else []
    except ValueError:
        return []


def _windows_routes():
    """IPv4 routes from `route print -4`: list of dicts with dst, mask, gateway, interface, metric."""
    code, out = _run(["route", "print", "-4"])
    routes = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 5 and re.match(r"^\d+\.\d+\.\d+\.\d+$", parts[0]) and re.match(r"^\d+\.", parts[1]):
            routes.append({"dst": parts[0], "mask": parts[1], "gateway": parts[2], "interface": parts[3],
                           "metric": parts[4]})
    return routes


def _windows_ipv6_default_routes():
    """Active ::/0 routes from `route print -6` as "via <gateway> if <index> metric <n>" strings.

    Parsed by structure, not by the translated headings: active routes are the table between the
    third and fourth "=====" separator lines, rows are "If Metric Destination Gateway".
    """
    code, out = _run(["route", "print", "-6"])
    routes, separators = [], 0
    for line in out.splitlines():
        if line.startswith("====="):
            separators += 1
            continue
        parts = line.split()
        if separators == 3 and len(parts) == 4 and parts[0].isdigit() and parts[1].isdigit() and parts[2] == "::/0":
            routes.append(f"::/0 via {parts[3]} if {parts[0]} metric {parts[1]}")
    return routes


def _interface_up(name, stats):
    st = stats.get(name)
    return bool(st and st.isup)


# ------------------------------------------------------------------ checks

def check_routes():
    stats = psutil.net_if_stats()
    details, problems = [], []
    if PLATFORM == "linux":
        routes = [r for r in _linux_routes() if r.get("table", "main") in ("main", None) or "table" not in r]
        defaults = [r for r in routes if r.get("dst") == "default"]
        splits = [r for r in routes if r.get("dst") in ("0.0.0.0/1", "128.0.0.0/1")]
        for r in defaults + splits:
            dev = r.get("dev", "?")
            down = "linkdown" in r.get("flags", []) or not _interface_up(dev, stats)
            details.append(f"{r.get('dst')} via {r.get('gateway', 'direct')} dev {dev} metric {r.get('metric', 0)}"
                           + (_("  (interface down)") if down else ""))
            if down:
                problems.append(_("route {dst} points to {dev}, which is down or missing").format(dst=r.get('dst'), dev=dev))
        if splits:
            problems.append(_("0.0.0.0/1 + 128.0.0.0/1 routes override the default route; this is how VPN "
                              "clients capture traffic"))
        if len({r.get("dev") for r in defaults}) > 1:
            details.append(_("Several default routes exist; the lowest metric wins."))
        code, out = _run(["ip", "-j", "rule"])
        try:
            rules = json.loads(out) if code == 0 else []
        except ValueError:
            rules = []
        extra = [r for r in rules if r.get("table") not in ("local", "main", "default")]
        for r in extra:
            details.append(_("policy rule {priority}: table {table}").format(priority=r.get('priority'), table=r.get('table'))
                           + (f" fwmark {r.get('fwmark')}" if r.get("fwmark") else ""))
        if extra and not any(VPN_NAME_RE.match(n) and _interface_up(n, stats) for n in stats):
            problems.append(_("extra routing rules exist although no VPN interface is up"))
    elif PLATFORM == "windows":
        routes = _windows_routes()
        defaults = [r for r in routes if r["dst"] == "0.0.0.0" and r["mask"] == "0.0.0.0"]
        splits = [r for r in routes if (r["dst"], r["mask"]) in (("0.0.0.0", "128.0.0.0"), ("128.0.0.0", "128.0.0.0"))]
        for r in defaults + splits:
            details.append(f"{r['dst']}/{r['mask']} via {r['gateway']} if {r['interface']} metric {r['metric']}")
        if splits:
            problems.append(_("0.0.0.0/1 + 128.0.0.0/1 routes override the default route (VPN style)"))
    else:
        code, out = _run(["netstat", "-rn", "-f", "inet"])
        details = [line for line in out.splitlines() if line.startswith(("default", "0/1", "128.0/1"))]
        if any(line.startswith(("0/1", "128.0/1")) for line in details):
            problems.append(_("0/1 + 128.0/1 routes override the default route (VPN style)"))

    if not details:
        return _check("routes", "Routing table", "fail", _("No default route: traffic cannot leave this network."),
                      [], _("Renew the DHCP lease or reconnect the network."), "renew_ip")
    if problems:
        return _check("routes", "Routing table", "warn", problems[0][0].upper() + problems[0][1:] + ".",
                      details + [_("Problem: {problem}").format(problem=p) for p in problems[1:]],
                      _("Disconnect or remove the leftover VPN connection; then renew the IP address. A reboot also "
                        "clears routes that a removed VPN left behind."), "renew_ip")
    return _check("routes", "Routing table", "ok", _("Default route looks normal."), details)


def check_dns():
    detector = NetworkDetector()
    servers = [s for s in detector.get_dns_servers() if s != "N/A"]
    if not servers:
        return _check("dns", "DNS servers", "fail", _("No DNS server is configured."), [],
                      _("Renew the IP address or set DNS manually (for example 1.1.1.1 and 8.8.8.8)."), "renew_ip")
    details, dead = [], []
    for server in servers[:6]:
        answered, ms, rcode = dns_query(server)
        if answered:
            details.append(_("{server}: answered in {ms:.1f} ms (rcode {rcode})").format(server=server, ms=ms, rcode=rcode))
        else:
            details.append(_("{server}: no answer within 2 s").format(server=server))
            dead.append(server)
    if PLATFORM == "linux" and shutil.which("resolvectl"):
        code, out = _run(["resolvectl", "dns"])
        stats = psutil.net_if_stats()
        for line in out.splitlines():
            match = re.match(r"Link \d+ \(([^)]+)\):\s*(.*)", line)
            if match and match.group(2).strip():
                iface = match.group(1)
                state = "up" if _interface_up(iface, stats) else "down"
                state_text = _("up") if state == "up" else _("down")
                details.append(_("per-link DNS on {iface} ({state}): {servers}").format(
                    iface=iface, state=state_text, servers=match.group(2).strip()))
                if state == "down" or (VPN_NAME_RE.match(iface) and state != "up"):
                    dead.append(_("servers on {iface}").format(iface=iface))
    if dead and len(dead) >= len(servers):
        return _check("dns", "DNS servers", "fail", _("None of the configured DNS servers answer."), details,
                      _("Flush the DNS cache and renew the IP address. If a VPN was removed, its DNS servers may still "
                        "be configured; remove them or switch to 1.1.1.1 / 8.8.8.8."), "flush_dns")
    if dead:
        return _check("dns", "DNS servers", "warn", _("Some DNS servers do not answer: {servers}.").format(servers=', '.join(dead)), details,
                      _("Lookups that hit a dead server stall for seconds, which feels like short drops. Remove the "
                        "dead server (often left by a VPN) and flush the DNS cache."), "flush_dns")
    return _check("dns", "DNS servers", "ok", _("All {count} DNS server(s) answer.").format(count=len(servers)), details)


def check_virtual_adapters():
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    found = []
    descriptions = {}
    if PLATFORM == "windows":
        # IP Helper API: same adapter names as psutil, no PowerShell start-up or console encoding issues
        try:
            descriptions = {a["name"]: a["description"] for a in winnet.adapter_addresses() or []}
        except (OSError, ValueError):
            pass
    for name in stats:
        description = descriptions.get(name, "")
        if VPN_NAME_RE.match(name) or VPN_DESC_RE.search(description):
            up = stats[name].isup
            # APIPA (169.254.x.x) is what Windows gives every disconnected adapter; it is not a real address
            has_ip = any(a.family == socket.AF_INET and not a.address.startswith("169.254.")
                         for a in addrs.get(name, []))
            found.append((name, description, up, has_ip))
    if PLATFORM == "linux" and shutil.which("nmcli"):
        code, out = _run(["nmcli", "-t", "-f", "NAME,TYPE,DEVICE", "connection", "show"])
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) >= 2 and parts[1] in ("vpn", "wireguard", "tun"):
                found.append((_("profile '{name}'").format(name=parts[0]), parts[1], bool(parts[2:] and parts[2]), False))
    if not found:
        return _check("adapters", "VPN and virtual adapters", "ok", _("No VPN adapters or VPN profiles found."))
    details = [f"{name}{' — ' + desc if desc else ''}: {_('up') if up else _('down')}"
               f"{_(', has an IPv4 address') if has_ip else ''}" for name, desc, up, has_ip in found]
    active = [f for f in found if f[2]]
    if active:
        return _check("adapters", "VPN and virtual adapters", "info",
                      _("{count} VPN connection(s) are active; traffic may go through them.").format(count=len(active)), details)
    return _check("adapters", "VPN and virtual adapters", "warn",
                  _("VPN adapters or profiles are present but not connected. If you removed that VPN, these are "
                    "leftovers."), details,
                  _("Delete unused VPN profiles and adapters (Linux: nmcli connection delete <name>; Windows: Device "
                    "Manager → Network adapters → uninstall the TAP/Wintun/WireGuard adapter)."))


def _reg_value(root, path, name):
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, root), path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def _windows_proxy_settings():
    """WinINET and WinHTTP proxy settings read from the registry (the netsh / reg text is translated)."""
    details = []
    inet = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    if _reg_value("HKEY_CURRENT_USER", inet, "ProxyEnable") == 1:
        server = _reg_value("HKEY_CURRENT_USER", inet, "ProxyServer")
        details.append(_("Windows (WinINET) proxy is enabled for this user") + (f": {server}" if server else ""))
    # What `netsh winhttp show proxy` reports: DWORD version, counter, flags, then the length-prefixed
    # proxy server string. Flag 0x2 (PROXY_TYPE_PROXY) means a proxy is set; a missing value is direct.
    blob = _reg_value("HKEY_LOCAL_MACHINE", inet + r"\Connections", "WinHttpSettings")
    if isinstance(blob, bytes) and len(blob) >= 16:
        flags, length = struct.unpack_from("<II", blob, 8)
        if flags & 0x2:
            server = blob[16:16 + length].decode("ascii", errors="replace")
            details.append(_("WinHTTP proxy: {server}").format(server=server or _('set')))
    return details


def check_proxy():
    details = []
    for var in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        if os.environ.get(var):
            details.append(_("environment {var}={value}").format(var=var, value=os.environ[var]))
    if PLATFORM == "linux":
        kde = os.path.expanduser("~/.config/kioslaverc")
        try:
            with open(kde, encoding="utf-8") as f:
                match = re.search(r"^ProxyType=(\d)", f.read(), re.MULTILINE)
            if match and match.group(1) != "0":
                details.append(_("KDE proxy enabled (ProxyType={type}) in {path}").format(type=match.group(1), path=kde))
        except OSError:
            pass
        if shutil.which("gsettings"):
            code, out = _run(["gsettings", "get", "org.gnome.system.proxy", "mode"])
            if code == 0 and out.strip().strip("'") not in ("none", ""):
                details.append(_("GNOME proxy mode: {mode}").format(mode=out.strip()))
    elif PLATFORM == "windows":
        details += _windows_proxy_settings()
    if details:
        return _check("proxy", "Proxy settings", "warn", _("A proxy is configured. If it is unreachable, web traffic "
                                                              "fails while ping still works."), details,
                      _("Turn the proxy off in system settings if you did not set it up on purpose."))
    return _check("proxy", "Proxy settings", "ok", _("No system proxy is configured."))


def check_mtu(target=None):
    """Detect MTU black holes: large DF packets dropped silently instead of being reported."""
    if target is None:
        target = targets.get("internet_ping_host")
    def probe(payload):
        """(reply received, "fragmentation needed" reported)."""
        if PLATFORM == "windows":
            # IcmpSendEcho returns a status code; ping.exe only prints a translated sentence for it
            echo = winnet.icmp_echo(target, timeout_ms=1500, size=payload, dont_fragment=True)
            if echo is not None:
                return echo[0] == winnet.IP_SUCCESS, echo[0] == winnet.IP_PACKET_TOO_BIG
            cmd = ping_command(target, 1.5, extra=("-f", "-l", str(payload)))
        elif PLATFORM == "darwin":
            cmd = ["ping", "-c", "1", "-t", "2", "-D", "-s", str(payload), target]
        else:
            cmd = ["ping", "-c", "1", "-W", "2", "-M", "do", "-s", str(payload), target]
        code, out = _run(cmd, timeout=5)
        # English wording is reliable here: POSIX pings run with LC_ALL=C
        too_big = bool(re.search(r"(too long|needs to be fragmented|frag needed|mtu)", out, re.IGNORECASE))
        return bool(parse_ping_output(out)), too_big

    small_ok, _unused = probe(56)
    if not small_ok:
        return _check("mtu", "Packet size (MTU)", "info", _("Skipped: {target} does not answer ping.").format(target=target))
    ok, reported = probe(1472)
    if ok:
        return _check("mtu", "Packet size (MTU)", "ok", _("Full-size 1500-byte packets reach the internet."))
    low, high = 1200, 1472
    while low < high:
        middle = (low + high + 1) // 2
        if probe(middle)[0]:
            low = middle
        else:
            high = middle - 1
    path_mtu = low + 28
    if reported:
        return _check("mtu", "Packet size (MTU)", "info",
                      _("Path MTU is {mtu} bytes and the network reports it correctly.").format(mtu=path_mtu),
                      [_("Largest unfragmented ping payload: {size} bytes").format(size=low),
                       _("1492 is normal for PPPoE connections.")])
    return _check("mtu", "Packet size (MTU)", "warn",
                  _("Packets above {mtu} bytes are dropped silently (MTU black hole).").format(mtu=path_mtu),
                  [_("Largest unfragmented ping payload: {size} bytes").format(size=low)],
                  _("Some sites will hang or load partially. Lower the interface MTU to "
                    "{mtu} or fix the router or VPN that drops the 'fragmentation needed' messages.").format(mtu=path_mtu))


def check_ipv6():
    """A default IPv6 route without working IPv6 makes many connections wait before falling back."""
    has_route, details = False, []
    if PLATFORM == "linux":
        code, out = _run(["ip", "-j", "-6", "route", "show", "default"])
        has_route = code == 0 and out.strip() not in ("", "[]")
    elif PLATFORM == "windows":
        details = _windows_ipv6_default_routes()
        has_route = bool(details)
    if not has_route:
        return _check("ipv6", "IPv6 connectivity", "ok", _("No IPv6 default route; IPv4 is used."))
    try:
        with socket.create_connection(("2001:4860:4860::8888", 53), timeout=3):
            pass
        return _check("ipv6", "IPv6 connectivity", "ok", _("IPv6 works."), details)
    except OSError as e:
        return _check("ipv6", "IPv6 connectivity", "warn",
                      _("An IPv6 route exists but IPv6 does not reach the internet."), details + [str(e)],
                      _("Connections may stall before falling back to IPv4. Fix IPv6 on the router or disable it on "
                        "this connection."))


def check_resolv_conf():
    if PLATFORM != "linux":
        return None
    path = "/etc/resolv.conf"
    try:
        target = os.path.realpath(path)
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        return _check("resolvconf", "resolv.conf", "warn", _("Cannot read {path}: {error}").format(path=path, error=e))
    managed = "systemd/resolve" in target or "NetworkManager" in text or "systemd-resolved" in text
    vpn_marks = [line for line in text.splitlines() if re.search(r"vpn|openvpn|wireguard|wg-quick", line, re.I)]
    details = [f"{path} -> {target}"] + vpn_marks[:3]
    if vpn_marks:
        return _check("resolvconf", "resolv.conf", "warn", _("resolv.conf was written by a VPN tool."), details,
                      _("Restore it: sudo ln -sf ../run/systemd/resolve/stub-resolv.conf /etc/resolv.conf, then "
                        "restart NetworkManager."))
    if not managed:
        return _check("resolvconf", "resolv.conf", "info", _("resolv.conf is a static file, not managed by the "
                                                                  "network service."), details)
    return _check("resolvconf", "resolv.conf", "ok", _("Managed by the system resolver."), details)


def _third_party_winsock_providers(providers):
    """Display lines for the providers that are not Windows' own: a DLL outside System32/SysWOW64, or a
    layered service provider (LSP) anywhere, since Windows itself ships none."""
    found = set()
    for provider in providers:
        path = provider.get("path") or "?"
        if provider.get("layered") or not winnet.is_windows_provider_path(provider.get("path")):
            kind = _("layered provider, ") if provider.get("layered") else ""
            found.add(_("{path} ({kind}{name}, {catalog}-bit catalog)").format(
                path=path, kind=kind, name=provider.get('name') or _('unnamed'), catalog=provider.get('catalog')))
    return sorted(found)


def check_windows_winsock():
    if PLATFORM != "windows":
        return None
    # WSCEnumProtocols + WSCGetProviderPath: the data behind `netsh winsock show catalog`, whose labels
    # are translated
    try:
        providers = winnet.winsock_providers()
    except (OSError, ValueError):
        providers = None
    if not providers:
        return _check("winsock", "Winsock catalog", "info", _("The Winsock catalog could not be read."))
    third_party = _third_party_winsock_providers(providers)
    if third_party:
        return _check("winsock", "Winsock catalog", "warn", _("Non-Windows network providers are installed in "
                                                                  "Winsock (often left by VPN or security software)."), third_party,
                      _("Run 'netsh winsock reset' as administrator and restart."))
    return _check("winsock", "Winsock catalog", "ok", _("Only Windows providers are registered "
                                                             "({count} catalog entries).").format(count=len(providers)))


CHECKS = [
    ("routes", N_("Routing table"), check_routes),
    ("dns", N_("DNS servers"), check_dns),
    ("adapters", N_("VPN and virtual adapters"), check_virtual_adapters),
    ("proxy", N_("Proxy settings"), check_proxy),
    ("mtu", N_("Packet size (MTU)"), check_mtu),
    ("ipv6", N_("IPv6 connectivity"), check_ipv6),
    ("resolvconf", N_("resolv.conf"), check_resolv_conf),
    ("winsock", N_("Winsock catalog"), check_windows_winsock),
]


def _is_cancelled(cancel):
    """cancel is a callable returning bool, or an object with is_set() (threading.Event)."""
    if cancel is None:
        return False
    if hasattr(cancel, "is_set"):
        return bool(cancel.is_set())
    return bool(cancel())


def run_scan(progress_callback=None, cancel=None):
    """Run every check for this OS; progress_callback(check_id, result_or_None) before/after each.

    cancel (callable returning bool, or an object with is_set()) is checked before each check; once it is
    true the scan stops and returns the results collected so far."""
    results = []
    for check_id, title, func in CHECKS:
        if _is_cancelled(cancel):
            break
        if progress_callback:
            progress_callback(check_id, None)
        try:
            result = func()
        except Exception as e:   # one broken check must not stop the scan
            result = _check(check_id, title, "info", _("Check could not run: {error}").format(error=e))
        if result is None:
            continue
        results.append(result)
        if progress_callback:
            progress_callback(check_id, result)
    return results


def scan_as_text(results):
    lines = [_("Network health scan")]
    for r in results:
        lines.append(f"[{r['status'].upper()}] {_(r['title'])}: {r['summary']}")
        lines += [f"    {d}" for d in r["details"]]
        if r["fix"]:
            lines.append(_("    Fix: {fix}").format(fix=r['fix']))
    return "\n".join(lines)
