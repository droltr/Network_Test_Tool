"""User-editable settings: stored in the "General" group of the shared QSettings store.

``read`` and ``write`` only touch the store; ``apply`` pushes the values into the running app
(probe targets and the local history).
"""
import logging

from gui import recent
from gui.app_settings import app_settings
from network import targets
from utils.i18n import _

SECTION = "General"
TARGET_KEYS = ("internet_ping_host", "secondary_ping_host", "dns_test_name", "http_test_url")
LANGUAGE_CHOICES = ("system", "en", "tr")
BOOL_KEYS = ("history_enabled", "close_to_tray", "notify_offline", "sidebar_visible")

DEFAULTS = {key: targets.DEFAULTS[key] for key in TARGET_KEYS}
DEFAULTS.update({
    "history_enabled": True,
    "close_to_tray": False,
    "notify_offline": True,
    "sidebar_visible": True,
    "language": "system",
})

MAX_HOST_LENGTH = 253
logger = logging.getLogger(__name__)


def _to_bool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "yes", "on"):
            return True
        if text in ("false", "0", "no", "off"):
            return False
    elif isinstance(value, int):
        return bool(value)
    return default


def read():
    """All settings as a dict with every key of DEFAULTS; missing or unusable values give the default."""
    store = app_settings(SECTION)
    values = {}
    for key, default in DEFAULTS.items():
        raw = store.value(key, None)
        if key in BOOL_KEYS:
            values[key] = _to_bool(raw, default)
        else:
            text = raw.strip() if isinstance(raw, str) else ""
            values[key] = text or default
    if values["language"] not in LANGUAGE_CHOICES:
        values["language"] = DEFAULTS["language"]
    return values


def _check_host(value):
    if not isinstance(value, str) or not value.strip():
        return _("Enter a host name or IP address.")
    value = value.strip()
    if any(ch.isspace() for ch in value):
        return _("Spaces are not allowed.")
    if len(value) > MAX_HOST_LENGTH:
        return _("At most {count} characters.").format(count=MAX_HOST_LENGTH)
    return None


def _check_url(value):
    if not isinstance(value, str) or not value.strip():
        return _("Enter a web address.")
    value = value.strip()
    if any(ch.isspace() for ch in value):
        return _("Spaces are not allowed.")
    for scheme in ("http://", "https://"):
        if value.lower().startswith(scheme):
            rest = value[len(scheme):]
            break
    else:
        return _("The address must start with http:// or https://.")
    host = rest.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].rsplit("@", 1)[-1]
    if not host or host.startswith(":"):
        return _("The address needs a host name.")
    return None


def validate(values):
    """Field key -> error message for every invalid target value; empty when all is fine."""
    errors = {}
    for key in TARGET_KEYS:
        if key not in values:
            continue
        message = _check_url(values[key]) if key == "http_test_url" else _check_host(values[key])
        if message:
            errors[key] = message
    if "language" in values and values["language"] not in LANGUAGE_CHOICES:
        errors["language"] = _("Choose System default, English or Turkish.")
    return errors


def write(values):
    """Store the known keys of `values`. Raises ValueError, writing nothing, when a value is invalid."""
    errors = validate(values)
    if errors:
        raise ValueError("; ".join(f"{key}: {message}" for key, message in errors.items()))
    store = app_settings(SECTION)
    for key in DEFAULTS:
        if key not in values:
            continue
        value = values[key]
        if key in BOOL_KEYS:
            store.setValue(key, bool(value))
        else:
            store.setValue(key, str(value).strip())
    store.sync()


def apply(values=None):
    """Put the settings into effect in this process and return the values used. Never raises."""
    try:
        if values is None:
            values = read()
        overrides = {key: str(values[key]).strip() for key in TARGET_KEYS
                     if key in values and str(values[key]).strip() != DEFAULTS[key]}
        try:
            targets.set_overrides(overrides)
        except ValueError:
            logger.warning("Invalid test targets, using the defaults", exc_info=True)
            targets.reset()
        try:
            if values.get("history_enabled", DEFAULTS["history_enabled"]):
                recent.enable_history()
            else:
                recent.disable_history()
        except Exception:
            logger.warning("Could not change the history state", exc_info=True)
    except Exception:
        logger.warning("Could not apply the settings", exc_info=True)
        return values if isinstance(values, dict) else dict(DEFAULTS)
    return values


def reset():
    """Remove the stored values (back to the defaults) and return read()."""
    store = app_settings(SECTION)
    for key in DEFAULTS:
        store.remove(key)
    store.sync()
    return read()
