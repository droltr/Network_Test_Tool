"""VPN comparison: measure the connection once without and once with a VPN and show what the VPN changes.

The app never connects or disconnects a VPN; the user does that between the two measurements.
measure() takes one snapshot (public address and provider, active VPN or virtual adapters, latency,
packet loss and jitter to the internet test target, DNS speed of the fastest system DNS server) and
compare() turns two snapshots into a verdict.

What a measurement contacts: the Microsoft Teams STUN server (public address), Team Cymru's DNS
service (provider name), the internet test target (``targets.get("internet_ping_host")``, ICMP echoes),
the system DNS servers (the DNS test names of network.dns_compare).

Limits: a split-tunnel VPN only sends some traffic through the tunnel, so the public address may not
change although a VPN is connected; that case reads as "no_vpn_effect". Ping to one target says
little about other destinations, and a few seconds of measurement are a sample, not a benchmark.

Importing this module needs only the standard library; psutil-based helpers are imported inside functions.
"""
import time
from datetime import datetime

from network.netutil import jitter_ms
from utils.i18n import _, N_

# Verdict thresholds (after minus before)
LOSS_INCREASE_PCT = 2.0         # packet loss up by this many percentage points or more -> "vpn_loss"
LATENCY_MUCH_SLOWER_MS = 100.0  # latency up by this much or more -> "vpn_much_slower"
LATENCY_SLOWER_MS = 30.0        # latency up by this much or more -> "vpn_slower"

PING_TIMEOUT_S = 1.0
PING_INTERVAL_S = 0.2
DNS_ROUNDS = 2

VERDICTS = ("no_vpn_effect", "vpn_ok", "vpn_slower", "vpn_much_slower", "vpn_loss", "incomplete")

VERDICT_LABELS = {
    "no_vpn_effect": N_("No VPN effect seen"),
    "vpn_ok": N_("VPN works well"),
    "vpn_slower": N_("VPN is slower"),
    "vpn_much_slower": N_("VPN is much slower"),
    "vpn_loss": N_("VPN loses packets"),
    "incomplete": N_("Not enough data"),
}

VERDICT_EXPLANATIONS = {
    "no_vpn_effect": N_("Your public address and adapters did not change, so the VPN is probably not active, or it "
                        "only sends part of your traffic through the tunnel (split tunnelling). Connect the VPN and "
                        "measure again."),
    "vpn_ok": N_("The VPN adds little delay and no extra packet loss. Calls, games and browsing should feel the "
                 "same as without it."),
    "vpn_slower": N_("The VPN adds a noticeable delay. Browsing and video are fine, but games and calls may feel "
                     "less responsive. A VPN server closer to you can help."),
    "vpn_much_slower": N_("The VPN adds a large delay. Pages open slowly, calls lag and online games are hard to "
                          "play. Try a closer VPN server or another protocol."),
    "vpn_loss": N_("The VPN loses packets that the plain connection did not. Calls and games stutter or drop, and "
                   "downloads slow down. Try another VPN server or protocol, or a wired connection."),
    "incomplete": N_("A measurement is missing key values (public address, latency or packet loss), so the two "
                     "cannot be compared. Check the internet connection and measure again."),
}

# Progress step names reported by measure(); the GUI shows them through _()
STEP_ADDRESS = N_("Looking up the public address")
STEP_ADAPTERS = N_("Checking VPN adapters")
STEP_LATENCY = N_("Measuring latency")
STEP_DNS = N_("Measuring DNS speed")
STEPS = (STEP_ADDRESS, STEP_ADAPTERS, STEP_LATENCY, STEP_DNS)


def _is_cancelled(cancel):
    if cancel is None:
        return False
    try:
        return bool(cancel.is_set()) if hasattr(cancel, "is_set") else bool(cancel())
    except Exception:  # noqa: BLE001
        return False


def _progress(progress, text):
    if progress:
        try:
            progress(text)
        except Exception:  # noqa: BLE001
            pass


def _round(value, digits=1):
    return None if value is None else round(value, digits)


def active_vpn_adapters():
    """Names of VPN or virtual adapters that are up and hold a real IPv4 address (same detection as the health scan)."""
    import socket

    import psutil

    from network import health
    from utils import winnet

    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    descriptions = {}
    if health.PLATFORM == "windows":
        try:
            descriptions = {a["name"]: a["description"] for a in winnet.adapter_addresses() or []}
        except (OSError, ValueError):
            pass
    found = []
    for name, stat in stats.items():
        if not (health.VPN_NAME_RE.match(name) or health.VPN_DESC_RE.search(descriptions.get(name, ""))):
            continue
        has_ip = any(a.family == socket.AF_INET and not a.address.startswith("169.254.")
                     for a in addrs.get(name, []))
        if stat.isup and has_ip:
            found.append(name)
    return found


def _measure_latency(pings, cancel):
    from network import ping, targets

    host = targets.get("internet_ping_host")
    times = []
    sent = 0
    for index in range(max(1, int(pings))):
        if _is_cancelled(cancel):
            break
        sent += 1
        reply = ping.ping_reply(host, PING_TIMEOUT_S)
        if reply and reply[0] is not None:
            times.append(float(reply[0]))
        if index < pings - 1 and PING_INTERVAL_S > 0:
            time.sleep(PING_INTERVAL_S)
    received = len(times)
    return {"target": host, "sent": sent, "received": received,
            "loss_pct": _round(100.0 * (sent - received) / sent) if sent else None,
            "avg_ms": _round(sum(times) / received) if received else None,
            "min_ms": _round(min(times)) if received else None,
            "max_ms": _round(max(times)) if received else None,
            "jitter_ms": _round(jitter_ms(times))}


def _measure_dns(cancel):
    from network import dns_compare

    system = [row for row in dns_compare.default_servers() if row.get("system")]
    if not system:
        return None, _("No system DNS server was found.")
    rows = dns_compare.compare(servers=system, rounds=DNS_ROUNDS, cancel=cancel)
    best = next((r for r in rows if r.get("ok") and r.get("median_ms") is not None), None)
    if best is None:
        return None, _("No system DNS server answered.")
    return {"server": best["server"], "median_ms": _round(best["median_ms"])}, None


def measure(label, progress=None, cancel=None, pings=10):
    """Take one snapshot. Never raises; problems are listed in "errors" and the value stays None."""
    snapshot = {"label": label, "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "public_ip": None, "provider": None, "vpn_adapters": [],
                "latency": {"target": None, "sent": 0, "received": 0, "loss_pct": None, "avg_ms": None,
                            "min_ms": None, "max_ms": None, "jitter_ms": None},
                "dns": None, "errors": []}
    errors = snapshot["errors"]

    def stopped():
        if _is_cancelled(cancel):
            if _("Cancelled.") not in errors:
                errors.append(_("Cancelled."))
            return True
        return False

    try:
        if stopped():
            return snapshot

        _progress(progress, STEP_ADDRESS)
        try:
            from network import internet_address
            found = internet_address.lookup(trace=False, cancel=cancel)
            snapshot["public_ip"] = found.get("public_ip")
            asn = found.get("asn")
            if asn:
                snapshot["provider"] = f"AS{asn.get('asn', '')} {asn.get('owner', '')}".strip()
            if not snapshot["public_ip"]:
                errors.append(_("Public address: not found."))
        except Exception as e:  # noqa: BLE001
            errors.append(_("Public address: {error}").format(error=e))
        if stopped():
            return snapshot

        _progress(progress, STEP_ADAPTERS)
        try:
            snapshot["vpn_adapters"] = list(active_vpn_adapters())
        except Exception as e:  # noqa: BLE001
            errors.append(_("VPN adapters: {error}").format(error=e))
        if stopped():
            return snapshot

        _progress(progress, STEP_LATENCY)
        try:
            snapshot["latency"] = _measure_latency(pings, cancel)
            if snapshot["latency"]["sent"] and not snapshot["latency"]["received"]:
                errors.append(_("Latency: no ping reply from {target}.").format(target=snapshot['latency']['target']))
        except Exception as e:  # noqa: BLE001
            errors.append(_("Latency: {error}").format(error=e))
        if stopped():
            return snapshot

        _progress(progress, STEP_DNS)
        try:
            dns, problem = _measure_dns(cancel)
            snapshot["dns"] = dns
            if problem:
                errors.append(_("DNS: {error}").format(error=problem))
        except Exception as e:  # noqa: BLE001
            errors.append(_("DNS: {error}").format(error=e))
        stopped()
    except Exception as e:  # noqa: BLE001
        errors.append(_("Unexpected error: {error}").format(error=e))
    return snapshot


def _delta(before, after, *path):
    """after minus before for a nested value, or None when either side is missing."""
    values = []
    for snap in (before, after):
        value = snap
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        values.append(value)
    if values[0] is None or values[1] is None:
        return None
    return round(values[1] - values[0], 1)


def compare(before, after):
    """What the VPN changed. See the module constants for the thresholds and the order of the rules."""
    before = before if isinstance(before, dict) else {}
    after = after if isinstance(after, dict) else {}
    notes = []
    ip_before, ip_after = before.get("public_ip"), after.get("public_ip")
    ip_changed = None if not ip_before or not ip_after else ip_before != ip_after
    p_before, p_after = before.get("provider"), after.get("provider")
    provider_changed = None if not p_before or not p_after else p_before != p_after
    before_adapters = set(before.get("vpn_adapters") or [])
    new_adapters = sorted(set(after.get("vpn_adapters") or []) - before_adapters)
    vpn_detected = bool(new_adapters) or ip_changed is True

    latency_delta = _delta(before, after, "latency", "avg_ms")
    loss_delta = _delta(before, after, "latency", "loss_pct")
    jitter_delta = _delta(before, after, "latency", "jitter_ms")
    dns_delta = _delta(before, after, "dns", "median_ms")

    if before_adapters:
        notes.append(_("A VPN adapter was already active during the first measurement. Disconnect the VPN "
                       "before measuring without it."))
    if ip_changed is None:
        notes.append(_("The public address is missing from one measurement, so a change cannot be shown."))

    if not before or not after or loss_delta is None:
        verdict = "incomplete"
    elif ip_changed is None and not new_adapters:
        verdict = "incomplete"
    elif not vpn_detected:
        verdict = "no_vpn_effect"
    elif loss_delta >= LOSS_INCREASE_PCT:
        verdict = "vpn_loss"
    elif latency_delta is None:
        verdict = "incomplete"
        notes.append(_("No ping reply was measured on one side, so the delay cannot be compared."))
    elif latency_delta >= LATENCY_MUCH_SLOWER_MS:
        verdict = "vpn_much_slower"
    elif latency_delta >= LATENCY_SLOWER_MS:
        verdict = "vpn_slower"
    else:
        verdict = "vpn_ok"
    if verdict == "incomplete" and (not before or not after):
        notes.append(_("Both measurements are needed."))
    if dns_delta is None and verdict not in ("incomplete", "no_vpn_effect"):
        notes.append(_("DNS speed could not be compared."))
    if provider_changed and verdict != "incomplete":
        notes.append(_("The internet provider seen from outside changed, which is expected with a VPN."))
    return {"ip_changed": ip_changed, "provider_changed": provider_changed, "vpn_detected": vpn_detected,
            "latency_delta_ms": latency_delta, "loss_delta_pct": loss_delta, "jitter_delta_ms": jitter_delta,
            "dns_delta_ms": dns_delta, "verdict": verdict, "notes": notes}


def signed(value, unit):
    """'+12 ms' style text; None gives a dash."""
    if value is None:
        return "-"
    text = f"{value:+.1f}".rstrip("0").rstrip(".") if value != int(value) else f"{int(value):+d}"
    return f"{text} {unit}"


def _ms(value):
    return "-" if value is None else f"{value:.1f} ms"


def _snapshot_lines(snap):
    lat = snap.get("latency") or {}
    dns = snap.get("dns") or {}
    loss = lat.get("loss_pct")
    return [_("  Time: {value}").format(value=snap.get('time') or '-'),
            _("  Public IP: {value}").format(value=snap.get('public_ip') or _("unknown")),
            _("  Provider: {value}").format(value=snap.get('provider') or _("unknown")),
            _("  VPN adapters: {value}").format(value=', '.join(snap.get('vpn_adapters') or []) or _("none")),
            _("  Latency: {avg} (min {min}, max {max})").format(
                avg=_ms(lat.get('avg_ms')), min=_ms(lat.get('min_ms')), max=_ms(lat.get('max_ms'))),
            _("  Packet loss: {value}").format(value='-' if loss is None else f'{loss:.1f} %'),
            _("  Jitter: {value}").format(value=_ms(lat.get('jitter_ms'))),
            _("  DNS: {value}").format(value=_ms(dns.get('median_ms')))
            + (f" ({dns['server']})" if dns.get("server") else "")]


def as_text(before, after, result=None):
    """Plain English multi-line summary for copy."""
    try:
        result = result or compare(before, after)
        lines = [_("VPN comparison"), ""]
        for title, snap in ((_("Without VPN"), before), (_("With VPN"), after)):
            lines.append(f"{title}:")
            lines.extend(_snapshot_lines(snap) if snap else [_("  not measured")])
            lines.append("")
        lines.append(_("Verdict: {verdict}").format(verdict=_(VERDICT_LABELS[result['verdict']])))
        lines.append(_(VERDICT_EXPLANATIONS[result["verdict"]]))
        lines.append(_("Latency change: {value}").format(value=signed(result['latency_delta_ms'], 'ms')))
        lines.append(_("Packet loss change: {value}").format(
            value=signed(result['loss_delta_pct'], _("percentage points"))))
        lines.append(_("Jitter change: {value}").format(value=signed(result['jitter_delta_ms'], 'ms')))
        lines.append(_("DNS change: {value}").format(value=signed(result['dns_delta_ms'], 'ms')))
        lines.append(_("Public address changed: {value}").format(value=_yes_no(result['ip_changed'])))
        lines.append(_("Provider changed: {value}").format(value=_yes_no(result['provider_changed'])))
        for note in result["notes"]:
            lines.append(_("Note: {note}").format(note=note))
        for snap in (before, after):
            for error in (snap or {}).get("errors") or []:
                lines.append(_("Note ({label}): {note}").format(label=snap.get('label'), note=error))
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        return _("VPN comparison: summary unavailable ({error})").format(error=e)


def _yes_no(value):
    return _("unknown") if value is None else (_("yes") if value else _("no"))
