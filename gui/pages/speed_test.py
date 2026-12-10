"""Speed test: gauge and live throughput while running, hero numbers and charts afterwards."""
import logging
import re
from datetime import datetime

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QStackedWidget

from gui.pages.base import Page, finish_thread
from gui.recent import recent_store
from utils.i18n import _, N_
from gui.styles.modern_theme import Colors, fill_color
from gui.pages.diagnose import PingThread
from gui.widgets.charts import LatencyChart, SpeedGauge, ThroughputChart
from gui.widgets.responsive import ReflowRow
from gui.widgets.common import (Card, Label, EmptyPane, ErrorCard, StatStrip, section_label, button, hbox,
                                set_prop, relative_time)
from network import targets
from network.bufferbloat import describe as describe_bufferbloat, EXPLANATIONS, FIX_HINT
from network.detector import NetworkDetector
from network.speed_test import SpeedTester

LATENCY_COUNT = 10
STEPS = [("server", N_("Server")), ("ping", N_("Ping")), ("download", N_("Download")), ("upload", N_("Upload"))]


def bufferbloat_texts(letter, headline, explanation):
    """Translate the bufferbloat headline and explanation of network.bufferbloat.describe for display."""
    if letter is None:
        return _("not measured"), _("Not measured: too few latency samples were collected.")
    match = re.search(r"\d+", headline)
    if match:
        headline = _("+{ms} ms under load").format(ms=match.group(0))
    hint = FIX_HINT.strip()
    if letter in EXPLANATIONS:
        explanation = _(EXPLANATIONS[letter]) + (" " + _(hint) if explanation.endswith(hint) else "")
    return headline, explanation


class SpeedTestThread(QThread):
    progress_update = Signal(int, str)
    info = Signal(str, object)
    test_complete = Signal(dict)

    def __init__(self, test_type, host=None, parent=None):
        super().__init__(parent)
        self.test_type = test_type
        self.host = host
        self.speed_tester = SpeedTester()

    def run(self):
        if self.test_type == "full":
            try:
                results = self.speed_tester.perform_speed_test(progress_callback=self.progress_update.emit,
                                                               info_callback=self.info.emit)
                if results.get('error'):
                    results['checks'] = connectivity_checks()
            except Exception as exc:
                # Same path as a failed test: the page shows its error card
                logging.getLogger(__name__).exception("Speed test failed")
                results = {'error': str(exc) or exc.__class__.__name__}
            self.test_complete.emit(results)

    def stop(self):
        self.speed_tester.stop_test()


def connectivity_checks():
    """Gateway and internet reachability for the error card."""
    detector = NetworkDetector()
    checks = []
    gateways = [g for g in detector.get_default_gateway() if g != 'N/A']
    for label, host in ([(_("Gateway"), gateways[0])] if gateways else []) + [(_("Internet"), targets.get('internet_ping_host'))]:
        ms = detector._ping_time(host)
        checks.append((f"{label} {host}", _("reachable · {ms} ms").format(ms=f"{ms:.1f}") if ms is not None else _("no reply"),
                       ms is not None))
    return checks


class StepCell(QFrame):
    """One step of the running strip: status line and a mono value."""

    def __init__(self, title, first=False, parent=None):
        super().__init__(parent)
        self.title = _(title)
        self.setProperty("cell", "true")
        self.setProperty("first", "true" if first else "false")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(3)
        self.status = Label("", 11.5)
        self.value = Label("", 12.5, color=Colors.TEXT_STRONG, mono=True)
        layout.addWidget(self.status)
        layout.addWidget(self.value)
        self.set_state("pending")

    def set_state(self, state, value=None, color=None, percent=None):
        color = color or Colors.GREEN
        if state == "done":
            self.status.setText(f"✓ {self.title}")
            self.status.set_color(color)
        elif state == "active":
            suffix = f" · {percent}%" if percent is not None else ""
            self.status.setText(f"● {self.title}{suffix}")
            self.status.set_color(Colors.BLUE)
        else:
            self.status.setText(f"○ {self.title}")
            self.status.set_color(Colors.TEXT_MUTED)
        if value is not None:
            self.value.setText(value)
            self.value.set_color(Colors.TEXT_STRONG)
        elif state == "pending":
            self.value.setText(_("waiting"))
            self.value.set_color(Colors.TEXT_MUTED)
        set_prop(self, "active", "true" if state == "active" else "false")


class HeroCard(Card):
    def __init__(self, title, color, unit):
        super().__init__(margins=(18, 14, 18, 14))
        self.setStyleSheet(f"QFrame[card=\"card\"] {{ border-top: 3px solid {fill_color(color)}; }}")
        self.value = Label("—", 34, 400, Colors.TEXT_STRONG, mono=True)
        self.unit = Label(unit, 12.5, color=Colors.TEXT_MUTED)
        self.body.addLayout(hbox(section_label(title, color, 11), "stretch", self.value, self.unit, spacing=8))

    def set_value(self, value):
        self.value.setText("—" if value is None else f"{value:.1f}")
        self.value.set_color(Colors.TEXT_STRONG if value is not None else Colors.TEXT_FAINT)


class ChartCard(Card):
    def __init__(self, title, color):
        super().__init__(margins=(16, 14, 16, 12))
        self.body.addWidget(section_label(title))
        self.chart = ThroughputChart(color, footer=False)
        self.body.addWidget(self.chart, 1)
        self.footer = Label("", 11, color=Colors.TEXT_MUTED, mono=True)
        self.body.addWidget(self.footer)

    def set_samples(self, samples, final):
        self.chart.set_samples(samples)
        peak = max((m for _t, m in samples), default=0)
        # Peak is the interface rate (0.5 s samples); the result is speedtest.net's own measurement
        self.footer.setText(_("interface peak {peak} · result {final} Mbps").format(peak=f"{peak:.1f}", final=f"{final:.1f}")
                            if samples else
                            _("result {final} Mbps").format(final=f"{final:.1f}") if final else "")


class SpeedTestPage(Page):
    def __init__(self):
        super().__init__(_("Speed test"), _("Best server is picked automatically"))
        self.test_thread = None
        self.stopped = False
        self.result = {}
        self.samples = {'download': [], 'upload': []}
        self.log = []

        self.latency_btn = button(_("Latency test"), "secondary")
        self.latency_btn.clicked.connect(self.start_latency_test)
        self.export_btn = button(_("Export"), "secondary")
        self.export_btn.clicked.connect(self.export_log)
        self.again_btn = button(_("Run again"), "primary")
        self.again_btn.clicked.connect(self.run_again)
        self.full_btn = button(_("Speed test"), "secondary")
        self.full_btn.clicked.connect(self.start_full_test)
        self.last_mode = "full"
        self.ping_thread = None
        self.stop_btn = button(_("Stop"), "stop")
        self.stop_btn.clicked.connect(self.stop_test)

        # Start bar
        self.bar = Card(margins=(12, 12, 12, 12))
        self.bar_latency = button(_("Latency only"), "secondary", 34)
        self.bar_latency.clicked.connect(self.start_latency_test)
        self.start_btn = button(_("Start speed test"), "primary", 34)
        self.start_btn.clicked.connect(self.start_full_test)
        bar_text = Label(_("Download, upload and ping · best server is picked automatically"), 12.5,
                         color=Colors.TEXT_MUTED)
        bar_text.setWordWrap(True)
        bar_text.setMinimumWidth(260)
        # The buttons go under the text when the window is too narrow for both on one line
        bar_buttons = QWidget()
        bar_buttons.setLayout(hbox(self.bar_latency, self.start_btn))
        bar_row = ReflowRow(12)
        bar_row.add(bar_text, 1)
        bar_row.add(bar_buttons)
        self.bar.body.addWidget(bar_row)
        self.body.addWidget(self.bar)

        self.views = QStackedWidget()
        self.body.addWidget(self.views, 1)

        self.empty = EmptyPane()
        self.views.addWidget(self.empty)

        # Running view
        running = QWidget()
        rl = QVBoxLayout(running)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(12)
        steps_card = Card(margins=(0, 0, 0, 0), spacing=0)
        steps_row = QHBoxLayout()
        steps_row.setSpacing(0)
        self.steps = {}
        for index, (key, title) in enumerate(STEPS):
            cell = StepCell(title, first=index == 0)
            steps_row.addWidget(cell, 1)
            self.steps[key] = cell
        steps_card.body.addLayout(steps_row)
        rl.addWidget(steps_card)
        # Gauge and live chart side by side; stacked on a narrow (portrait) window
        panes = ReflowRow(12)
        gauge_card = Card(margins=(10, 10, 10, 10))
        self.gauge = SpeedGauge()
        gauge_card.body.addWidget(self.gauge, 1)
        panes.add(gauge_card, width=320, stacked_height=300)
        live_card = Card(margins=(16, 14, 16, 12))
        live_card.body.addWidget(section_label(_("Throughput")))
        self.live_chart = ThroughputChart(Colors.SERIES_DOWN)
        live_card.body.addWidget(self.live_chart, 1)
        panes.add(live_card, 1, stacked_height=260)
        rl.addWidget(panes, 1)
        self.views.addWidget(running)
        self.running_view = running

        # Results view
        results = QWidget()
        sl = QVBoxLayout(results)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(12)
        heroes = QHBoxLayout()
        heroes.setSpacing(12)
        self.hero_down = HeroCard(_("Download"), Colors.SERIES_DOWN, "Mbps")
        self.hero_up = HeroCard(_("Upload"), Colors.SERIES_UP, "Mbps")
        self.hero_ping = HeroCard(_("Ping"), Colors.YELLOW, "ms")
        for hero in (self.hero_down, self.hero_up, self.hero_ping):
            heroes.addWidget(hero, 1)
        sl.addLayout(heroes)
        self.charts_row = QWidget()
        charts = QHBoxLayout(self.charts_row)
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(12)
        self.down_chart = ChartCard(_("Download throughput"), Colors.SERIES_DOWN)
        self.up_chart = ChartCard(_("Upload throughput"), Colors.SERIES_UP)
        charts.addWidget(self.down_chart, 1)
        charts.addWidget(self.up_chart, 1)
        sl.addWidget(self.charts_row, 1)
        self.server_row = Card(margins=(0, 0, 0, 0), spacing=0)
        server_layout = ReflowRow(0)   # the four cells stack on a narrow window
        self.server_values = {}
        for index, (key, title) in enumerate((("name", _("Server")), ("sponsor", _("Sponsor")),
                                             ("country", _("Location")), ("distance", _("Distance")))):
            cell = QFrame()
            cell.setProperty("cell", "true")
            cell.setProperty("first", "true" if index == 0 else "false")
            value = Label("—", 12.5, color=Colors.TEXT_STRONG, mono=key == "distance")
            cell.setLayout(hbox(Label(title, 12.5, color=Colors.TEXT_MUTED), "stretch", value,
                                margins=(16, 9, 16, 9)))
            server_layout.add(cell, 1)
            self.server_values[key] = value
        self.server_row.body.addWidget(server_layout)
        sl.addWidget(self.server_row)
        self.bloat_row = Card(margins=(16, 9, 16, 9), spacing=0)
        self.bloat_grade = Label("—", 15, 600, Colors.TEXT_FAINT, mono=True)
        self.bloat_value = Label("", 12.5, color=Colors.TEXT_STRONG, mono=True)
        self.bloat_text = Label("", 12, color=Colors.TEXT_MUTED)
        self.bloat_text.setWordWrap(True)
        self.bloat_row.body.addLayout(hbox(Label("Bufferbloat", 12.5, color=Colors.TEXT_MUTED), self.bloat_grade,
                                           self.bloat_value, self.bloat_text, "stretch", spacing=12))
        sl.addWidget(self.bloat_row)
        self.views.addWidget(results)
        self.results_view = results

        # Latency view (live and results)
        latency = QWidget()
        ll = QVBoxLayout(latency)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(12)
        latency_card = Card(margins=(0, 0, 0, 12), spacing=0)
        self.latency_strip = StatStrip([("sent", _("Sent")), ("received", _("Received")), ("lost", _("Lost")),
                                        ("min", _("Min")), ("avg", _("Avg")), ("max", _("Max"))])
        self.latency_strip.set_embedded(True)
        latency_card.body.addWidget(self.latency_strip)
        self.latency_chart = LatencyChart()
        chart_holder = QWidget()
        chart_holder.setLayout(hbox(self.latency_chart, margins=(10, 12, 14, 4)))
        latency_card.body.addWidget(chart_holder, 1)
        self.latency_legend = Label("", 11.5, color=Colors.TEXT_MUTED)
        self.latency_legend.setContentsMargins(46, 0, 14, 0)
        latency_card.body.addWidget(self.latency_legend)
        ll.addWidget(latency_card, 1)
        self.views.addWidget(latency)
        self.latency_view = latency

        self.error_card = ErrorCard()
        self.views.addWidget(self.error_card)

        recent_store().changed.connect(self.update_empty)
        self.show_idle()

    # ------------------------------------------------------------ states
    def update_empty(self):
        entry = recent_store().latest('speed')
        if entry:
            data = entry.get('data', {})
            self.empty.set_text(_("Last result · {time}").format(time=relative_time(entry['time'])),
                                _("{down} Mbps down · {up} Mbps up · {ping} ms ping · {server}").format(
                                    down=f"{data.get('download_speed', 0):.1f}",
                                    up=f"{data.get('upload_speed', 0):.1f}",
                                    ping=f"{data.get('ping', 0):.1f}",
                                    server=data.get('server', {}).get('name', '')))
        else:
            self.empty.set_text(_("No speed test yet"),
                                _("Download, upload and ping · best server is picked automatically"))

    def show_idle(self):
        self.bar.setVisible(True)
        self.header.set_subtitle(_("Best server is picked automatically"))
        self.header.set_actions()
        self.update_empty()
        self.views.setCurrentWidget(self.empty)

    def handle_request(self, payload):
        if payload.get('action') == 'run':
            self.start_full_test()
        elif payload.get('open') and not self.running:
            entry = recent_store().get(payload['open'])
            if entry:
                data = entry.get('data', {})
                self.result = data
                self.samples = data.get('samples', {'download': [], 'upload': []})
                self.show_results(datetime.fromisoformat(entry['time']))

    def set_buttons_enabled(self, enabled):
        for btn in (self.start_btn, self.bar_latency, self.latency_btn, self.again_btn, self.full_btn):
            btn.setEnabled(enabled)

    # ------------------------------------------------------------ full test
    def run_again(self):
        if self.last_mode == "latency":
            self.start_latency_test()
        else:
            self.start_full_test()

    def start_full_test(self):
        if self.running:
            return
        self.last_mode = "full"
        self.stopped = False
        self.result = {}
        self.samples = {'download': [], 'upload': []}
        self.log = ["Starting full speed test..."]
        self.set_running(True)
        self.set_buttons_enabled(False)
        self.bar.setVisible(False)
        self.header.set_subtitle(_("Finding the best server…"))
        self.header.set_actions(self.stop_btn)
        for key, cell in self.steps.items():
            cell.set_state("pending")
        self.steps["server"].set_state("active")
        self.gauge.set_value(None, Colors.BLUE, "", "Mbps")
        self.live_chart.reset(Colors.SERIES_DOWN)
        self.views.setCurrentWidget(self.running_view)

        self.test_thread = SpeedTestThread("full", parent=self)
        self.test_thread.progress_update.connect(self.on_progress)
        self.test_thread.info.connect(self.on_info)
        self.test_thread.test_complete.connect(self.on_test_complete)
        self.test_thread.start()

    def on_progress(self, progress, message):
        self.log.append(message)
        # The messages come from network/speed_test.py already translated: compare with the translation
        if message == _("Testing download speed..."):
            self.steps["download"].set_state("active", percent=max(0, min(100, (progress - 40) * 100 // 30)))
        elif message == _("Testing upload speed..."):
            self.steps["upload"].set_state("active", percent=max(0, min(100, (progress - 70) * 100 // 25)))
        elif message == _("Testing ping..."):
            self.steps["ping"].set_state("active")

    def on_info(self, kind, value):
        if kind == "server":
            self.result['server'] = value
            self.steps["server"].set_state("done", value.get('name', ''))
            self.header.set_subtitle(f"{value.get('name', '')} · {value.get('sponsor', '')} · "
                                     f"{value.get('distance', 0):.1f} km")
            self.log.append(f"Server: {value.get('name')} ({value.get('sponsor')})")
        elif kind == "ping":
            self.steps["ping"].set_state("done", f"{value:.1f} ms", Colors.YELLOW)
            self.steps["download"].set_state("active", percent=0)
            self.gauge.set_value(None, Colors.SERIES_DOWN, _("Download"), "Mbps ↓")
        elif kind == "sample":
            phase, seconds, mbps = value
            self.samples[phase].append((seconds, mbps))
            color = Colors.SERIES_DOWN if phase == "download" else Colors.SERIES_UP
            if self.live_chart.color != color:
                self.live_chart.reset(color)
            self.live_chart.add(seconds, mbps)
            self.gauge.set_value(mbps, color, _(phase.capitalize()), "Mbps ↓" if phase == "download" else "Mbps ↑")
            self.steps[phase].value.setText(f"{mbps:.1f} Mbps")
            self.steps[phase].value.set_color(Colors.TEXT_STRONG)
        elif kind == "download":
            self.steps["download"].set_state("done", f"{value:.1f} Mbps", Colors.SERIES_DOWN)
            self.steps["upload"].set_state("active", percent=0)
            self.gauge.set_value(None, Colors.SERIES_UP, _("Upload"), "Mbps ↑")
        elif kind == "upload":
            self.steps["upload"].set_state("done", f"{value:.1f} Mbps", Colors.SERIES_UP)

    def stop_test(self):
        if self.ping_thread and self.ping_thread.isRunning():
            self.ping_thread.stop()
            return
        if self.test_thread and self.test_thread.isRunning():
            self.stopped = True
            self.stop_btn.setEnabled(False)
            self.stop_btn.setText(_("Stopping…"))
            self.test_thread.stop()

    def on_test_complete(self, result):
        self.set_running(False)
        self.set_buttons_enabled(True)
        self.stop_btn.setEnabled(True)
        self.stop_btn.setText(_("Stop"))
        self.bar.setVisible(True)
        if self.stopped:
            self.log.append("Test stopped by user.")
            self.show_idle()
            return
        if result.get('error'):
            self.show_error(result)
            return
        self.result = result
        self.result['samples'] = self.samples
        completed = datetime.now()
        self.show_results(completed)
        down, up = result.get('download_speed', 0), result.get('upload_speed', 0)
        recent_store().add('speed', result.get('server', {}).get('name', 'speedtest.net'),
                           f"{down:.1f} ↓ · {up:.1f} ↑ Mbps", result)

    def show_results(self, completed):
        result = self.result
        self.bar.setVisible(False)
        self.header.set_subtitle(_("Completed {time}").format(time=f"{completed:%H:%M}"))
        self.again_btn.setText(_("Run speed test again"))
        self.header.set_actions(self.latency_btn, self.export_btn, self.again_btn)
        self.hero_down.set_value(result.get('download_speed'))
        self.hero_up.set_value(result.get('upload_speed'))
        self.hero_ping.set_value(result.get('ping'))
        samples = result.get('samples', self.samples)
        self.down_chart.set_samples(samples.get('download', []), result.get('download_speed', 0))
        self.up_chart.set_samples(samples.get('upload', []), result.get('upload_speed', 0))
        server = result.get('server', {})
        for key, label in self.server_values.items():
            value = server.get(key)
            label.setText("—" if value in (None, "") else f"{value:.1f} km" if key == "distance" else str(value))
        letter, headline, explanation = describe_bufferbloat(result.get('bufferbloat'))
        self.bloat_grade.setText(letter or "—")
        self.bloat_grade.set_color({"A": Colors.GREEN, "B": Colors.GREEN, "C": Colors.YELLOW}.get(
            letter, Colors.RED if letter else Colors.TEXT_FAINT))
        headline, explanation = bufferbloat_texts(letter, headline, explanation)
        self.bloat_value.setText(headline)
        self.bloat_text.setText(explanation)
        self.bloat_row.setToolTip(explanation)
        self.charts_row.setVisible(True)
        self.server_row.setVisible(True)
        self.views.setCurrentWidget(self.results_view)

    def show_error(self, result):
        retry = button(_("Retry"), "primary", 32)
        retry.clicked.connect(self.start_full_test)
        latency = button(_("Latency test only"), "secondary", 32)
        latency.clicked.connect(self.start_latency_test)
        checks = result.get('checks') or []
        online = checks and all(ok for _text, _value, ok in checks)
        help_text = (_("The speed test servers did not respond. Your connection looks fine; a firewall or proxy may "
                      "be blocking speedtest.net.") if online else
                     _("Your connection is not reaching the internet. Run the troubleshooter to find the failing link."))
        self.error_card.show_error(_("Speed test failed"), result['error'], checks, help_text, [retry, latency])
        self.header.set_subtitle(_("Best server is picked automatically"))
        self.header.set_actions()
        self.log.append(_("Error: {error}").format(error=result['error']))
        self.views.setCurrentWidget(self.error_card)

    # ------------------------------------------------------------ latency only
    def start_latency_test(self):
        if self.running:
            return
        self.last_mode = "latency"
        self.latency_replies = []
        self.log = [f"Starting latency test to {targets.get('internet_ping_host')} ({LATENCY_COUNT} pings)..."]
        self.set_running(True)
        self.set_buttons_enabled(False)
        self.bar.setVisible(False)
        self.header.set_subtitle_parts(targets.get('internet_ping_host'), _("latency · {count} pings").format(count=LATENCY_COUNT))
        self.header.set_actions(self.stop_btn)
        self.latency_chart.reset(LATENCY_COUNT)
        self.latency_strip.reset()
        self.latency_legend.setText(_("ms per reply · live"))
        self.views.setCurrentWidget(self.latency_view)
        self.ping_thread = PingThread(targets.get('internet_ping_host'), LATENCY_COUNT, self)
        self.ping_thread.reply.connect(self.on_latency_reply)
        self.ping_thread.result_ready.connect(self.on_latency_complete)
        self.ping_thread.start()

    def on_latency_reply(self, response):
        seq, ms = response['sequence'], response['time']
        self.latency_replies.append((seq, ms))
        self.latency_chart.add_reply(seq, ms)
        self.log.append(f"Reply from {targets.get('internet_ping_host')}: seq={seq} time={ms:.1f}ms" if ms is not None
                        else f"Request timeout for {targets.get('internet_ping_host')}: seq={seq}")
        self.update_latency_strip()

    def update_latency_strip(self):
        times = [ms for _seq, ms in self.latency_replies if ms is not None]
        sent = len(self.latency_replies)
        lost = sent - len(times)
        self.latency_strip.set("sent", sent)
        self.latency_strip.set("received", len(times))
        self.latency_strip.set("lost", f"{lost} · {lost * 100 / sent:.0f}%" if lost else "0",
                               Colors.YELLOW if lost else Colors.TEXT_STRONG)
        for key, value in (("min", min(times, default=None)), ("max", max(times, default=None)),
                           ("avg", sum(times) / len(times) if times else None)):
            self.latency_strip.set(key, f"{value:.1f} ms" if value is not None else None)
        return times

    def on_latency_complete(self, result):
        self.set_running(False)
        self.set_buttons_enabled(True)
        self.bar.setVisible(True)
        if result.get('error'):
            self.show_error({'error': _("Latency test error: {error}").format(error=result['error']), 'checks': []})
            return
        times = self.update_latency_strip()
        stopped = result.get('stopped')
        if times:
            avg = sum(times) / len(times)
            self.latency_chart.set_avg(avg)
            lost = [seq for seq, ms in self.latency_replies if ms is None]
            legend = _("ms per reply   - - avg {avg}").format(avg=f"{avg:.1f}")
            if lost:
                legend += _("   ¦ seq {seqs} lost").format(seqs=', '.join(map(str, lost[:5])))
            self.latency_legend.setText(legend)
            self.log += ["=" * 40, "LATENCY TEST RESULTS", "=" * 40, f"Host: {targets.get('internet_ping_host')}",
                         f"Average Latency: {avg:.2f} ms", f"Min Latency: {min(times):.2f} ms",
                         f"Max Latency: {max(times):.2f} ms",
                         f"Packet Loss: {len(lost) * 100 / len(self.latency_replies):.0f}%"]
        else:
            self.latency_legend.setText(_("No replies"))
        if stopped:
            self.log.append("Test stopped by user.")
        self.bar.setVisible(False)
        now = f"{datetime.now():%H:%M}"
        self.header.set_subtitle_parts(targets.get('internet_ping_host'),
                                       _("latency · stopped {time}").format(time=now) if stopped else
                                       _("latency · completed {time}").format(time=now))
        self.again_btn.setText(_("Run latency test again"))
        self.header.set_actions(self.full_btn, self.export_btn, self.again_btn)

    # ------------------------------------------------------------ export
    def export_log(self):
        lines = list(self.log)
        if self.result.get('download_speed') is not None and self.result.get('server'):
            server = self.result['server']
            lines += ["", "=" * 40, "SPEED TEST RESULTS", "=" * 40,
                      f"Download Speed: {self.result.get('download_speed')} Mbps",
                      f"Upload Speed: {self.result.get('upload_speed')} Mbps",
                      f"Ping: {self.result.get('ping')} ms",
                      f"Server: {server.get('name', 'Unknown')} ({server.get('sponsor', '')})",
                      f"Location: {server.get('country', '')}",
                      f"Distance: {server.get('distance', '')} km"]
            letter, headline, explanation = describe_bufferbloat(self.result.get('bufferbloat'))
            lines += [f"Bufferbloat: {letter + ' · ' if letter else ''}{headline}", f"  {explanation}"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.save_text(_("Save Log File"), f"speed_test_results_{timestamp}.txt", "\n".join(lines) + "\n")

    def cleanup(self):
        if self.ping_thread and self.ping_thread.isRunning():
            self.ping_thread.stop()
            finish_thread(self.ping_thread, 5000)
        if self.test_thread and self.test_thread.isRunning():
            self.test_thread.stop()
            finish_thread(self.test_thread, 10000)
