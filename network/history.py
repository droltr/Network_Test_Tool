"""Durable local history of test results (SQLite, standard library only).

The file never leaves the computer. Every method opens its own short-lived connection, so a store
can be used from the GUI thread and from worker threads, and several stores can share one file.
Writing is best effort: add() logs a failure and returns None instead of raising.
"""
import csv
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)

DB_NAME = "history.sqlite3"
SCHEMA_VERSION = 1
MAX_AGE_DAYS = 365
MAX_ROWS = 5000

_SCHEMA = """
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY,
    time TEXT NOT NULL,
    kind TEXT NOT NULL,
    target TEXT,
    summary TEXT,
    metrics TEXT,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_results_kind_time ON results (kind, time);
"""


def default_path():
    from utils.paths import state_dir
    return os.path.join(state_dir(), DB_NAME)


def _number(value):
    """value as a float, or None when it is missing, not numeric, NaN or infinite."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if value == value and value not in (float('inf'), float('-inf')) else None


def _put(metrics, key, value):
    number = _number(value)
    if number is not None:
        metrics[key] = round(number, 3)


def extract_metrics(kind, data):
    """Numbers worth trending for one result: {metric name: float}. Never raises."""
    metrics = {}
    if not isinstance(data, dict):
        return metrics
    try:
        if kind == 'speed':
            _put(metrics, 'download_mbps', data.get('download_speed'))
            _put(metrics, 'upload_mbps', data.get('upload_speed'))
            _put(metrics, 'ping_ms', data.get('ping'))
            bloat = data.get('bufferbloat')
            if isinstance(bloat, dict):
                _put(metrics, 'bufferbloat_added_ms', bloat.get('added_ms'))
        elif kind == 'diagnose':
            replies = data.get('replies')
            if isinstance(replies, list) and replies:
                times = []
                for reply in replies:
                    if isinstance(reply, (list, tuple)) and len(reply) >= 2:
                        ms = _number(reply[1])
                        if ms is not None:
                            times.append(ms)
                if times:
                    _put(metrics, 'avg_ms', sum(times) / len(times))
                _put(metrics, 'loss_pct', (len(replies) - len(times)) * 100 / len(replies))
            hops = data.get('hops')
            if isinstance(hops, list):
                numbers = [_number(h.get('hop')) for h in hops if isinstance(h, dict)]
                numbers = [n for n in numbers if n is not None]
                if numbers:
                    _put(metrics, 'hops', max(numbers))
        elif kind == 'iperf':
            tests = data.get('tests')
            if isinstance(tests, dict):
                for direction, result in tests.items():
                    if not isinstance(result, dict) or result.get('error'):
                        continue
                    value = _number(result.get('receiver_mbps'))
                    if value is None:
                        value = _number(result.get('sender_mbps'))
                    if value is not None:
                        name = direction if isinstance(direction, str) and direction.isidentifier() else 'test'
                        _put(metrics, f"mbps_{name}", value)
        elif kind == 'port':
            scanned = data.get('scanned')
            if isinstance(scanned, list):
                _put(metrics, 'open_ports', sum(1 for r in scanned
                                                if isinstance(r, (list, tuple)) and len(r) > 1 and r[1] == 'Open'))
            _put(metrics, 'ports_scanned', data.get('total'))
    except Exception:   # a malformed record must never break saving
        log.debug("Could not extract metrics for %s", kind, exc_info=True)
    return metrics


def _stamp(value):
    """ISO 8601 UTC text (seconds) for a datetime or an ISO string; None stays None."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    if value.tzinfo is None:
        value = value.astimezone()   # naive means local time
    return value.astimezone(timezone.utc).isoformat(timespec='seconds')


def _loads(text, default):
    try:
        value = json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def _safe_cell(text):
    """Stop spreadsheet programs from running a cell that starts like a formula."""
    text = '' if text is None else str(text)
    return "'" + text if text[:1] in ('=', '+', '-', '@') else text


class HistoryStore:
    def __init__(self, path=None):
        self._path = path
        self._ready = False

    @property
    def path(self):
        if self._path is None:
            self._path = default_path()
        return self._path

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        if not self._ready:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                conn.close()
                raise sqlite3.DatabaseError(f"history database version {version} is newer than this app")
            conn.executescript(_SCHEMA)
            if version < SCHEMA_VERSION:
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            conn.commit()
            self._ready = True
        return conn

    def _run(self, work, default=None, create=True):
        """Run work(conn) on a fresh connection; log and return default on any database error.
        With create=False a missing file is not created (nothing was stored yet)."""
        try:
            if not create and not os.path.exists(self.path):
                return default
            conn = self._connect()
        except (sqlite3.Error, OSError) as exc:
            log.warning("History database unavailable: %s", exc)
            return default
        try:
            with conn:
                return work(conn)
        except sqlite3.Error as exc:
            log.warning("History database error: %s", exc)
            return default
        finally:
            conn.close()

    def add(self, kind, target, summary, data=None, when=None):
        """Store one result. Returns its row id, or None when it could not be saved. Never raises."""
        try:
            metrics = extract_metrics(kind, data)
            stamp = _stamp(when) or _stamp(datetime.now(timezone.utc))
            blob = json.dumps(data if isinstance(data, dict) else {}, default=str, ensure_ascii=False)
            row = (stamp, str(kind), None if target is None else str(target),
                   None if summary is None else str(summary), json.dumps(metrics), blob)
            return self._run(lambda c: c.execute(
                "INSERT INTO results (time, kind, target, summary, metrics, data) VALUES (?,?,?,?,?,?)",
                row).lastrowid)
        except Exception as exc:
            log.warning("Could not store history entry: %s", exc)
            return None

    @staticmethod
    def _where(kind, since, until):
        clauses, args = [], []
        if kind:
            clauses.append("kind = ?")
            args.append(kind)
        if since is not None:
            clauses.append("time >= ?")
            args.append(_stamp(since))
        if until is not None:
            clauses.append("time <= ?")
            args.append(_stamp(until))
        return (" WHERE " + " AND ".join(clauses)) if clauses else "", args

    def query(self, kind=None, since=None, until=None, limit=500):
        """Results newest first as dicts (id, time, kind, target, summary, metrics, data)."""
        where, args = self._where(kind, since, until)
        sql = f"SELECT * FROM results{where} ORDER BY time DESC, id DESC"
        if limit:
            sql += " LIMIT ?"
            args.append(int(limit))

        def work(conn):
            return [{'id': r['id'], 'time': r['time'], 'kind': r['kind'], 'target': r['target'] or '',
                     'summary': r['summary'] or '', 'metrics': _loads(r['metrics'], {}),
                     'data': _loads(r['data'], {})} for r in conn.execute(sql, args)]
        return self._run(work, [], create=False)

    def kinds(self):
        return self._run(lambda c: [r[0] for r in c.execute(
            "SELECT DISTINCT kind FROM results ORDER BY kind")], [], create=False)

    def series(self, kind, metric, since=None):
        """[(time, value)] for one metric, oldest first."""
        where, args = self._where(kind, since, None)

        def work(conn):
            points = []
            for r in conn.execute(f"SELECT time, metrics FROM results{where} ORDER BY time, id", args):
                value = _number(_loads(r['metrics'], {}).get(metric))
                if value is not None:
                    points.append((r['time'], value))
            return points
        return self._run(work, [], create=False)

    def count(self, kind=None):
        where, args = self._where(kind, None, None)
        return self._run(lambda c: c.execute(f"SELECT COUNT(*) FROM results{where}", args).fetchone()[0], 0, create=False)

    def prune(self, max_age_days=MAX_AGE_DAYS, max_rows=MAX_ROWS):
        """Delete results older than max_age_days, then everything beyond the newest max_rows."""
        def work(conn):
            removed = 0
            if max_age_days:
                cutoff = _stamp(datetime.now(timezone.utc) - timedelta(days=max_age_days))
                removed += conn.execute("DELETE FROM results WHERE time < ?", (cutoff,)).rowcount
            if max_rows:
                removed += conn.execute(
                    "DELETE FROM results WHERE id NOT IN "
                    "(SELECT id FROM results ORDER BY time DESC, id DESC LIMIT ?)", (int(max_rows),)).rowcount
            return removed
        return self._run(work, 0, create=False)

    def delete_all(self):
        return self._run(lambda c: c.execute("DELETE FROM results").rowcount, 0, create=False)

    def export_csv(self, path, kind=None):
        """Write time, kind, target, summary and one column per metric. Raises OSError on a file error."""
        rows = self.query(kind=kind, limit=0)
        names = sorted({name for row in rows for name in row['metrics']})
        with open(path, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['time', 'kind', 'target', 'summary'] + names)
            for row in rows:
                writer.writerow([row['time'], row['kind'], _safe_cell(row['target']), _safe_cell(row['summary'])]
                                + [row['metrics'].get(name, '') for name in names])
        return len(rows)
