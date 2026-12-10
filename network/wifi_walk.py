"""Wi-Fi walk test: signal per spot and where the PC switched access points.

The user walks around with the laptop and marks each spot (room). WalkSession collects the
wifi_status() samples, groups them by spot and finds roams (a change of BSSID). Nothing here reads
the adapter or touches the disk: the caller feeds it status dicts, and files are only written when
the user exports the report. The samples hold the SSID and BSSID of the network, so a report or CSV
should be shared with the same care as any network inventory.

Pure Python (stdlib only at import time, no Qt).
"""
import re
from datetime import datetime

from utils.i18n import _, N_
from network.wifi import dbm_to_percent, percent_to_dbm

# Quality of a spot, by its average signal (dBm; higher, i.e. closer to zero, is better)
GOOD_DBM = -60          # at or above: good. Fast and stable, fine for video calls
FAIR_DBM = -70          # at or above (and below GOOD_DBM): fair. Works, but speed and calls can suffer
                        # below FAIR_DBM: weak. Drops and slow transfers are likely
QUALITY_NONE = "none"   # the spot has no connected sample with a signal reading
_QUALITY_WORDS = (N_("good"), N_("fair"), N_("weak"), N_("none"))   # shown in the text report through _()

MAX_DURATION_S = 2 * 60 * 60    # a walk longer than this is stopped (add_sample returns False)
MAX_NAME_LENGTH = 40
START_NAME = N_("Start")      # shown through _(); the default name of the first spot

CSV_HEADER = ("time_s", "spot", "connected", "ssid", "bssid", "rssi_dbm", "signal_percent", "channel", "band",
              "rx_rate_mbps", "tx_rate_mbps")


def quality_for(avg_dbm):
    """'good', 'fair', 'weak' for an average dBm, or 'none' when there is no value."""
    if avg_dbm is None:
        return QUALITY_NONE
    if avg_dbm >= GOOD_DBM:
        return "good"
    if avg_dbm >= FAIR_DBM:
        return "fair"
    return "weak"


def clean_name(name):
    """A spot name: whitespace collapsed, at most MAX_NAME_LENGTH characters ('' when empty)."""
    return re.sub(r"\s+", " ", str(name or "")).strip()[:MAX_NAME_LENGTH].strip()


def _cell(value):
    return "" if value is None else value


class WalkSession:
    """Samples of one walk, grouped into spots.

    The first spot is called "Start". mark(name) closes the current spot and opens a new one from now
    on; when the current spot has no sample yet, mark() renames it instead, so a second press or a mark
    right at the start does not leave an empty spot behind.
    """

    def __init__(self, started=None):
        self.started = started or datetime.now()
        self.samples = []            # dicts, in time order (see add_sample)
        self._spots = [{"name": _(START_NAME), "start_t": 0.0}]
        self._spot_ends = []         # end_t of each closed spot (all but the last)
        self.last_t = 0.0

    # ------------------------------------------------------------ input
    def _seconds(self, when):
        when = when if when is not None else datetime.now()
        return max(0.0, (when - self.started).total_seconds())

    def add_sample(self, status, when=None):
        """Store one wifi_status() dict. Returns False (nothing stored) once the walk is over the cap."""
        t = self._seconds(when)
        if t > MAX_DURATION_S:
            return False
        status = status or {}
        connected = bool(status.get("connected"))
        rssi = status.get("rssi_dbm")
        percent = status.get("signal_percent")
        if rssi is None and percent is not None:
            rssi = percent_to_dbm(percent)
        elif percent is None and rssi is not None:
            percent = dbm_to_percent(rssi)
        if not connected:
            rssi = percent = None
        self.samples.append({
            "t": t, "connected": connected, "ssid": status.get("ssid") if connected else None,
            "bssid": status.get("bssid") if connected else None, "rssi_dbm": rssi, "signal_percent": percent,
            "channel": status.get("channel") if connected else None,
            "band": status.get("band") if connected else None,
            "rx_rate_mbps": status.get("rx_rate_mbps") if connected else None,
            "tx_rate_mbps": status.get("tx_rate_mbps") if connected else None,
            "spot": len(self._spots) - 1})
        self.last_t = max(self.last_t, t)
        return True

    def mark(self, name="", when=None):
        """Start a new spot (or rename the current one while it has no sample). Returns its name."""
        t = max(self._seconds(when), self.last_t)
        index = len(self._spots)
        current = index - 1
        if not any(s["spot"] == current for s in self.samples):
            name = clean_name(name) or (_(START_NAME) if current == 0 else _("Spot {number}").format(number=current + 1))
            self._spots[current]["name"] = name
            return name
        name = clean_name(name) or _("Spot {number}").format(number=index + 1)
        self._spot_ends.append(t)
        self._spots.append({"name": name, "start_t": t})
        return name

    def rename_spot(self, index, name):
        """Rename a spot (an empty name gives 'Start' for the first spot and 'Spot N' otherwise)."""
        if not 0 <= index < len(self._spots):
            return False
        self._spots[index]["name"] = clean_name(name) or (_(START_NAME) if index == 0 else _("Spot {number}").format(number=index + 1))
        return True

    def current_spot(self):
        return self._spots[-1]["name"]

    # ------------------------------------------------------------ results
    def spots(self):
        """One dict per spot: name, start_t, end_t, samples, avg_dbm, min_dbm, max_dbm, quality, bssids,
        disconnected_samples. avg/min/max are None and quality is 'none' without a connected reading."""
        result = []
        for index, spot in enumerate(self._spots):
            mine = [s for s in self.samples if s["spot"] == index]
            readings = [s["rssi_dbm"] for s in mine if s["connected"] and s["rssi_dbm"] is not None]
            bssids = []
            for sample in mine:
                if sample["connected"] and sample["bssid"] and sample["bssid"] not in bssids:
                    bssids.append(sample["bssid"])
            if index < len(self._spot_ends):
                end_t = self._spot_ends[index]
            else:
                end_t = max([spot["start_t"]] + [s["t"] for s in mine])
            avg = round(sum(readings) / len(readings), 1) if readings else None
            result.append({"name": spot["name"], "start_t": spot["start_t"], "end_t": end_t, "samples": len(mine),
                           "avg_dbm": avg, "min_dbm": min(readings) if readings else None,
                           "max_dbm": max(readings) if readings else None, "quality": quality_for(avg),
                           "bssids": bssids,
                           "disconnected_samples": sum(1 for s in mine if not s["connected"])})
        return result

    def roams(self):
        """A change of BSSID between two consecutive connected samples (a gap of disconnected samples in
        between does not hide it): [{'t', 'from_bssid', 'to_bssid', 'spot'}]."""
        names = [s["name"] for s in self._spots]
        found = []
        last = None
        for sample in self.samples:
            if not sample["connected"] or not sample["bssid"]:
                continue
            if last and last != sample["bssid"]:
                found.append({"t": sample["t"], "from_bssid": last, "to_bssid": sample["bssid"],
                              "spot": names[sample["spot"]]})
            last = sample["bssid"]
        return found

    def disconnected_seconds(self):
        """Time spent without a connection: each disconnected sample counts until the next sample (the
        last one counts the usual sampling interval)."""
        gaps = [b["t"] - a["t"] for a, b in zip(self.samples, self.samples[1:])]
        usual = sorted(gaps)[len(gaps) // 2] if gaps else 1.0
        total = 0.0
        for i, sample in enumerate(self.samples):
            if sample["connected"]:
                continue
            total += gaps[i] if i < len(gaps) else usual
        return round(total, 1)

    def summary(self):
        spots = self.spots()
        rated = [s for s in spots if s["avg_dbm"] is not None]
        return {"duration_s": round(self.last_t, 1), "samples": len(self.samples), "spots": len(spots),
                "roams": len(self.roams()),
                "weakest": min(rated, key=lambda s: s["avg_dbm"]) if rated else None,
                "strongest": max(rated, key=lambda s: s["avg_dbm"]) if rated else None,
                "disconnected_s": self.disconnected_seconds()}

    # ------------------------------------------------------------ export
    def to_csv_rows(self):
        """Header row plus one row per sample, with the name of its spot."""
        names = [s["name"] for s in self._spots]
        rows = [list(CSV_HEADER)]
        for s in self.samples:
            rows.append([f"{s['t']:.1f}", names[s["spot"]], "yes" if s["connected"] else "no", _cell(s["ssid"]),
                         _cell(s["bssid"]), _cell(s["rssi_dbm"]), _cell(s["signal_percent"]), _cell(s["channel"]),
                         _cell(s["band"]), _cell(s["rx_rate_mbps"]), _cell(s["tx_rate_mbps"])])
        return rows

    def as_text(self):
        """Plain text report (English; Turkish while the language is Turkish)."""
        summary = self.summary()
        lines = [_("Wi-Fi walk test"), _("Started: {time}").format(time=f"{self.started:%Y-%m-%d %H:%M:%S}"),
                 _("Duration: {duration}, {samples} samples, {spots} spot(s), {roams} roam(s)").format(
                     duration=format_duration(summary["duration_s"]), samples=summary["samples"],
                     spots=summary["spots"], roams=summary["roams"]),
                 _("Quality: good at or above {good} dBm, fair at or above {fair} dBm, weak below that "
                   "(average of the spot)").format(good=GOOD_DBM, fair=FAIR_DBM)]
        if summary["disconnected_s"]:
            lines.append(_("Without a connection: {seconds:g} s").format(seconds=summary["disconnected_s"]))
        if summary["weakest"]:
            lines.append(_("Weakest spot: {name} ({dbm:g} dBm)").format(
                name=summary["weakest"]["name"], dbm=summary["weakest"]["avg_dbm"]))
            lines.append(_("Strongest spot: {name} ({dbm:g} dBm)").format(
                name=summary["strongest"]["name"], dbm=summary["strongest"]["avg_dbm"]))
        lines += ["", _("Spots")]
        for spot in self.spots():
            if spot["avg_dbm"] is None:
                signal = _("no signal reading")
            else:
                signal = _("average {avg:g} dBm, weakest {low} dBm, strongest {high} dBm").format(
                    avg=spot["avg_dbm"], low=spot["min_dbm"], high=spot["max_dbm"])
            line = _("- {name} ({start} to {end}): {quality}, {signal}, {samples} samples").format(
                name=spot["name"], start=format_duration(spot["start_t"]), end=format_duration(spot["end_t"]),
                quality=_(spot["quality"]), signal=signal, samples=spot["samples"])
            if spot["bssids"]:
                line += _(", access points ") + ", ".join(spot["bssids"])
            if spot["disconnected_samples"]:
                line += _(", {count} without a connection").format(count=spot["disconnected_samples"])
            lines.append(line)
        lines += ["", _("Roams")]
        roams = self.roams()
        if not roams:
            lines.append(_("- none: the PC stayed on one access point"))
        for roam in roams:
            lines.append(_("- {time} at {spot}: {old} -> {new}").format(
                time=format_duration(roam["t"]), spot=roam["spot"], old=roam["from_bssid"], new=roam["to_bssid"]))
        return "\n".join(lines) + "\n"


def format_duration(seconds):
    """'m:ss' (or 'h:mm:ss' from one hour)."""
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"
