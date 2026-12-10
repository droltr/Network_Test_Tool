"""Manual update check: one HTTPS GET to the GitHub releases API, only when the user asks for it.

Nothing is downloaded or installed and no personal data is sent: the request carries only the
application name and version in the User-Agent. Standard library only (no Qt).
"""
import json
import logging
import re
import urllib.error
import urllib.request

from utils.i18n import _
from version import __version__

logger = logging.getLogger(__name__)

RELEASES_API = "https://api.github.com/repos/droltr/Network_Test_Tool/releases/latest"
RELEASES_PAGE = "https://github.com/droltr/Network_Test_Tool/releases/latest"
_RELEASE_URL_PREFIX = "https://github.com/droltr/Network_Test_Tool/"
MAX_BYTES = 1024 * 1024
_PAD = 6

_VERSION_RE = re.compile(r"^[vV]?(\d+(?:\.\d+)*)((?:[-+._]?[A-Za-z]|[-+])[0-9A-Za-z.\-+]*)?$")


def parse_version(text):
    """'v1.2.3' / '1.2' / '1.2.3-beta1' -> tuple of ints (zero padded, last item 1 for a release and
    0 for a pre-release, so '1.2.3-beta1' sorts below '1.2.3'). None when unparsable."""
    if not isinstance(text, str):
        return None
    match = _VERSION_RE.match(text.strip())
    if not match:
        return None
    numbers = [int(part) for part in match.group(1).split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    numbers += [0] * (_PAD - len(numbers))
    return tuple(numbers) + (0 if match.group(2) else 1,)


def is_newer(latest, current):
    a, b = parse_version(latest), parse_version(current)
    if a is None or b is None:
        return False
    return a > b


def _result(status, latest=None, url=RELEASES_PAGE, error=None):
    return {"status": status, "current": __version__, "latest": latest, "url": url, "error": error}


def check(timeout=6.0, opener=None):
    """Ask the releases API for the latest release. Never raises; see the module docstring."""
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(RELEASES_API, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"NetworkTestTool/{__version__}",
    })
    try:
        with opener(request, timeout=timeout) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            return _result("error", error=_("The answer was too large."))
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("tag_name"), str) or not data["tag_name"].strip():
            return _result("error", error=_("Unexpected answer from the server."))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return _result("error", error=_("No release was found (HTTP 404)."))
        if exc.code == 403:
            return _result("error", error=_("The server refused the request (HTTP 403, rate limit?)."))
        return _result("error", error=_("HTTP error {code}.").format(code=exc.code))
    except (ValueError, UnicodeDecodeError):
        return _result("error", error=_("Unexpected answer from the server."))
    except Exception as exc:  # noqa: BLE001  (timeouts, DNS, TLS, proxy: all become one short message)
        logger.info("Update check failed: %s", exc)
        reason = getattr(exc, "reason", None) or exc
        return _result("error", error=(str(reason) or exc.__class__.__name__)[:200])

    latest = data["tag_name"].strip()
    page = data.get("html_url")
    url = page if isinstance(page, str) and page.startswith(_RELEASE_URL_PREFIX) else RELEASES_PAGE
    latest_v, current_v = parse_version(latest), parse_version(__version__)
    if latest_v is None or current_v is None:
        return _result("error", latest=latest, error=_("Could not read the version number."))
    if latest_v > current_v:
        status = "update"
    elif latest_v == current_v:
        status = "current"
    else:
        status = "ahead"
    return _result(status, latest=latest, url=url)
