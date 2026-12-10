"""Small pure-standard-library helpers shared by the network modules."""
import ipaddress

CGNAT = ipaddress.ip_network("100.64.0.0/10")


def jitter_ms(samples):
    """Mean absolute difference of consecutive samples (simplified RFC 3550 jitter, no smoothing).

    Returns None for fewer than two samples. The result is not rounded; callers round as they need.
    """
    samples = list(samples)
    if len(samples) < 2:
        return None
    return sum(abs(a - b) for a, b in zip(samples, samples[1:])) / (len(samples) - 1)


def is_private_address(address, extended=True, coerce_str=False):
    """True when address is a private-network address; False for public or invalid input.

    extended=True (game-server rule): also carrier-grade NAT 100.64.0.0/10, loopback and link-local.
    extended=False (office rule): only what ipaddress reports as is_private.
    coerce_str=True converts the input with str() first (so None gives False through ValueError);
    False passes it to ipaddress as is and treats TypeError as invalid input too.
    """
    try:
        parsed = ipaddress.ip_address(str(address) if coerce_str else address)
    except (ValueError, TypeError):
        return False
    if not extended:
        return parsed.is_private
    if parsed.version == 4 and parsed in CGNAT:
        return True
    return parsed.is_private or parsed.is_loopback or parsed.is_link_local
