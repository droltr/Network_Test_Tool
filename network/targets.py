"""Central place for the hosts and URLs the connectivity probes talk to.

Standard library only. Probes call ``get(name)`` at call time, so values set with
``set_overrides`` take effect immediately without restarting anything.
"""
import threading

INTERNET_PING_HOST = "8.8.8.8"
SECONDARY_PING_HOST = "1.1.1.1"
DNS_TEST_NAME = "google.com"
HTTP_TEST_URL = "http://www.google.com"
DNS_PROBE_ADDRESS = ("8.8.8.8", 53)

DEFAULTS = {
    "internet_ping_host": INTERNET_PING_HOST,
    "secondary_ping_host": SECONDARY_PING_HOST,
    "dns_test_name": DNS_TEST_NAME,
    "http_test_url": HTTP_TEST_URL,
    "dns_probe_address": DNS_PROBE_ADDRESS,
}

_lock = threading.Lock()
_overrides = {}


def get(name):
    """Return the current value for a lower-case key (override if set, else default)."""
    if name not in DEFAULTS:
        raise KeyError(name)
    with _lock:
        return _overrides.get(name, DEFAULTS[name])


def _clean(key, value):
    if key == "dns_probe_address":
        if (not isinstance(value, (tuple, list)) or len(value) != 2
                or not isinstance(value[0], str) or not value[0].strip()
                or isinstance(value[1], bool) or not isinstance(value[1], int)
                or not 0 < value[1] < 65536):
            raise ValueError("dns_probe_address must be a (host, port) pair")
        return (value[0].strip(), value[1])
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value.strip()


def set_overrides(mapping):
    """Validate and store overrides for known keys; an empty mapping restores the defaults.

    Raises ValueError for unknown keys or bad values; nothing is changed in that case.
    """
    cleaned = {}
    for key, value in dict(mapping).items():
        if key not in DEFAULTS:
            raise ValueError(f"unknown target: {key}")
        cleaned[key] = _clean(key, value)
    with _lock:
        _overrides.clear()
        _overrides.update(cleaned)


def reset():
    """Restore all defaults."""
    with _lock:
        _overrides.clear()
