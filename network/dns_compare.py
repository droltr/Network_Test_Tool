"""DNS comparison: how fast do the system's DNS servers and three public resolvers answer?

What is sent: plain UDP DNS queries (port 53), one question each, for the listed test names
(the app's DNS test name, microsoft.com, cloudflare.com, wikipedia.org by default) to the
system's DNS servers and to the listed public resolvers (1.1.1.1 Cloudflare, 8.8.8.8 Google,
9.9.9.9 Quad9). Queries run one at a time. Nothing else is sent and nothing is stored.

Standard library only at import time; the system DNS server list is read lazily.
"""
import ipaddress
import random
import socket
import statistics
import struct
import time

from utils.i18n import _, N_

from . import targets

PUBLIC_RESOLVERS = (("1.1.1.1", "Cloudflare"), ("8.8.8.8", "Google"), ("9.9.9.9", "Quad9"))
_QTYPES = {"A": 1, "AAAA": 28}
MAX_NAMES = 8
MAX_ROUNDS = 10
_NOTE = N_("DNS speed affects how fast names resolve, not download speed.")


def default_names():
    """The default test names; the first one is read from the app settings at call time."""
    return (targets.get("dns_test_name"), "microsoft.com", "cloudflare.com", "wikipedia.org")


def _build_query(name, qtype="A"):
    """Return (query_id, packet) for one recursive question. Raises ValueError on a bad name/type."""
    code = _QTYPES.get(str(qtype).upper())
    if code is None:
        raise ValueError(_("unsupported query type {qtype}").format(qtype=qtype))
    labels = str(name).strip().rstrip(".").split(".")
    question = b""
    for label in labels:
        raw = label.encode("idna") if not label.isascii() else label.encode("ascii")
        if not raw or len(raw) > 63:
            raise ValueError(_("invalid DNS name"))
        question += bytes([len(raw)]) + raw
    if len(question) + 1 > 255:
        raise ValueError(_("DNS name too long"))
    query_id = random.randint(0, 0xFFFF)
    header = struct.pack("!HHHHHH", query_id, 0x0100, 1, 0, 0, 0)
    return query_id, header + question + b"\0" + struct.pack("!HH", code, 1)


def _same_host(addr, expected):
    try:
        got = ipaddress.ip_address(str(addr).split("%")[0])
        want = ipaddress.ip_address(str(expected).split("%")[0])
        return got == want
    except ValueError:
        return addr == expected


def _result(ok, ms=None, rcode=None, error=None):
    return {"ok": ok, "ms": ms, "rcode": rcode, "error": error}


def timed_query(server, name, timeout=2.0, qtype="A"):
    """Send one UDP DNS query and time the reply. Never raises."""
    try:
        query_id, packet = _build_query(name, qtype)
    except (ValueError, UnicodeError) as exc:
        return _result(False, error=str(exc) or _("invalid DNS name"))
    try:
        family, _t, _p, _n, sockaddr = socket.getaddrinfo(
            server, 53, type=socket.SOCK_DGRAM, flags=socket.AI_NUMERICHOST)[0]
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            start = time.perf_counter()
            deadline = start + timeout
            sock.settimeout(max(timeout, 0.001))
            sock.sendto(packet, sockaddr)
            while True:
                remaining = deadline - time.perf_counter()
                if remaining <= 0:
                    return _result(False, error=_("timeout"))
                sock.settimeout(remaining)
                data, addr = sock.recvfrom(4096)
                if not _same_host(addr[0], sockaddr[0]):
                    continue
                if len(data) < 12 or struct.unpack("!H", data[:2])[0] != query_id:
                    continue
                elapsed = (time.perf_counter() - start) * 1000
                rcode = struct.unpack("!H", data[2:4])[0] & 0x0F
                if rcode in (0, 3):
                    return _result(True, elapsed, rcode)
                return _result(False, None, rcode, _("DNS error code {code}").format(code=rcode))
    except socket.timeout:
        return _result(False, error=_("timeout"))
    except (OSError, ValueError, UnicodeError) as exc:
        return _result(False, error=(str(exc) or exc.__class__.__name__)[:80])


def default_servers():
    """System DNS servers first, then the public resolvers, without duplicates."""
    system = []
    try:
        from .detector import NetworkDetector
        for ip in NetworkDetector().get_dns_servers() or []:
            ip = str(ip).strip()
            try:
                ipaddress.ip_address(ip.split("%")[0])
            except ValueError:
                continue
            if ip not in system:
                system.append(ip)
    except Exception:   # detection is best effort; fall back to public resolvers only
        system = []
    public = dict(PUBLIC_RESOLVERS)
    rows = []
    for ip in system:
        label = _("System DNS ({provider})").format(provider=public[ip]) if ip in public else _("System DNS")
        rows.append({"server": ip, "label": label, "system": True})
    for ip, name in PUBLIC_RESOLVERS:
        if ip not in system:
            rows.append({"server": ip, "label": name, "system": False})
    return rows


def _cancelled(cancel):
    if cancel is None:
        return False
    try:
        return bool(cancel.is_set()) if hasattr(cancel, "is_set") else bool(cancel())
    except Exception:
        return False


def _row(info, results):
    oks = [r["ms"] for r in results if r["ok"] and r["ms"] is not None]
    errors = [r["error"] for r in results if not r["ok"] and r.get("error")]
    row = {"server": info["server"], "label": info["label"], "system": bool(info["system"]),
           "sent": len(results), "ok": len(oks), "failed": len(results) - len(oks),
           "median_ms": None, "avg_ms": None, "min_ms": None, "max_ms": None,
           "error": errors[-1] if errors else None}
    if oks:
        row.update(median_ms=statistics.median(oks), avg_ms=sum(oks) / len(oks),
                   min_ms=min(oks), max_ms=max(oks))
    return row


def compare(servers=None, names=None, rounds=3, timeout=2.0, progress=None, cancel=None):
    """Time every server against every name; return rows sorted by median (answering servers first)."""
    infos = list(servers) if servers is not None else default_servers()
    names = list(names) if names is not None else list(default_names())
    names = [n for n in names if n][:MAX_NAMES]
    rounds = max(1, min(MAX_ROUNDS, int(rounds)))
    results = [[] for _ in infos]
    total = len(infos) * len(names) * rounds
    done = 0
    stopped = False
    if names:
        for info in infos:                       # warm-up: sent, not counted
            if _cancelled(cancel):
                stopped = True
                break
            timed_query(info["server"], names[0], timeout)
    for _ in range(0 if stopped else rounds):
        for name in names:
            for idx, info in enumerate(infos):
                if _cancelled(cancel):
                    stopped = True
                    break
                results[idx].append(timed_query(info["server"], name, timeout))
                done += 1
                if progress:
                    progress(done, total)
            if stopped:
                break
        if stopped:
            break
    rows = [_row(info, res) for info, res in zip(infos, results)]
    rows.sort(key=lambda r: (r["median_ms"] is None, r["median_ms"] if r["median_ms"] is not None else 0))
    return rows


def recommendation(rows):
    """Plain-English advice: keep the system DNS, switch to a public resolver, or no data."""
    answering = [r for r in rows if r["ok"] and r["median_ms"] is not None]
    if not answering:
        return {"kind": "no_data", "server": None,
                "text": _("No DNS server answered, so there is nothing to compare.") + " " + _(_NOTE)}
    answering.sort(key=lambda r: r["median_ms"])
    fastest = answering[0]
    system = [r for r in answering if r["system"]]
    if not system:
        pub = next((r for r in answering if not r["system"]), fastest)
        had_system = any(r["system"] for r in rows)
        why = _("The system DNS did not answer") if had_system else _("No system DNS server was found")
        return {"kind": "switch", "server": pub,
                "text": _("{reason}; {provider} ({server}) answered in a median of {ms} ms. {note}").format(
                    reason=why, provider=pub['label'], server=pub['server'], ms=f"{pub['median_ms']:.0f}",
                    note=_(_NOTE))}
    best_sys = system[0]
    s_ms, f_ms = best_sys["median_ms"], fastest["median_ms"]
    if s_ms - f_ms <= 10 or s_ms <= f_ms * 1.2:
        return {"kind": "keep", "server": best_sys,
                "text": _("The system DNS ({server}, median {system_ms} ms) is close to the fastest "
                          "({fastest_ms} ms), so there is no clear gain from changing it. {note}").format(
                    server=best_sys['server'], system_ms=f"{s_ms:.0f}", fastest_ms=f"{f_ms:.0f}", note=_(_NOTE))}
    pub = next(r for r in answering if not r["system"])
    return {"kind": "switch", "server": pub,
            "text": _("{provider} ({server}) answered in a median of {ms} ms, while the system DNS "
                      "({system_server}) took {system_ms} ms. {note}").format(
                provider=pub['label'], server=pub['server'], ms=f"{pub['median_ms']:.0f}",
                system_server=best_sys['server'], system_ms=f"{s_ms:.0f}", note=_(_NOTE))}


def as_text(rows):
    """Plain-text table of the comparison."""
    def fmt(v):
        return "-" if v is None else f"{v:.0f}"
    lines = [_("DNS comparison (milliseconds)"),
             f"{_('Server'):<40} {_('Median'):>7} {_('Avg'):>7} {_('Min'):>7} {_('Max'):>7}  {_('OK/Sent')}"]
    for r in rows:
        name = f"{r['label']} {r['server']}"
        line = (f"{name:<40} {fmt(r['median_ms']):>7} {fmt(r['avg_ms']):>7} {fmt(r['min_ms']):>7} "
                f"{fmt(r['max_ms']):>7}  {r['ok']}/{r['sent']}")
        if r.get("error") and not r["ok"]:
            line += f"  ({r['error']})"
        lines.append(line)
    lines.append(recommendation(rows)["text"])
    return "\n".join(lines)
