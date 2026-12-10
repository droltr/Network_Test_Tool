"""Headless command-line mode (`ntt check | ping | ports | health | support-bundle`) built on the existing backend.

No PySide6 import here, directly or through the network modules it uses.

Exit codes:
  0   ok (check: no issues, ping: at least one reply, ports: scan ran, health: all ok/info)
  1   warnings (check: warning issues, ping: no reply, health: at least one warn)
  2   critical (check: critical issues, health: at least one fail)
  64  usage error (message on stderr)
  70  unexpected error, including a support bundle that cannot be written (message on stderr; with --json also an "error" field in the document)
  130 interrupted with Ctrl+C
"""
import argparse
import json
import os
import sys

from version import __display_version__

PROG = "ntt"
EXIT_OK, EXIT_WARNING, EXIT_CRITICAL = 0, 1, 2
EXIT_USAGE, EXIT_SOFTWARE, EXIT_INTERRUPTED = 64, 70, 130
MAX_PORTS = 10000
DEFAULT_PORT_PRESET = "Common"

COMMANDS = ("check", "ping", "ports", "health", "support-bundle")
# Options that only the command line understands: any of them on the line routes main.py here
CLI_OPTIONS = ("-h", "--help", "--version", "--json", "--mask", "--quiet")


def wants_cli(args):
    """True when main.py should run the command line instead of opening the window.

    args is sys.argv[1:]. The command line runs when any argument is a command or a command-line
    option (so `--json check` and `--help` work), and for any other `--option` so that a typo gets
    the usage error (exit 64) instead of a window. No arguments, Qt's own single-dash options
    (`-platform offscreen`) and bare values open the window.
    """
    if any(a in COMMANDS or a in CLI_OPTIONS for a in args):
        return True
    return any(a.startswith("--") for a in args)


class UsageError(Exception):
    """Bad command-line input; reported on stderr with exit code 64."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse would exit with 2, which collides with "critical"
        raise UsageError(message)


# ------------------------------------------------------------------ port specification

def parse_port_spec(spec):
    """'22,80,443', '1-1024' or a mix ('22,80,8000-8100') -> sorted list of unique ports.

    A preset name from PortScanner.get_common_ports() (for example 'common' or 'web') also works.
    Raises UsageError for bad syntax, ports outside 1..65535, reversed ranges or more than MAX_PORTS ports.
    """
    from network.scanner import PortScanner
    text = str(spec).strip()
    if not text:
        raise UsageError("empty port list")
    for name, ports in PortScanner.get_common_ports().items():
        if name.lower() == text.lower():
            return list(ports)

    def number(part):
        part = part.strip()
        if not part.isdigit():
            raise UsageError("invalid port %r (use numbers such as 22,80,443 or ranges such as 1-1024)" % part)
        value = int(part)
        if not 1 <= value <= 65535:
            raise UsageError("port %d is outside 1-65535" % value)
        return value

    found = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            raise UsageError("empty entry in port list %r" % text)
        if "-" in part:
            pieces = part.split("-")
            if len(pieces) != 2:
                raise UsageError("invalid port range %r" % part)
            low, high = number(pieces[0]), number(pieces[1])
            if low > high:
                raise UsageError("port range %r is reversed" % part)
            if high - low + 1 > MAX_PORTS:
                raise UsageError("too many ports (maximum %d)" % MAX_PORTS)
            found.update(range(low, high + 1))
        else:
            found.add(number(part))
        if len(found) > MAX_PORTS:
            raise UsageError("too many ports (maximum %d)" % MAX_PORTS)
    return sorted(found)


def _positive_int(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("%r is not a whole number" % text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def _positive_float(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("%r is not a number" % text)
    if not value > 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return value


# ------------------------------------------------------------------ parser

def _add_globals(parser, suppress):
    """Global options; the subcommand copies use SUPPRESS so they never overwrite a value given before it."""
    default = argparse.SUPPRESS if suppress else False
    parser.add_argument("--json", action="store_true", default=default,
                        help="print one JSON document instead of text")
    parser.add_argument("--mask", action="store_true", default=default,
                        help="hide MAC addresses, public IPs and the computer name")
    parser.add_argument("--quiet", action="store_true", default=default,
                        help="print nothing, only set the exit code")


def build_parser():
    parser = _Parser(prog=PROG, description="Network Test Tool command line mode.",
                     epilog="Exit codes: 0 ok, 1 warnings, 2 critical, 64 usage error, 70 unexpected error, "
                            "130 interrupted.")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    _add_globals(parser, suppress=False)
    sub = parser.add_subparsers(dest="command", parser_class=_Parser, metavar="{check,ping,ports,health,support-bundle}")

    p = sub.add_parser("check", help="network summary and detected issues (exit 0 ok, 1 warnings, 2 critical)")
    _add_globals(p, True)

    p = sub.add_parser("ping", help="ping a host (exit 0 when at least one reply arrives, else 1)")
    p.add_argument("host")
    p.add_argument("-c", "--count", type=_positive_int, default=4, help="number of echo requests (default 4)")
    p.add_argument("--timeout", type=_positive_float, default=3.0, help="seconds to wait per reply (default 3)")
    _add_globals(p, True)

    p = sub.add_parser("ports", help="TCP port scan (exit 0 whenever the scan ran)")
    p.add_argument("host")
    p.add_argument("--ports", default=DEFAULT_PORT_PRESET, metavar="SPEC",
                   help="22,80,443 or 1-1024 or a mix such as 22,80,8000-8100, or a preset name "
                        "(default: %s)" % DEFAULT_PORT_PRESET)
    p.add_argument("--timeout", type=_positive_float, default=1.0, help="seconds per port (default 1)")
    _add_globals(p, True)

    p = sub.add_parser("health", help="network health scan (exit 0 ok/info, 1 warn, 2 fail)")
    _add_globals(p, True)

    p = sub.add_parser("support-bundle", help="write a zip with logs, history and system facts to send to a helper "
                                              "(exit 0 when written)")
    p.add_argument("--out", metavar="PATH", help="zip file to write (default: ntt-support-DATE-TIME.zip here)")
    p.add_argument("--no-mask", action="store_true", help="keep MAC addresses, public IPs and the computer name")
    _add_globals(p, True)
    return parser


# ------------------------------------------------------------------ commands
# Each returns (result dict, exit code, text lines).

def _line(*parts):
    return " ".join(str(p) for p in parts if p not in (None, ""))


def cmd_check(args):
    from network.detector import NetworkDetector
    detector = NetworkDetector()
    info = detector.get_network_info()
    if not isinstance(info, dict) or info.get("error"):
        raise RuntimeError("could not read the network configuration: %s" % (info or {}).get("error", "unknown"))
    issues = detector.detect_network_issues(info)
    path = detector.probe_connection_path(info)
    status = issues.get("status", "ok")
    code = {"ok": EXIT_OK, "warning": EXIT_WARNING, "critical": EXIT_CRITICAL}.get(status, EXIT_WARNING)
    result = {"status": status, "info": info, "issues": issues.get("issues", []), "path": path}
    return result, code, _check_text


def _check_text(result):
    info = result["info"]
    lines = ["Network check", "Computer: %s" % info.get("hostname", "N/A"),
             "Gateway: %s" % (", ".join(info.get("gateway") or []) or "none"),
             "DNS: %s" % (", ".join(info.get("dns") or []) or "none"), "Interfaces:"]
    for i in info.get("interfaces") or []:
        lines.append("  " + _line(i.get("name"), i.get("status"), i.get("ipv4"), i.get("mac")))
    lines.append("Connections:")
    for c in info.get("connections") or []:
        lines.append("  %s: %s" % (c.get("description"), c.get("status")))
    lines.append("Path:")
    for n in result.get("path") or []:
        ms = n.get("ms")
        lines.append("  " + _line(n.get("name"), n.get("status"), n.get("detail"),
                                  "%.1f ms" % ms if isinstance(ms, (int, float)) else None))
    lines.append("Status: %s" % result["status"])
    for issue in result["issues"]:
        lines.append("  [%s] %s" % (issue.get("severity"), issue.get("message")))
        if issue.get("solution"):
            lines.append("      Fix: %s" % issue["solution"])
    return lines


def cmd_ping(args):
    from network.ping import PingTester
    data = PingTester().ping_host(args.host, count=args.count, timeout=args.timeout)
    if "error" in data and not data.get("unresolved"):
        raise RuntimeError(data["error"])
    stats = data.get("statistics", {})
    code = EXIT_OK if stats.get("received", 0) > 0 else EXIT_WARNING
    return data, code, _ping_text


def _ping_text(data):
    lines = ["Ping %s" % data["host"]]
    if data.get("unresolved"):
        return lines + ["  %s" % data["error"]]
    for r in data["responses"]:
        if r.get("time") is not None:
            lines.append("  %d: reply time=%.1f ms%s" % (r["sequence"], r["time"],
                                                          " ttl=%s" % r["ttl"] if r.get("ttl") else ""))
        else:
            lines.append("  %d: timeout" % r["sequence"])
    s = data["statistics"]
    lines.append("%d sent, %d received, %d lost (%.0f%% success)" %
                 (s["sent"], s["received"], s["lost"], s["success_rate"]))
    if s.get("times"):
        lines.append("min/avg/max = %.1f/%.1f/%.1f ms" % (s["min_time"], s["avg_time"], s["max_time"]))
    return lines


def cmd_ports(args):
    from network.scanner import PortScanner
    ports = parse_port_spec(args.ports)
    results = PortScanner().scan_ports(args.host, ports, timeout=args.timeout)
    result = {"host": args.host, "scanned": len(ports),
              "open": [r for r in results if r["status"] == "Open"],
              "closed": sum(1 for r in results if r["status"] == "Closed"),
              "errors": [r for r in results if r["status"] == "Error"]}
    return result, EXIT_OK, _ports_text


def _ports_text(result):
    lines = ["Port scan %s (%d ports)" % (result["host"], result["scanned"])]
    for r in result["open"]:
        lines.append("  %d open %s" % (r["port"], r.get("service") or ""))
    if not result["open"]:
        lines.append("  no open ports found")
    lines.append("%d open, %d closed or filtered, %d errors" %
                 (len(result["open"]), result["closed"], len(result["errors"])))
    for r in result["errors"][:5]:
        lines.append("  error on port %d: %s" % (r["port"], r.get("error")))
    return lines


# health statuses returned by network.health checks: ok, info, warn, fail
HEALTH_EXIT = {"ok": EXIT_OK, "info": EXIT_OK, "warn": EXIT_WARNING, "fail": EXIT_CRITICAL}


def cmd_health(args):
    from network import health
    results = health.run_scan()
    # An unknown status counts as a warning rather than being ignored
    code = max([HEALTH_EXIT.get(r.get("status"), EXIT_WARNING) for r in results] or [EXIT_OK])
    counts = {}
    for r in results:
        counts[r.get("status")] = counts.get(r.get("status"), 0) + 1
    return {"counts": counts, "checks": results}, code, _health_text


def _health_text(result):
    from network import health
    return health.scan_as_text(result["checks"]).splitlines()


def cmd_support_bundle(args):
    from network import support_bundle
    path = args.out or support_bundle.default_name()
    result = support_bundle.build_bundle(path, mask=not args.no_mask)  # OSError -> exit 70
    result["path"] = os.path.abspath(result["path"])
    return result, EXIT_OK, _bundle_text


def _bundle_text(result):
    return ["Support bundle written: %s" % result["path"],
            "Masking: %s" % ("on" if result["masked"] else "off"),
            "Files: %s" % ", ".join(result["files"])]


COMMAND_FUNCS = {"check": cmd_check, "ping": cmd_ping, "ports": cmd_ports, "health": cmd_health,
                 "support-bundle": cmd_support_bundle}


# ------------------------------------------------------------------ output

def _write(stream, text):
    """Write text plus a newline; characters the console cannot encode are replaced instead of raising."""
    if stream is None:
        return
    try:
        stream.write(text + "\n")
    except UnicodeEncodeError:
        enc = getattr(stream, "encoding", None) or "ascii"
        stream.write(text.encode(enc, "replace").decode(enc, "replace") + "\n")
    try:
        stream.flush()
    except Exception:
        pass


def _document(command, code, result=None, error=None):
    doc = {"tool": "network-test-tool", "version": __display_version__, "command": command, "exit_code": code}
    if error is not None:
        doc["error"] = error
    else:
        doc["result"] = result
    return json.dumps(doc, ensure_ascii=False, indent=2, default=str)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return _run(argv)
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED


def _run(argv):
    try:
        args = build_parser().parse_args(argv)
        if not args.version and not args.command:
            raise UsageError("a command is required: check, ping, ports, health or support-bundle")
    except UsageError as e:
        _write(sys.stderr, "%s: error: %s" % (PROG, e))
        return EXIT_USAGE
    except SystemExit as e:  # --help
        return e.code if isinstance(e.code, int) else EXIT_OK

    if args.version:
        if not args.quiet:
            if args.json:
                _write(sys.stdout, _document("version", EXIT_OK, {"version": __display_version__}))
            else:
                _write(sys.stdout, "%s %s" % (PROG, __display_version__))
        return EXIT_OK

    command = args.command
    try:
        result, code, text_func = COMMAND_FUNCS[command](args)
        if args.mask:
            from network.report_html import mask_private
            result = mask_private(result)
        if not args.quiet:
            if args.json:
                _write(sys.stdout, _document(command, code, result))
            else:
                for line in text_func(result):
                    _write(sys.stdout, line)
        return code
    except UsageError as e:
        _write(sys.stderr, "%s: error: %s" % (PROG, e))
        return EXIT_USAGE
    except KeyboardInterrupt:
        raise
    except Exception as e:
        message = "%s: %s" % (type(e).__name__, e) if not isinstance(e, RuntimeError) else str(e)
        _write(sys.stderr, "%s: error: %s" % (PROG, message))
        if args.json and not args.quiet:
            _write(sys.stdout, _document(command, EXIT_SOFTWARE, error=message))
        return EXIT_SOFTWARE


if __name__ == "__main__":
    sys.exit(main())
