"""Minimal gettext-style translation: English source text is the key, catalogs are .po files.

Stdlib only (no Qt). ``_()`` translates now, ``N_()`` only marks a text for the catalog (for module-level
constants; translate with ``_()`` where the text is shown). The language is chosen once at start-up
(or when the window is rebuilt) with ``set_language``; until then the language is English.
"""
import glob
import logging
import os
import re
import threading

from utils.paths import resource_path

logger = logging.getLogger(__name__)

LANGUAGES = [("en", "English"), ("tr", "Türkçe")]
DEFAULT = "en"

_lock = threading.Lock()
_language = DEFAULT
_table = {}          # msgid -> msgstr for the language in effect (empty for English)
_cache = {}          # code -> catalog dict


def available():
    return list(LANGUAGES)


def _unquote(text, source):
    text = text.strip()
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise ValueError("bad string: %s" % source)
    out = []
    body = text[1:-1]
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            i += 1
            nxt = body[i]
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\", "r": "\r"}.get(nxt, "\\" + nxt))
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def parse_po(text, name="<po>"):
    """Parse .po text into {msgid: msgstr}; fuzzy entries, empty msgstr and the header are skipped."""
    entries = {}
    msgid = msgstr = None
    field = None
    fuzzy = False
    pending_fuzzy = False

    def flush():
        nonlocal msgid, msgstr, field, fuzzy
        if msgid is not None and msgstr is not None and msgid and msgstr and not fuzzy:
            entries[msgid] = msgstr
        msgid = msgstr = field = None
        fuzzy = False

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            flush()
            pending_fuzzy = False
            continue
        if line.startswith("#"):
            if line.startswith("#,") and "fuzzy" in line:
                if msgid is not None:
                    flush()
                pending_fuzzy = True
            elif msgid is not None and msgstr is not None:
                flush()
            continue
        if line.startswith("msgid "):
            if msgid is not None:
                flush()
            fuzzy = pending_fuzzy
            pending_fuzzy = False
            msgid = _unquote(line[6:], "%s:%d" % (name, number))
            field = "id"
        elif line.startswith("msgstr "):
            msgstr = _unquote(line[7:], "%s:%d" % (name, number))
            field = "str"
        elif line.startswith('"'):
            piece = _unquote(line, "%s:%d" % (name, number))
            if field == "id":
                msgid += piece
            elif field == "str":
                msgstr += piece
            else:
                raise ValueError("stray string at %s:%d" % (name, number))
        else:
            raise ValueError("unexpected line at %s:%d" % (name, number))
    flush()
    return entries


def load_po(path):
    """Read one .po file (UTF-8) into a dict. Raises OSError or ValueError on a broken file."""
    with open(path, "r", encoding="utf-8") as handle:
        return parse_po(handle.read(), path)


def catalog(code):
    """The merged catalog of a language (all locale/<code>/*.po in sorted order); cached, never raises."""
    with _lock:
        if code in _cache:
            return _cache[code]
    merged = {}
    directory = resource_path("locale", code)
    if not os.path.isdir(directory):
        logger.warning("No translation catalog for %r in %s", code, directory)
    else:
        for path in sorted(glob.glob(os.path.join(directory, "*.po"))):
            try:
                merged.update(load_po(path))
            except (OSError, ValueError, UnicodeDecodeError) as exc:
                logger.warning("Could not read the translation file %s: %s", path, exc)
    with _lock:
        _cache[code] = merged
    return merged


def set_language(code):
    """Select the language ("en" or "tr"; anything else gives "en"). Returns the code in effect."""
    global _language, _table
    if code not in dict(LANGUAGES):
        code = DEFAULT
    table = {} if code == DEFAULT else catalog(code)
    with _lock:
        _language = code
        _table = table
    return code


def language():
    return _language


def _read_system_locale():
    """Best-effort name of the user's locale ("tr_TR", "tr-TR", ...); empty when unknown."""
    try:
        import sys
        if sys.platform.startswith("win"):
            import ctypes
            buffer = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buffer, 85):
                return buffer.value
        import locale
        name = locale.getlocale()[0]
        if name:
            return name
    except Exception:
        pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(var):
            return os.environ[var]
    return ""


def resolve(choice, system_locale=None):
    """Language code for a saved choice: "system", "en" or "tr"."""
    if choice in ("en", "tr"):
        return choice
    if system_locale is None:
        system_locale = _read_system_locale()
    text = str(system_locale).strip().lower()
    return "tr" if text.startswith(("tr", "turkish")) else "en"


def _(text):
    """Translate `text` into the current language; the source text when there is no entry."""
    try:
        return _table.get(text, text)
    except Exception:
        return text


def N_(text):
    """Mark `text` for translation without translating it now."""
    return text


# Technical words that keep their English casing rules inside Turkish text: "Wi-Fi" upper-cases to "WI-FI",
# not "Wİ-Fİ". Matched case-insensitively as whole words.
PROTECTED_TOKENS = ("Wi-Fi", "WiFi", "iPerf3", "iPerf", "IPv4", "IPv6", "Mbps", "Mbit", "ping", "jitter",
                    "traceroute", "tracert", "bufferbloat", "ipconfig", "nslookup", "Microsoft", "Windows",
                    "Linux", "macOS", "iOS", "Bluetooth", "Wireshark")
_PROTECTED_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % "|".join(
        re.escape(t) for t in sorted(PROTECTED_TOKENS, key=len, reverse=True)), re.IGNORECASE)


def _turkish_case(text, protected_fn, plain_fn, mapping):
    out = []
    last = 0
    for match in _PROTECTED_RE.finditer(text):
        out.append(plain_fn(text[last:match.start()].translate(mapping)))
        out.append(protected_fn(match.group(0)))
        last = match.end()
    out.append(plain_fn(text[last:].translate(mapping)))
    return "".join(out)


_TR_UPPER_MAP = str.maketrans({"i": "İ", "ı": "I"})
_TR_LOWER_MAP = str.maketrans({"I": "ı", "İ": "i"})


def upper(text):
    """Upper-case UI text for the current language. Turkish maps i to İ and ı to I (Python, Qt style sheets
    and QFont capitalization would give I for both); technical tokens such as Wi-Fi or iPerf3 use plain
    English casing. Qt-free, so the result does not depend on the Qt locale."""
    text = str(text)
    if _language != "tr":
        return text.upper()
    return _turkish_case(text, str.upper, str.upper, _TR_UPPER_MAP)


def lower(text):
    """Lower-case UI text for the current language (Turkish: I to ı, İ to i)."""
    text = str(text)
    if _language != "tr":
        return text.lower()
    return _turkish_case(text, str.lower, str.lower, _TR_LOWER_MAP)
