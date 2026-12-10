"""Bufferbloat measurement: latency while the line is loaded.

A LatencySampler pings a host in the background while the speed test downloads and uploads.
The extra latency under load, compared to the idle baseline, is graded A to F.
No traffic of its own is generated besides one small ping every quarter second.
"""
import statistics
import threading
import time

from network import targets
from network.netutil import jitter_ms
from network.ping import ping_reply
from utils.i18n import N_

PHASES = ("idle", "download", "upload")
MIN_SAMPLES = 3

EXPLANATIONS = {
    "A": N_("Excellent: your connection stays responsive while it is busy."),
    "B": N_("Good: a busy line adds a small delay that rarely matters."),
    "C": N_("Fair: games and calls may stutter while someone downloads or uploads."),
    "D": N_("Poor: a busy line makes everything else on the network lag noticeably."),
    "F": N_("Very poor: a busy line makes the network almost unusable for calls and games."),
}
FIX_HINT = (" Enable SQM / Smart Queue / QoS on your router (for example fq_codel or CAKE) "
            "and set it a little below your line speed.")
NOT_MEASURED = N_("Not measured: too few latency samples were collected.")


def grade(added_ms):
    """Letter grade for the latency added under load, or None when it is unknown.

    Uses the scale commonly used by public bufferbloat tests:
    A < 5 ms, B < 30 ms, C < 60 ms, D < 200 ms, F otherwise.
    """
    if added_ms is None:
        return None
    for letter, limit in (("A", 5), ("B", 30), ("C", 60), ("D", 200)):
        if added_ms < limit:
            return letter
    return "F"


def explain(letter):
    """One plain sentence for a grade; C and worse add a hint on how to fix it."""
    if letter not in EXPLANATIONS:
        return NOT_MEASURED
    return EXPLANATIONS[letter] + (FIX_HINT if letter in ("C", "D", "F") else "")


class LatencySampler(threading.Thread):
    """Background thread that pings a host and records (monotonic_time, phase, rtt_ms or None)."""

    def __init__(self, host=None, interval=0.25, timeout=1.5, ping_func=None, clock=None):
        super().__init__(daemon=True, name="LatencySampler")
        self.host = host
        self.interval = interval
        self.timeout = timeout
        self._ping = ping_func or ping_reply
        self._clock = clock or time.monotonic
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._phase = "idle"
        self._samples = []
        self.error = None

    def set_phase(self, name):
        with self._lock:
            self._phase = name

    def samples(self):
        with self._lock:
            return list(self._samples)

    def count(self, phase):
        with self._lock:
            return sum(1 for _t, p, _ms in self._samples if p == phase)

    def stop(self, join_timeout=3.0):
        self._stop_event.set()
        if self.is_alive() and threading.current_thread() is not self:
            self.join(join_timeout)

    def run(self):
        try:
            host = self.host or targets.get("internet_ping_host")
        except Exception as exc:
            self.error = exc
            return
        while not self._stop_event.is_set():
            with self._lock:
                phase = self._phase
            try:
                reply = self._ping(host, self.timeout)
                rtt = float(reply[0]) if reply else None
            except Exception as exc:  # a failing ping counts as a lost sample
                self.error = exc
                rtt = None
            if self._stop_event.is_set():
                break
            with self._lock:
                self._samples.append((self._clock(), phase, rtt))
            self._stop_event.wait(self.interval)


def _phase_stats(values_with_loss):
    values = [v for v in values_with_loss if v is not None]
    stats = {"count": len(values_with_loss), "lost": len(values_with_loss) - len(values),
             "median": None, "p95": None, "jitter": None}
    if values:
        ordered = sorted(values)
        stats["median"] = round(statistics.median(ordered), 2)
        if len(ordered) < 20:
            stats["p95"] = round(ordered[-1], 2)  # too few samples for a percentile: use the max
        else:
            stats["p95"] = round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 2)
        j = jitter_ms(values)
        stats["jitter"] = None if j is None else round(j, 2)
    return stats


def summarize(samples):
    """Per-phase statistics and the grade from (time, phase, rtt_ms or None) samples.

    Returns a JSON-serialisable dict: one entry per phase ("idle", "download", "upload") with
    count, lost, median, p95, jitter, plus added_download_ms, added_upload_ms, added_ms
    (the larger of the two) and grade (None when too few samples).
    """
    by_phase = {p: [] for p in PHASES}
    for _t, phase, rtt in samples:
        if phase in by_phase:
            by_phase[phase].append(rtt)
    out = {p: _phase_stats(by_phase[p]) for p in PHASES}
    idle = out["idle"]
    base = idle["median"] if len(by_phase["idle"]) - idle["lost"] >= MIN_SAMPLES else None
    added = {}
    for p in ("download", "upload"):
        stats = out[p]
        ok = base is not None and stats["median"] is not None and stats["count"] - stats["lost"] >= MIN_SAMPLES
        added[p] = round(max(0.0, stats["median"] - base), 2) if ok else None
    out["added_download_ms"] = added["download"]
    out["added_upload_ms"] = added["upload"]
    known = [v for v in added.values() if v is not None]
    out["added_ms"] = max(known) if known else None
    out["grade"] = grade(out["added_ms"])
    return out


def describe(result):
    """(grade or None, headline, explanation) for a summarize() dict (or None) for display and export."""
    letter = result.get("grade") if result else None
    if letter is None:
        return None, "not measured", NOT_MEASURED
    return letter, f"+{result['added_ms']:.0f} ms under load", explain(letter)
