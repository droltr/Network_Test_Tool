"""Internet address check: public IP, NAT situation and IPv6 status.

lookup() asks the Teams media relay (STUN, UDP 3478, the host the Teams checks already use) for the
address the internet sees, compares it with this machine's addresses and the first hops of a
traceroute, and classifies the situation with classify_nat().

Limits, stated plainly: everything is seen from the inside. A carrier-grade NAT that does not answer
traceroute, or one that uses public-looking addresses, cannot be seen. "nat" therefore means "no sign
of CGNAT", not proof that there is none.

Importing this module needs only the standard library and psutil-free project modules; everything
heavier (psutil, the STUN and ASN helpers) is imported inside functions.
"""
import ipaddress
import socket
import threading
import time

from network.netutil import CGNAT
from utils.i18n import _, N_

NAT_KINDS = ("none", "nat", "cgnat", "double_nat", "possible_double_nat", "unknown")

NAT_LABELS = {
    "none": N_("Direct public address"),
    "nat": N_("Behind one router (normal)"),
    "cgnat": N_("Carrier-grade NAT (CGNAT)"),
    "double_nat": N_("Double NAT"),
    "possible_double_nat": N_("Possibly double NAT"),
    "unknown": N_("Could not determine"),
}

NAT_EXPLANATIONS = {
    "none": N_("This device has the public address itself, so incoming connections can reach it unless a firewall "
               "blocks them. Port forwarding is not needed; check the firewall for hosting games or remote access."),
    "nat": N_("One router shares the public address between your devices. This is normal: games and remote access "
              "work with a port forward on the router, or with UPnP. No sign of carrier-grade NAT was found."),
    "cgnat": N_("Your provider shares one public address between many customers, so port forwarding on your own "
                "router cannot work and hosting or remote access from outside fails. Ask the provider for a public "
                "(static) address, or use a relay or VPN service."),
    "double_nat": N_("Two routers in a row translate your traffic. Port forwarding must be set on both, which often "
                     "fails for games and remote access. Put the second router in bridge or access-point mode, or "
                     "forward the ports on both."),
    "possible_double_nat": N_("A private address was seen right behind your router. That can be a second router in "
                              "your home, but it can also be your provider's internal network, which is common on "
                              "PPPoE and fiber lines. To check, open your router's status page and look at its "
                              "WAN or Internet address: if it is the same as the public address shown here, there "
                              "is no double NAT and nothing needs to change. Only if the router's WAN address is "
                              "private, a second router or modem translates your traffic: then put it in bridge "
                              "or access-point mode, or forward the ports on both."),
    "unknown": N_("The public address could not be found, so the situation cannot be judged. Check the internet "
                  "connection and that UDP port 3478 is not blocked, then try again."),
}

STUN_HOST = "worldaz.tr.teams.microsoft.com"
STUN_PORT = 3478
IPV6_PROBE = ("2606:4700:4700::1111", 53)
TRACE_MAX_HOPS = 4
TRACE_BUDGET_S = 8.0

_RFC1918 = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


_HOME_LAN = ipaddress.ip_network("192.168.0.0/16")


def _v4(value):
    try:
        address = ipaddress.ip_address(str(value).strip())
    except (ValueError, TypeError):
        return None
    return address if address.version == 4 else None


def _is_rfc1918(address):
    return any(address in net for net in _RFC1918)


def classify_nat(public_ip, local_ips, gateway, early_hops):
    """(kind, evidence) from the public address, this machine's IPv4 addresses, the default gateway and
    the hop addresses between the gateway and the first public hop (at most the first 4 hops).
    Pure function; invalid and IPv6 inputs are ignored."""
    evidence = []
    public = _v4(public_ip)
    if public is None:
        return "unknown", [_("No public IPv4 address was reported.")]
    locals_ = [a for a in (_v4(x) for x in local_ips or []) if a is not None]
    if public in locals_:
        return "none", [_("The public address {address} is assigned to this device.").format(address=public)]
    for address in locals_:
        if address in CGNAT:
            return "cgnat", [_("This device's address {address} is inside the carrier-grade NAT range "
                               "100.64.0.0/10.").format(address=address)]
    gw = _v4(gateway)
    hops = [(i, _v4(h)) for i, h in enumerate(early_hops or [], start=2)]
    for number, address in hops:
        if address is not None and address in CGNAT:
            return "cgnat", [_("Hop {number} is {address}, inside the carrier-grade NAT range 100.64.0.0/10.").format(
                number=number, address=address)]
    # Private hops behind the gateway. A private address alone does not prove a second router at home:
    # many providers use RFC 1918 addresses inside their own network (PPPoE concentrators), so:
    #  - strong evidence (double_nat): the first hop behind a private gateway is a 192.168.x.x address
    #    that is neither the gateway nor in this device's own /24 (a second home router's LAN range);
    #  - weak evidence (possible_double_nat): any other private hop. 10.x and 172.16/12 are typical for
    #    provider-internal networks and are never treated as proof.
    private_hops = [(n, a) for n, a in hops if a is not None and _is_rfc1918(a) and a != gw]
    for number, address in private_hops:
        if (number == 2 and address in _HOME_LAN and gw is not None and _is_rfc1918(gw)
                and not any(address in ipaddress.ip_network(f"{a}/24", strict=False) for a in locals_)):
            return "double_nat", [_("Hop {number} is {address}, a private address behind the gateway"
                                    "{gateway}: a second router translates addresses.").format(
                number=number, address=address, gateway=' ' + str(gw) if gw else '')]
    if private_hops:
        number, address = private_hops[0]
        evidence.append(_("Hop {number} is {address}, a private address behind the gateway{gateway}.").format(
            number=number, address=address, gateway=' ' + str(gw) if gw else ''))
        if address not in _HOME_LAN:
            evidence.append(_("Addresses in {range} are often used inside the provider's own network."
                              ).format(range="10.0.0.0/8" if address in _RFC1918[0] else "172.16.0.0/12"))
        evidence.append(_("This alone does not prove a second router at home."))
        return "possible_double_nat", evidence
    if locals_ and any(_is_rfc1918(a) for a in locals_):
        evidence.append(_("This device has the private address {local}, the internet sees {public}.").format(
            local=next(a for a in locals_ if _is_rfc1918(a)), public=public))
        evidence.append(_("No carrier-grade or second private address was seen in the first hops."))
        return "nat", evidence
    if locals_:
        evidence.append(_("This device's addresses differ from the public address {public}.").format(public=public))
        return "nat", evidence
    return "unknown", [_("This device has no usable IPv4 address to compare with.")]


def _is_cancelled(cancel):
    """cancel is a callable returning bool, or an object with is_set() (threading.Event)."""
    if cancel is None:
        return False
    if hasattr(cancel, "is_set"):
        return bool(cancel.is_set())
    return bool(cancel())


def _progress(progress, text):
    if progress:
        try:
            progress(text)
        except Exception:  # noqa: BLE001
            pass


def _local_ipv4s():
    from network.detector import NetworkDetector
    found = [ip for ip in NetworkDetector().get_local_ip() if _v4(ip) is not None]
    # Link-local (169.254.0.0/16) addresses belong to adapters without a connection: noise, unless alone.
    usable = [ip for ip in found if not _v4(ip).is_link_local]
    return usable or found


def _gateway():
    from network.detector import NetworkDetector
    gateways = [g for g in NetworkDetector().get_default_gateway() if _v4(g) is not None]
    return gateways[0] if gateways else None


def _stun():
    from network.office_services import stun_binding
    return stun_binding


def _trace_hops(target, budget=TRACE_BUDGET_S, max_hops=TRACE_MAX_HOPS):
    """[(hop_number, address or None)] for the first hops; raises on failure."""
    from network.trace import TraceRoute
    tracer = TraceRoute()
    hops, errors = [], []

    def collect(data):
        if data.get("error"):
            errors.append(data["error"])
        elif data.get("hop") is not None:
            hops.append((data["hop"], data.get("ip")))

    worker = threading.Thread(target=tracer.run_trace, args=(target, collect, max_hops), daemon=True)
    worker.start()
    worker.join(budget)
    if worker.is_alive():
        tracer.stop()
        worker.join(2)
    if errors and not hops:
        raise RuntimeError(errors[0])
    return hops


def _early_hops(hops, gateway):
    """Addresses after the gateway and before the first public hop."""
    gw = _v4(gateway)
    result, seen_gateway = [], gw is None
    for _number, ip in sorted(hops, key=lambda h: h[0]):
        address = _v4(ip)
        if address is None:
            result.append(None)      # keeps hop numbering; classify_nat ignores it
            continue
        if not seen_gateway:
            if address == gw:
                seen_gateway = True
            continue
        if not (_is_rfc1918(address) or address in CGNAT):
            break
        result.append(str(address))
    if gw is None and result:
        result = result[1:]          # without a known gateway the first hop is the gateway
    return result


def _global_ipv6_addresses():
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET6):
            found.append(info[4][0])
    except OSError:
        pass
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family == socket.AF_INET6:
                    found.append(addr.address)
    except Exception:  # noqa: BLE001
        pass
    result = []
    for text in found:
        try:
            address = ipaddress.ip_address(text.split("%")[0])
        except ValueError:
            continue
        if address.version == 6 and address.is_global and str(address) not in result:
            result.append(str(address))
    return result


def _ipv6_reachable(timeout):
    with socket.create_connection(IPV6_PROBE, timeout=timeout):
        pass
    return True


def _check_ipv6(timeout):
    addresses = _global_ipv6_addresses()
    info = {"addresses": addresses, "has_global": bool(addresses), "reachable": None,
            "detail": _("No global IPv6 address on this machine; IPv4 is used.")}
    if not addresses:
        return info
    try:
        _ipv6_reachable(timeout)
        info.update(reachable=True, detail=_("IPv6 works: a global address exists and the internet answers over IPv6."))
    except OSError as e:
        info.update(reachable=False, detail=_("A global IPv6 address exists but IPv6 does not reach the internet ({error}).").format(error=e))
    return info


def _asn(ip):
    from network.game_server import lookup_asn
    return lookup_asn(ip)


def lookup(timeout=3.0, trace=True, cancel=None, progress=None):
    """Public address, NAT kind and IPv6 status. Never raises; see the module docstring for the limits."""
    started = time.monotonic()
    result = {"public_ip": None, "public_port": None, "stun_server": f"{STUN_HOST}:{STUN_PORT}",
              "local_ips": [], "gateway": None, "nat": "unknown", "nat_label": _(NAT_LABELS["unknown"]),
              "nat_explanation": _(NAT_EXPLANATIONS["unknown"]), "evidence": [], "asn": None,
              "ipv6": {"addresses": [], "has_global": False, "reachable": None, "detail": ""},
              "errors": [], "duration_s": 0.0}
    errors = result["errors"]

    def stopped():
        try:
            return _is_cancelled(cancel)
        except Exception:  # noqa: BLE001
            return False

    def finish():
        result["duration_s"] = round(time.monotonic() - started, 2)
        return result

    try:
        if stopped():
            errors.append(_("Cancelled."))
            result["evidence"] = [_("The check was cancelled before it started.")]
            return finish()

        try:
            result["local_ips"] = _local_ipv4s()
            result["gateway"] = _gateway()
        except Exception as e:  # noqa: BLE001
            errors.append(_("Local addresses: {error}").format(error=e))

        _progress(progress, "Asking for the public address")
        try:
            answer = _stun()(STUN_HOST, STUN_PORT, timeout)
            if answer.get("ok") and answer.get("mapped_address"):
                result["public_ip"] = answer["mapped_address"]
                result["public_port"] = answer.get("mapped_port")
            else:
                errors.append(_("Public address: {error}").format(
                    error=answer.get('error') or _("no answer from the STUN server")))
        except Exception as e:  # noqa: BLE001
            errors.append(_("Public address: {error}").format(error=e))

        early = []
        if trace and not stopped():
            _progress(progress, "Checking the first hops")
            try:
                from network import targets
                hops = _trace_hops(targets.get("internet_ping_host"))
                early = _early_hops(hops, result["gateway"])
            except Exception as e:  # noqa: BLE001
                errors.append(_("Trace: {error}").format(error=e))

        try:
            kind, evidence = classify_nat(result["public_ip"], result["local_ips"], result["gateway"], early)
        except Exception as e:  # noqa: BLE001
            kind, evidence = "unknown", []
            errors.append(_("Classification: {error}").format(error=e))
        result.update(nat=kind, nat_label=_(NAT_LABELS[kind]), nat_explanation=_(NAT_EXPLANATIONS[kind]),
                      evidence=evidence)

        if not stopped():
            _progress(progress, "Checking IPv6")
            try:
                result["ipv6"] = _check_ipv6(timeout)
            except Exception as e:  # noqa: BLE001
                errors.append(_("IPv6: {error}").format(error=e))

        if result["public_ip"] and kind != "unknown" and not stopped():
            _progress(progress, "Looking up the provider")
            try:
                result["asn"] = _asn(result["public_ip"])
            except Exception as e:  # noqa: BLE001
                errors.append(_("Provider: {error}").format(error=e))
    except Exception as e:  # noqa: BLE001
        errors.append(_("Unexpected error: {error}").format(error=e))
    return finish()


def as_text(result):
    """Plain English multi-line summary for copy and export."""
    try:
        lines = [_("Internet address check: {label}").format(label=result.get('nat_label', '')),
                 _("Public IP: {address}").format(address=result.get('public_ip') or _("unknown"))
                 + (_(" (port {port})").format(port=result['public_port']) if result.get("public_port") else ""),
                 _("Local addresses: {addresses}").format(
                     addresses=', '.join(result.get('local_ips') or []) or _("none")),
                 _("Gateway: {address}").format(address=result.get('gateway') or _("unknown"))]
        asn = result.get("asn")
        if asn:
            lines.append(_("Provider: AS{asn} {owner}").format(asn=asn.get('asn'), owner=asn.get('owner', '')).rstrip())
        if result.get("nat_explanation"):
            lines.append(result["nat_explanation"])
        for item in result.get("evidence") or []:
            lines.append(f"- {item}")
        v6 = result.get("ipv6") or {}
        lines.append(_("IPv6: {detail}").format(detail=v6.get('detail', '')))
        for address in v6.get("addresses") or []:
            lines.append(f"  {address}")
        for error in result.get("errors") or []:
            lines.append(_("Note: {note}").format(note=error))
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        return _("Internet address check: summary unavailable ({error})").format(error=e)
