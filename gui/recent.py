"""Recent test results, persisted with QSettings so the Dashboard can list them."""
import json
import logging
import os
import uuid
from datetime import datetime

from PySide6.QtCore import QObject, QSettings, Signal

from network.history import HistoryStore

MAX_ENTRIES = 30

# The durable history is opt-in per process: the application calls enable_history() at startup.
# Until then (unit tests, tools that only use RecentStore) nothing is written to disk.
# NTT_HISTORY_DB overrides the file location, e.g. for tests that run the whole app.
_history = None
_history_enabled = False


def enable_history(path=None):
    """Start keeping results in the history database (default file: the per-user state directory).
    Calling it again keeps the first choice unless a path is given."""
    global _history, _history_enabled
    if path is not None or _history is None:
        _history = HistoryStore(path or os.environ.get("NTT_HISTORY_DB") or None)
    _history_enabled = True
    return _history


def disable_history():
    global _history, _history_enabled
    _history, _history_enabled = None, False


def history_store():
    """The HistoryStore results are written to, or None when history is not enabled."""
    return _history if _history_enabled else None


class RecentStore(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.settings = QSettings("NetworkTools", "NetworkTestTool")
        try:
            self.entries = json.loads(self.settings.value("recent_results", "[]", type=str))
        except (TypeError, ValueError):
            self.entries = []
        # QSettings can contain records written by older versions or left
        # incomplete by an interrupted write. Keep valid records so one bad
        # entry cannot prevent the dashboard from opening.
        entries = self.entries
        if isinstance(entries, list):
            self.entries = [entry for entry in entries
                            if isinstance(entry, dict)
                            and isinstance(entry.get('kind'), str)
                            and entry['kind'].strip()]
        else:
            self.entries = []
        if self.entries != entries:
            self.settings.setValue("recent_results", json.dumps(self.entries))

    def add(self, kind, target, summary, data=None):
        """kind: 'diagnose', 'port', 'speed' or 'iperf'. Returns the stored entry."""
        entry = {
            'id': uuid.uuid4().hex,
            'kind': kind,
            'target': target,
            'summary': summary,
            'time': datetime.now().isoformat(timespec='seconds'),
            'data': data or {},
        }
        self.entries.insert(0, entry)
        del self.entries[MAX_ENTRIES:]
        self.settings.setValue("recent_results", json.dumps(self.entries))
        self.write_history(entry)
        self.changed.emit()
        return entry

    @staticmethod
    def write_history(entry):
        """Copy a result into the history database; a failure never affects the recent list."""
        try:
            store = history_store()
            if store is not None:
                store.add(entry['kind'], entry['target'], entry['summary'], entry['data'])
                store.prune()
        except Exception:
            logging.getLogger(__name__).warning("Could not write the history entry", exc_info=True)

    def items(self, kind=None):
        return [e for e in self.entries
                if isinstance(e, dict) and e.get('kind') and (kind is None or e.get('kind') == kind)]

    def latest(self, kind):
        return next(iter(self.items(kind)), None)

    def get(self, entry_id):
        return next((e for e in self.entries if isinstance(e, dict) and e.get('id') == entry_id), None)


_store = None


def recent_store():
    global _store
    if _store is None:
        _store = RecentStore()
    return _store


KIND_TITLES = {'diagnose': "Diagnose host", 'port': "Port scan", 'speed': "Speed test", 'iperf': "iPerf3",
               'monitor': "Monitor session"}
