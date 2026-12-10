"""Ready-made targets for the pages that ping, trace or scan a host.

The detected default gateway comes first, so the first test needs no typing. Standard library and the
existing detector only; no Qt.
"""
import ipaddress
import logging

from utils.i18n import N_

logger = logging.getLogger(__name__)

KIND_DIAGNOSE = "diagnose"
KIND_PORT = "port"

# Google and Claude are host names on purpose: they have no single fixed public address.
# The port scanner offers only the gateway and this PC: scanning the ports of third-party hosts
# (Google, Claude) is not something the app should suggest, so they are never listed for kind "port".
_FIXED = {
    KIND_DIAGNOSE: (
        {"key": "google_dns", "label": N_("Google DNS"), "host": "8.8.8.8"},
        {"key": "google", "label": N_("Google"), "host": "google.com"},
        {"key": "claude", "label": N_("Claude"), "host": "claude.ai"},
    ),
    KIND_PORT: (
        {"key": "this_pc", "label": N_("This PC"), "host": "127.0.0.1"},
    ),
}


def _address(value):
    """Return the ipaddress object for a usable gateway text, else None."""
    try:
        address = ipaddress.ip_address(str(value).strip())
    except ValueError:
        return None
    if address.is_unspecified:
        return None
    return address


def clean_gateways(values):
    """Valid, de-duplicated gateway addresses as text, IPv4 first, order otherwise kept."""
    seen, v4, v6 = set(), [], []
    for value in values or []:
        address = _address(value)
        if address is None or str(address) in seen:
            continue
        seen.add(str(address))
        (v4 if address.version == 4 else v6).append(str(address))
    return v4 + v6


def detect_gateways():
    """Default gateways found by the existing detector; [] on any error. Reads the routing table
    (no external command), so it is quick."""
    try:
        from network.detector import NetworkDetector
        return clean_gateways(NetworkDetector().get_default_gateway())
    except Exception:
        logger.exception("Default gateway detection failed")
        return []


def quick_targets(kind, gateways=None):
    """Ordered list of {"key", "label", "host"} for kind "diagnose" or "port".

    gateways is the list of detected gateway addresses (None or empty: no gateway entry)."""
    if kind not in _FIXED:
        raise ValueError(f"unknown kind: {kind}")
    result = []
    for index, host in enumerate(clean_gateways(gateways)):
        result.append({"key": "gateway" if index == 0 else f"gateway_{index + 1}",
                       "label": N_("Gateway"), "host": host})
    result.extend(dict(item) for item in _FIXED[kind])
    return result
