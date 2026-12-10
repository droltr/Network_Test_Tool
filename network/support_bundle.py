"""Support bundle: one zip file with logs, history and basic facts that a user can send to a helper.

Everything is created locally and sent nowhere. No Qt and no psutil import at module level.
Only writing the zip itself can fail (OSError); every section is best effort.
"""
import json
import os
import platform
import socket
import sys
import tempfile
import zipfile
from datetime import datetime

LOG_TAIL_BYTES = 2 * 1024 * 1024
LOG_BACKUPS = 3


def default_name(now=None):
    now = now or datetime.now()
    return "ntt-support-%s.zip" % now.strftime("%Y%m%d-%H%M%S")


def _read_tail(path, limit=LOG_TAIL_BYTES):
    """Last `limit` bytes of a file as text (UTF-8, errors replaced)."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        truncated = size > limit
        if truncated:
            f.seek(size - limit)
        data = f.read(limit)
    text = data.decode("utf-8", errors="replace")
    if truncated:
        text = "[... truncated, only the last %d bytes are included ...]\n%s" % (limit, text)
    return text


def _safe_extra_name(name):
    if not isinstance(name, str) or not name.strip():
        return False
    norm = name.replace("\\", "/")
    if norm.startswith("/") or (len(norm) > 1 and norm[1] == ":"):
        return False
    return ".." not in norm.split("/")


def _home_to_tilde(text):
    home = os.path.expanduser("~")
    if home and home not in ("~", os.sep) and text:
        return text.replace(home, "~")
    return text


def _collect_history(limit):
    """(json text, entry count). Does not create the database when it does not exist."""
    from network import history
    path = history.default_path()
    if not os.path.exists(path):
        raise FileNotFoundError("no history database yet")
    entries = history.HistoryStore(path).query(limit=limit)
    return json.dumps(entries, ensure_ascii=False, indent=2, default=str), len(entries)


def build_bundle(path, mask=True, history_limit=200, extra=None):
    """Write the support zip to `path`. Returns {"path", "files", "masked"}. Raises OSError on write failure."""
    mask = bool(mask)
    notes = []
    items = []  # (archive name, text)

    if mask:
        from network.ai_handoff import redact
        host = None
        try:
            host = socket.gethostname()
        except Exception:
            pass

        def prep(text):
            return redact(text, hostname=host)
    else:
        def prep(text):
            return text

    # logs
    try:
        from utils import app_log, paths
        log = app_log.log_path()
        candidates = [log] + ["%s.%d" % (log, i) for i in range(1, LOG_BACKUPS + 1)]
        candidates.append(paths.log_file_path("crash_log.txt"))
    except Exception as e:
        candidates = []
        notes.append("logs: not available (%s)" % e)
    for src in candidates:
        if not os.path.isfile(src):
            continue
        try:
            items.append(("logs/" + os.path.basename(src), prep(_read_tail(src))))
        except Exception as e:
            notes.append("logs/%s: not available (%s)" % (os.path.basename(src), e))

    # history
    history_count = "not available"
    try:
        text, count = _collect_history(history_limit)
        history_count = count
        items.append(("history.json", prep(text)))
    except Exception as e:
        notes.append("history.json: not available (%s)" % e)

    # extra files
    for name, text in (extra or {}).items():
        if not _safe_extra_name(name):
            notes.append("extra %r: skipped (unsafe name)" % (name,))
            continue
        try:
            items.append((name.replace("\\", "/"), prep(str(text))))
        except Exception as e:
            notes.append("%s: not available (%s)" % (name, e))

    # summary
    try:
        from version import __display_version__ as version
    except Exception as e:
        version = "unknown (%s)" % e
    try:
        from utils import paths
        state = paths.state_dir()
        if mask:
            state = _home_to_tilde(state)
    except Exception as e:
        state = "not available (%s)" % e
    summary = ["Network Test Tool support bundle",
               "App version: %s" % version,
               "Created: %s" % datetime.now().astimezone().isoformat(timespec="seconds"),
               "OS: %s" % platform.platform(),
               "Python: %s" % platform.python_version(),
               "Frozen: %s" % bool(getattr(sys, "frozen", False)),
               "State directory: %s" % state,
               "History entries included: %s" % history_count,
               "Masking: %s" % ("on" if mask else "off")]
    summary.extend(notes)
    summary_text = "\n".join(summary) + "\n"
    names_in_zip = [n for n, _ in items]

    readme = [
        "Network Test Tool support bundle",
        "",
        "This zip file was created locally on this computer and was sent nowhere.",
        "Check it before you share it. Contents:",
        "  summary.txt   app version, system facts, time of creation",
        "  logs/         the application log and its backups, last 2 MB of each, and crash_log.txt if present",
        "  history.json  the newest saved test results",
        "  other files   extra information such as settings, when the app added it",
        "",
        "Masking was %s." % ("ON" if mask else "OFF; nothing was changed in the files"),
    ]
    if mask:
        readme.append("Masking covers MAC addresses, public IPv4 addresses and the computer name "
                      "(replaced by stable placeholders such as MAC_1, PUBLIC_IP_1, HOSTNAME) "
                      "and, in every file, your home folder path (~) and Windows account name (USER). "
                      "Other text (domain names, private addresses) is not changed.")
    readme_text = "\n".join(readme) + "\n"

    files = ["README.txt", "summary.txt"] + names_in_zip
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".ntt-bundle-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as raw:
            with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("README.txt", readme_text)
                z.writestr("summary.txt", prep(summary_text) if mask else summary_text)
                for name, text in items:
                    z.writestr(name, text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return {"path": path, "files": files, "masked": mask}
