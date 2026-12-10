"""One settings store for the whole app: QSettings("NetworkTools", "NetworkTestTool") with one group per page."""
from PySide6.QtCore import QSettings

ORGANIZATION = "NetworkTools"
APPLICATION = "NetworkTestTool"

# Section name -> application name of the older per-page store that is migrated into it on first use.
LEGACY_STORES = {
    "AskAi": "AskAi",
    "Health": "Health",
    "Iperf": "Iperf",
    "Office": "Office",
    "PingTest": "PingTest",
    "PortScanner": "PortScanner",
}


def migrate_legacy(section, legacy_name=None):
    """Copy the old store's keys into `section` once; keys that already exist are kept. The old store is not touched."""
    legacy_name = legacy_name or LEGACY_STORES.get(section, section)
    store = QSettings(ORGANIZATION, APPLICATION)
    marker = f"migrated/{section}"
    if store.contains(marker):
        return
    old = QSettings(ORGANIZATION, legacy_name)
    for key in old.allKeys():
        target = f"{section}/{key}"
        if not store.contains(target):
            store.setValue(target, old.value(key))
    store.setValue(marker, True)
    store.sync()


def app_settings(section):
    """The shared store positioned in group `section` (keys read and written without the prefix)."""
    migrate_legacy(section)
    store = QSettings(ORGANIZATION, APPLICATION)
    store.beginGroup(section)
    return store
