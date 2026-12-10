"""Scan the local network: find the devices on the PC's own subnet.

What is sent: one ICMP echo request (ping) to each address of the PC's own private /24 network (at most 254
addresses), then the operating system's ARP table is read (nothing is sent for that), then reverse DNS lookups
(PTR) for the devices found are sent to the system's configured DNS resolver, within a total budget of about
three seconds. Nothing leaves the local network except those name lookups to the configured DNS server.

Only private (RFC 1918) networks of at most 254 hosts are accepted. Use this only on networks you are allowed
to scan: scanning a network without permission can be against the rules of its owner or against the law.

Standard library only at import time; psutil-dependent code is imported inside the functions.
"""
import concurrent.futures
import ipaddress
import socket
import threading
import time

from utils.i18n import _

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MAX_HOSTS = 254
NAME_BUDGET_S = 3.0


def _is_private_network(network):
    return network.version == 4 and any(network.subnet_of(p) for p in PRIVATE_NETWORKS)


def _interface_data():
    """[{"name", "status", "ipv4", "netmask", "virtual"}] from the detector and psutil (imported lazily)."""
    import psutil
    from network.detector import NetworkDetector

    masks = {}
    for name, addrs in psutil.net_if_addrs().items():
        for addr in addrs:
            if addr.family == socket.AF_INET:
                masks[name] = addr.netmask
    data = []
    for iface in NetworkDetector().get_network_interfaces():
        data.append({"name": iface.get("name"), "status": iface.get("status"), "ipv4": iface.get("ipv4"),
                     "netmask": masks.get(iface.get("name")), "virtual": bool(iface.get("virtual"))})
    return data


def local_subnets():
    """Private IPv4 networks of the active, non-virtual interfaces.

    Returns [{"interface", "address", "network": "192.0.2.0/24", "hosts": int, "narrowed": bool}].
    A network larger than /24 is narrowed to the /24 that contains the PC's address.
    """
    found = []
    seen = set()
    for iface in _interface_data():
        if iface.get("status") != "Up" or iface.get("virtual"):
            continue
        try:
            address = ipaddress.ip_address(iface.get("ipv4"))
            network = ipaddress.ip_network(f"{address}/{iface.get('netmask')}", strict=False)
        except (ValueError, TypeError):
            continue
        if address.version != 4 or not any(address in p for p in PRIVATE_NETWORKS):
            continue                      # loopback, link-local 169.254/16, CGNAT and public are skipped
        narrowed = network.prefixlen < 24
        if narrowed:
            network = ipaddress.ip_network(f"{address}/24", strict=False)
        hosts = len(list(network.hosts()))
        if hosts < 1 or str(network) in seen:
            continue
        seen.add(str(network))
        found.append({"interface": iface.get("name"), "address": str(address), "network": str(network),
                      "hosts": hosts, "narrowed": narrowed})
    return found


def _default_ping(ip, timeout):
    from network.ping import ping_reply
    return ping_reply(ip, timeout) is not None


def _default_arp():
    from network.advanced import AdvancedDiagnostics
    return AdvancedDiagnostics().get_arp_table()


def _default_resolve(ip):
    return socket.gethostbyaddr(ip)[0]


def _own_addresses():
    try:
        import psutil
        return {a.address for addrs in psutil.net_if_addrs().values() for a in addrs if a.family == socket.AF_INET}
    except Exception:
        return set()


def _gateways():
    try:
        from network.detector import NetworkDetector
        return set(NetworkDetector().get_default_gateway() or [])
    except Exception:
        return set()


def _normal_mac(mac):
    return str(mac).strip().lower().replace("-", ":")


def _is_group_mac(mac):
    """Broadcast (ff:...) and multicast (01:00:5e:..., low bit of the first byte) addresses."""
    try:
        return bool(int(mac.split(":")[0], 16) & 1)
    except ValueError:
        return True


def _cancelled(cancel):
    if cancel is None:
        return False
    return bool(cancel() if callable(cancel) else cancel.is_set())


def _ip_key(ip):
    return tuple(int(p) for p in ip.split("."))


def scan(network, progress=None, cancel=None, workers=32, timeout=1.0, ping=None, arp=None, resolve=None,
         own=None, gateways=None):
    """Ping sweep of a private network, merged with the ARP table, then reverse DNS names.

    Returns {"network", "devices": [{"ip", "mac", "name", "responded", "self", "gateway"}], "scanned",
    "duration_s", "error", "cancelled"}. progress(done, total) is called after each address; cancel is an
    Event or a callable. ping(ip, timeout) -> bool, arp() -> list of get_arp_table() entries and
    resolve(ip) -> name are injectable. own / gateways are sets of addresses of this PC and its gateways.
    """
    started = time.monotonic()
    result = {"network": str(network), "devices": [], "scanned": 0, "duration_s": 0.0, "error": None,
              "cancelled": False}

    def finish(error=None):
        result["error"] = error
        result["duration_s"] = round(time.monotonic() - started, 2)
        return result

    try:
        net = ipaddress.ip_network(str(network), strict=False)
    except ValueError:
        return finish(_("Not a valid network: {network}").format(network=network))
    if not _is_private_network(net):
        return finish(_("Only private IPv4 networks (10.x, 172.16-31.x, 192.168.x) can be scanned."))
    if net.num_addresses - 2 > MAX_HOSTS or net.num_addresses < 4:
        return finish(_("The network has {count} addresses; at most {maximum} can be scanned.").format(
            count=net.num_addresses, maximum=MAX_HOSTS))
    hosts = [str(h) for h in net.hosts()]
    ping = ping or _default_ping
    arp = arp or _default_arp
    resolve = resolve or _default_resolve
    total = len(hosts)

    responded = set()
    lock = threading.Lock()
    queue = iter(hosts)
    state = {"done": 0}

    def sweep():
        while not _cancelled(cancel):
            with lock:
                ip = next(queue, None)
            if ip is None:
                return
            try:
                ok = bool(ping(ip, timeout))
            except Exception:
                ok = False
            with lock:
                state["done"] += 1
                if ok:
                    responded.add(ip)
                if progress:
                    try:
                        progress(state["done"], total)
                    except Exception:
                        pass

    count = max(1, min(int(workers), total))
    with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
        for future in [pool.submit(sweep) for _i in range(count)]:
            future.result()
    result["scanned"] = state["done"]
    result["cancelled"] = _cancelled(cancel)

    macs = {}
    try:
        for entry in arp() or []:
            ip, mac = entry.get("ip"), _normal_mac(entry.get("mac") or "")
            if entry.get("type") == "static" or not mac or _is_group_mac(mac):
                continue
            try:
                inside = ipaddress.ip_address(ip) in net
            except ValueError:
                continue
            if inside and ip in set(hosts):
                macs[ip] = mac
    except Exception:
        pass

    own = _own_addresses() if own is None else set(own)
    gateways = _gateways() if gateways is None else set(gateways)
    devices = []
    for ip in sorted(responded | set(macs), key=_ip_key):
        devices.append({"ip": ip, "mac": macs.get(ip), "name": None, "responded": ip in responded,
                        "self": ip in own, "gateway": ip in gateways})
    # This PC never shows in its own ARP table and does not ping itself through the network
    host_set = set(hosts)
    for ip in sorted(own):
        if ip in host_set and not any(d["ip"] == ip for d in devices):
            devices.append({"ip": ip, "mac": None, "name": None, "responded": False, "self": True,
                            "gateway": ip in gateways})
    devices.sort(key=lambda d: _ip_key(d["ip"]))

    if devices and not result["cancelled"]:
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=min(16, len(devices)))
        futures = {pool.submit(resolve, d["ip"]): d for d in devices}
        concurrent.futures.wait(futures, timeout=NAME_BUDGET_S)
        for future, device in futures.items():
            if future.done() and not future.cancelled() and future.exception() is None:
                name = future.result()
                device["name"] = name or None
        pool.shutdown(wait=False, cancel_futures=True)
    result["devices"] = devices
    return finish()


def as_text(result):
    """Plain English table of a scan result, for copy and export."""
    lines = [_("Local network scan: {network}").format(network=result.get("network"))]
    if result.get("error"):
        lines.append(_("Error: {error}").format(error=result["error"]))
        return "\n".join(lines)
    devices = result.get("devices") or []
    lines.append(_("{devices} devices found, {scanned} addresses scanned in {seconds:.1f} s{cancelled}").format(
        devices=len(devices), scanned=result.get("scanned", 0), seconds=result.get("duration_s", 0),
        cancelled=_(" (cancelled)") if result.get("cancelled") else ""))
    lines.append("")
    lines.append("{:<16} {:<30} {:<18} {:<9} {}".format(
        _("IP address"), _("Name"), _("MAC address"), _("Responded"), _("Note")))
    for d in devices:
        notes = ", ".join(n for n, on in ((_("This PC"), d.get("self")), (_("Gateway"), d.get("gateway"))) if on)
        lines.append("{:<16} {:<30} {:<18} {:<9} {}".format(
            d["ip"], d.get("name") or "-", d.get("mac") or "-", _("yes") if d.get("responded") else _("no"),
            notes).rstrip())
    return "\n".join(lines)
