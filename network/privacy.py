"""Shared pieces of the two privacy maskers (ai_handoff.redact and report_html.mask_private)."""
import getpass
import ipaddress
import os
import re

MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
# Well-known public resolvers stay readable; they help the analysis and identify no one
KEEP_PUBLIC = {"8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "208.67.222.222", "208.67.220.220"}
_UNMASKED_MACS = ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff")


def mac_key(match):
    """Normalised MAC of a MAC_RE match, or None for the all-zero and broadcast addresses (kept as is)."""
    value = match.group(0).lower().replace("-", ":")
    return None if value in _UNMASKED_MACS else value


def is_maskable_ip(value):
    """True for a public (global) address that is not a kept well-known resolver; False for private,
    reserved or invalid text."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return address.is_global and value not in KEEP_PUBLIC


def hostname_regex(hostname):
    """Case-insensitive pattern for the computer name that does not match inside longer words or
    names (neither side may be a word character or '-'). None for an empty or one-character name."""
    if not hostname or len(hostname) <= 1:
        return None
    return re.compile(r"(?<![\w-])" + re.escape(hostname) + r"(?![\w-])", re.IGNORECASE)


# ------------------------------------------------------------------ user folder and account name

GENERIC_ACCOUNT_NAMES = {"user", "users", "admin", "administrator", "root", "home", "default", "public", "guest",
                         "shared"}
# Profile folders of any account: X:\Users\<name>, X:/Users/<name>, /Users/<name>, /home/<name>; the
# separator may be JSON-escaped (\\). Group 1 is the text kept, group 2 the account name.
_PROFILE_RE = re.compile(r"((?:(?<![\w])[A-Za-z]:|(?<![\w.-]))(?:\\\\|\\|/)(?:Users|home)(?:\\\\|\\|/))"
                         r"([^\\/\s\"'<>|:*?]+)", re.IGNORECASE)
_PROFILE_KEEP = {"public", "default", "all users", "shared", "user", "users", "default user", "administrator"}


def _home_regex(home):
    """Pattern for a home folder written with either separator (or JSON-escaped), case-insensitive."""
    parts = [p for p in re.split(r"[\\/]+", home) if p]
    if not parts:
        return None
    sep = r"(?:\\\\|\\|/)"
    lead = sep if home.startswith(("/", "\\")) else ""
    body = sep.join(re.escape(p) for p in parts)
    return re.compile((r"(?<![\w.~-])" if lead else "") + lead + body + r"(?![\w-])", re.IGNORECASE)


def account_name_regex(name):
    """Word-bounded pattern for the account name, or None for names under 3 characters and generic ones."""
    if not name or len(name) < 3 or name.lower() in GENERIC_ACCOUNT_NAMES:
        return None
    return hostname_regex(name)


def mask_user_paths(text, home=None, username=None):
    """Hide the user's folder and account name in free text.

    The home directory (either separator, case-insensitive) becomes '~'; the account segment of any
    profile path (the Windows, Linux and macOS user folders, also JSON-escaped) becomes USER; the bare
    account name becomes USER. home and username default to the current user's; pass them in tests."""
    if not text:
        return text
    if home is None:
        home = os.path.expanduser("~")
    if username is None:
        try:
            username = getpass.getuser()
        except Exception:
            username = None
    if home and home not in ("~", "/", "\\") and len(home.strip("\\/")) > 1:
        pattern = _home_regex(home)
        if pattern is not None:
            text = pattern.sub("~", text)
    text = _PROFILE_RE.sub(
        lambda m: m.group(0) if m.group(2).lower() in _PROFILE_KEEP or m.group(2) in ("~", "USER")
        else m.group(1) + "USER", text)
    name_re = account_name_regex(username)
    if name_re is not None:
        text = name_re.sub("USER", text)
    return text
