"""iPerf3: client against public or custom servers, and a built-in iperf3-compatible server."""
import re
import socket
import threading
from datetime import datetime

import psutil
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QAction
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QButtonGroup, QComboBox,
                             QSpinBox, QDoubleSpinBox, QTableWidgetItem, QApplication, QAbstractItemView, QHeaderView,
                             QSizePolicy)

from gui.app_settings import app_settings
from gui.pages.base import Page, finish_thread
from gui.recent import recent_store
from utils.i18n import _, N_, language
from utils import i18n
from gui.styles.modern_theme import Colors, mono_font, ui_font
from gui.widgets.charts import ThroughputChart, SpeedGauge
from gui.widgets.responsive import FlowLayout, ReflowRow
from gui.widgets.common import (Card, Label, LineInput, LogPane, EmptyPane, StatusDot, PulseDot, section_label,
                                button, link_button, hbox, make_table, clear_layout, set_prop, chip_group,
                                selected_key)
from network import iperf_servers
from network.iperf import IperfClient, IperfServer, DEFAULT_PORT

DIRECTIONS = [("download", N_("Download")), ("upload", N_("Upload")), ("both", N_("Both"))]
PROTOCOLS = [("tcp", "TCP"), ("udp", "UDP")]
RETRYABLE = ("busy", "refused", "reset", "closed by the other side", "did not respond")
# The same errors as messages of network/iperf.py (translated there); matched through their translation
RETRYABLE_MESSAGES = (
    N_("The server is busy running a test. Try again later or pick another server."),
    N_("the server is busy running a test. try again later"),
    N_("Connection refused by {host}:{port}. No iperf3 server is listening there."),
    N_("UDP port {port} on {host} refused the connection."),
    N_("the connection was closed by the other side"),
    N_("The server did not respond in time."),
)
# Words of operating system errors (they follow the system language, not ours)
RETRYABLE_SYSTEM_TR = ("sıfırlandı", "reddetti", "meşgul")


def is_retryable(error):
    """True when an iperf error is worth another port: English words, or the translated messages."""
    text = str(error).lower()
    if any(word in text for word in RETRYABLE):
        return True
    for msgid in RETRYABLE_MESSAGES:
        translated = _(msgid)
        if translated == msgid:
            continue
        for part in re.split(r"\{[^}]*\}", translated):
            part = part.strip().lower()
            if len(part) >= 6 and part in text:
                return True
    return language() == "tr" and any(word in text for word in RETRYABLE_SYSTEM_TR)
MAX_PORT_TRIES = 6


def iperf_command(host, port, direction, streams, duration, protocol="tcp", bitrate_mbps=10.0):
    """The equivalent iperf3 command line, shown so users learn the tool."""
    parts = ["iperf3", "-c", host or "<server>"]
    if port != DEFAULT_PORT:
        parts += ["-p", str(port)]
    if streams > 1:
        parts += ["-P", str(streams)]
    parts += ["-t", str(duration)]
    if protocol == "udp":
        parts += ["-u", "-b", f"{bitrate_mbps:g}M"]
    if direction == "download":
        parts.append("-R")
    return " ".join(parts)


class ClientThread(QThread):
    phase = Signal(str, int)           # direction, port
    interval = Signal(str, float, float)
    log = Signal(str)
    done = Signal(dict)

    def __init__(self, host, ports, directions, streams, duration, parent=None, protocol="tcp", bitrate_mbps=10.0):
        super().__init__(parent)
        self.host, self.ports, self.directions = host, list(ports), directions
        self.streams, self.duration = streams, duration
        self.protocol, self.bitrate_mbps = protocol, bitrate_mbps
        self.client = None
        self._stopped = False
        self._stop_event = threading.Event()

    def stop(self, force=False):
        """force=True also skips the result exchange of a running test (used when the app closes)."""
        self._stopped = True
        self._stop_event.set()
        if self.client:
            self.client.stop(force)

    def run(self):
        results = {'host': self.host, 'streams': self.streams, 'duration': self.duration, 'tests': {},
                   'protocol': self.protocol}
        if self.protocol == "udp":
            results['bitrate_mbps'] = self.bitrate_mbps
        port_index = 0
        for direction in self.directions:
            if self._stopped:
                break
            for attempt in range(min(MAX_PORT_TRIES, len(self.ports))):
                port = self.ports[(port_index + attempt) % len(self.ports)]
                self.phase.emit(direction, port)
                self.log.emit(f"$ {iperf_command(self.host, port, direction, self.streams, self.duration, self.protocol, self.bitrate_mbps)}")
                self.client = IperfClient(
                    self.host, port, duration=self.duration, parallel=self.streams,
                    reverse=direction == "download", udp=self.protocol == "udp",
                    bitrate=int(round(self.bitrate_mbps * 1_000_000)),
                    interval_callback=lambda s, d=direction: self.interval.emit(d, s['t'], s['mbps']),
                    log_callback=self.log.emit)
                if self._stopped:   # stop() came while the client was being created
                    self.client.stop()
                result = self.client.run()
                if not result['error']:
                    port_index = (port_index + attempt + 1) % len(self.ports)
                    break
                self.log.emit(_("Error: {error}").format(error=result['error']))
                retry = is_retryable(result['error']) and not self._stopped
                if not retry or len(self.ports) == 1 and attempt >= 1:
                    break
                self.log.emit(_("Trying the next port of this server…"))
                self._stop_event.wait(1.5)
            results['tests'][direction] = result
            if result['error'] and not self._stopped:
                break
            if direction != self.directions[-1]:
                self._stop_event.wait(1.5)   # public servers restart between tests
        results['stopped'] = self._stopped
        self.done.emit(results)


class ServerThread(QThread):
    event = Signal(str, object)

    def __init__(self, port, parent=None):
        super().__init__(parent)
        self.server = IperfServer(port=port, event_callback=self.event.emit)

    def run(self):
        self.server.serve_forever()

    def stop(self, force=False):
        self.server.stop()


class CommandLabel(Label):
    """Monospace command lines that never wrap; a line that does not fit is elided in the middle (so a
    trailing -R stays visible) and the full commands are shown in the tooltip.

    Mouse selection is off because it would copy the elided text; the context menu and the page's
    "Copy command" button always copy the full commands."""

    def __init__(self):
        super().__init__("", 11.5, color=Colors.TEXT_MUTED, mono=True)
        self.full_text = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setContextMenuPolicy(Qt.ActionsContextMenu)
        copy = QAction(_("Copy command"), self)
        copy.triggered.connect(lambda: QApplication.clipboard().setText(self.full_text))
        self.addAction(copy)

    def set_command(self, text):
        self.full_text = text
        self._elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def showEvent(self, event):
        super().showEvent(event)
        self._elide()   # the first set_command() runs before the layout has given the label a width

    def _elide(self):
        metrics = self.fontMetrics()
        # 2 px slack: at fractional scale factors the drawn text can be a pixel wider than measured
        width = max(self.contentsRect().width() - 2, 40)
        text = "\n".join(metrics.elidedText(line, Qt.ElideMiddle, width) for line in self.full_text.splitlines())
        if text != self.text():
            self.setText(text)
        self.setToolTip(self.full_text if text != self.full_text else "")


class ServerListThread(QThread):
    done = Signal(object)

    def run(self):
        try:
            self.done.emit(iperf_servers.refresh())
        except (OSError, ValueError) as e:
            self.done.emit(e)


def udp_summary_text(result):
    """Jitter and datagram loss of a UDP result, one line."""
    jitter = result.get('jitter_ms')
    return _("UDP · jitter {jitter} ms · lost {lost}/{total} datagrams ({percent}%)").format(
        jitter=f"{jitter:.3f}" if jitter is not None else "—", lost=result.get('lost_packets', 0),
        total=result.get('packets', 0), percent=f"{result.get('lost_percent', 0):.2f}")


class ResultCard(Card):
    def __init__(self, title, color):
        super().__init__(margins=(18, 14, 18, 14), spacing=4)
        self.setStyleSheet(f"QFrame[card=\"card\"] {{ border-top: 3px solid {color}; }}")
        self.value = Label("—", 34, 400, Colors.TEXT_FAINT, mono=True)
        self.body.addLayout(hbox(section_label(title, color, 11), "stretch", self.value,
                                 Label("Mbps", 12.5, color=Colors.TEXT_MUTED), spacing=8))
        self.detail = Label("", 11.5, color=Colors.TEXT_MUTED, mono=True)
        self.detail.setWordWrap(True)
        self.body.addWidget(self.detail)

    def set_result(self, result):
        if not result:
            self.value.setText("—")
            self.value.set_color(Colors.TEXT_FAINT)
            self.detail.setText(_("not run"))
            return
        if result.get('error'):
            self.value.setText("—")
            self.value.set_color(Colors.TEXT_FAINT)
            self.detail.setText(result['error'][:70])
            return
        value = result.get('receiver_mbps') or result.get('sender_mbps') or 0
        self.value.setText(f"{value:.1f}")
        self.value.set_color(Colors.TEXT_STRONG)
        gb = (result.get('received_bytes') or result.get('sent_bytes') or 0) / 1e9
        retrans = result.get('retransmits')
        extra = _(" · retr {count}").format(count=retrans) if retrans is not None else ""
        text = _("sender {mbps} · {gb} GB · port {port}").format(
            mbps=f"{result.get('sender_mbps', 0):.1f}", gb=f"{gb:.2f}", port=result.get('port')) + extra
        if result.get('protocol') == 'udp':
            text += "\n" + udp_summary_text(result)
        self.detail.setText(text)


class IperfPage(Page):
    def __init__(self):
        super().__init__(_("iPerf3"))
        self.settings = app_settings("Iperf")
        self.client_thread = None
        self.server_thread = None
        self.list_thread = None
        self.server_running = False
        self.client_running = False
        self.last_results = None

        self.tab_group = QButtonGroup(self)
        for index, text in enumerate((_("Client"), _("Server"))):
            tab = button(text, "tab", 47)
            tab.setCheckable(True)
            self.tab_group.addButton(tab, index)
            self.header.tabs.addWidget(tab)
        self.tab_group.idClicked.connect(lambda i: self.stack.setCurrentIndex(i))
        self.header.subtitle.setVisible(False)
        self.export_btn = button(_("Export"), "secondary")
        self.export_btn.clicked.connect(self.export_results)
        self.body.setContentsMargins(20, 14, 20, 16)

        self.stack = QStackedWidget()
        self.body.addWidget(self.stack, 1)
        self.stack.addWidget(self.build_client())
        self.stack.addWidget(self.build_server())
        self.tab_group.button(0).setChecked(True)
        self.load_servers(iperf_servers.load())

    # ================================================================ client
    def build_client(self):
        # Server list beside the test column; on a narrow (portrait) window the list goes on top
        page = ReflowRow(12)

        # Server list
        servers = Card(margins=(0, 0, 0, 0), spacing=0)
        head = QVBoxLayout()
        head.setContentsMargins(14, 12, 14, 10)
        head.setSpacing(8)
        self.list_title = section_label(_("Public servers"))
        self.refresh_link = link_button(_("Refresh list"))
        self.refresh_link.clicked.connect(self.refresh_servers)
        head.addLayout(hbox(self.list_title, "stretch", self.refresh_link))
        self.server_filter = LineInput(_("Filter city, country or provider"), height=30, mono=False)
        self.server_filter.textChanged.connect(self.filter_servers)
        self.region_combo = QComboBox()
        self.region_combo.setFont(ui_font(12))
        self.region_combo.setFixedHeight(30)
        self.region_combo.currentTextChanged.connect(self.filter_servers)
        head.addLayout(hbox(self.server_filter, self.region_combo, spacing=6))
        servers.body.addLayout(head)
        self.server_table = make_table([_("Location"), _("Provider"), "Gb/s"], stretch_column=0, row_height=40,
                                       embedded=True)
        self.server_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.server_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.server_table.setFocusPolicy(Qt.StrongFocus)
        self.server_table.horizontalHeader().resizeSection(1, 130)
        self.server_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.server_table.horizontalHeader().resizeSection(2, 66)
        self.server_table.itemSelectionChanged.connect(self.on_server_selected)
        self.server_table.cellDoubleClicked.connect(lambda *_: self.start_client())
        servers.body.addWidget(self.server_table, 1)
        self.list_source = Label("", 11, color=Colors.TEXT_MUTED)
        self.list_source.setWordWrap(True)
        self.list_source.setContentsMargins(14, 8, 14, 10)
        servers.body.addWidget(self.list_source)
        page.add(servers, width=410, stacked_height=360)

        right_panel = QWidget()
        right = QVBoxLayout(right_panel)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)

        # Test settings
        form = Card(margins=(14, 12, 14, 12), spacing=10)
        self.host_input = LineInput(_("host or IP"), height=34)
        self.host_input.setText(self.settings.value("host", "", type=str))
        self.port_input = LineInput("5201", height=34)
        self.port_input.setFixedWidth(128)
        self.port_input.setText(self.settings.value("ports", "5201", type=str))
        self.port_input.setToolTip(_("A port or a range such as 5201-5209. Busy ports are skipped."))
        for field in (self.host_input, self.port_input):
            field.textChanged.connect(self.update_command)
        self.host_input.returnPressed.connect(self.start_client)
        self.direction_group, direction_row = chip_group(self, [(key, _(text)) for key, text in DIRECTIONS], "both")
        self.direction_group.buttonClicked.connect(self.update_command)
        saved_protocol = self.settings.value("protocol", "tcp", type=str)
        self.protocol_group, protocol_row = chip_group(self, PROTOCOLS, saved_protocol if saved_protocol == "udp" else "tcp")
        self.protocol_group.buttonClicked.connect(self.on_protocol_changed)
        self.bitrate_input = QDoubleSpinBox()
        self.bitrate_input.setRange(0.1, 1000.0)
        self.bitrate_input.setDecimals(1)
        self.bitrate_input.setSingleStep(1.0)
        self.bitrate_input.setSuffix(" Mbit/s")
        self.bitrate_input.setFont(mono_font(12.5))
        self.bitrate_input.setFixedSize(130, 30)
        self.bitrate_input.setKeyboardTracking(False)
        self.bitrate_input.setToolTip(_("Target rate of each stream, sent evenly spread (iperf3 -b)."))
        try:
            self.bitrate_input.setValue(float(self.settings.value("bitrate", 10.0)))
        except (TypeError, ValueError):
            self.bitrate_input.setValue(10.0)
        self.bitrate_input.valueChanged.connect(self.update_command)
        self.bitrate_label = Label(_("Bitrate"), 12, color=Colors.TEXT_MUTED)
        self.streams_combo = QComboBox()
        self.streams_combo.addItems(["1", "2", "4", "8", "16"])
        self.streams_combo.setCurrentText("4")
        self.duration_combo = QComboBox()
        self.duration_combo.addItems(["5 s", "10 s", "20 s", "30 s", "60 s"])
        self.duration_combo.setCurrentText("10 s")
        for combo in (self.streams_combo, self.duration_combo):
            combo.setFont(ui_font(12))
            combo.setFixedSize(80, 30)
            combo.currentTextChanged.connect(self.update_command)
        self.run_btn = button(_("Run test"), "primary", 34)
        self.run_btn.clicked.connect(self.start_client)
        self.stop_btn = button(_("Stop"), "stop", 34)
        self.stop_btn.clicked.connect(self.stop_client)
        self.stop_btn.setVisible(False)
        # Two rows so the controls never get squeezed below their size in the narrow column
        form.body.addLayout(hbox(Label(_("Server"), 12, color=Colors.TEXT_MUTED), self.host_input, 6,
                                 Label(_("Port"), 12, color=Colors.TEXT_MUTED), self.port_input, 6,
                                 self.run_btn, self.stop_btn, spacing=8))
        # Each label stays with its control; the groups wrap onto more lines when the column is narrow
        options_host = QWidget()
        options = FlowLayout(options_host, spacing=18, line_spacing=10)
        self.bitrate_box = QWidget()
        for widget, layout_items in (
                (QWidget(), (Label(_("Direction"), 12, color=Colors.TEXT_MUTED), direction_row)),
                (QWidget(), (Label(_("Protocol"), 12, color=Colors.TEXT_MUTED), protocol_row)),
                (QWidget(), (Label(_("Streams"), 12, color=Colors.TEXT_MUTED), self.streams_combo)),
                (QWidget(), (Label(_("Duration"), 12, color=Colors.TEXT_MUTED), self.duration_combo)),
                (self.bitrate_box, (self.bitrate_label, self.bitrate_input))):
            widget.setLayout(hbox(*layout_items, spacing=6))
            options.addWidget(widget)
        form.body.addWidget(options_host)
        for widget in (self.bitrate_box, self.bitrate_label, self.bitrate_input):
            widget.setVisible(saved_protocol == "udp")
        # The commands get their own full-width row so arguments are never split across lines
        self.command_label = CommandLabel()
        copy_cmd = link_button(_("Copy command"))
        copy_cmd.clicked.connect(lambda: QApplication.clipboard().setText(self.command_text))
        terminal_label = Label(_("Same test in a terminal:"), 11.5, color=Colors.TEXT_MUTED)
        form.body.addLayout(hbox(terminal_label, "stretch", copy_cmd, spacing=6))
        form.body.addWidget(self.command_label)
        right.addWidget(form)

        # Results area
        self.client_views = QStackedWidget()
        self.client_empty = EmptyPane(_("Pick a server and run a test"),
                                      _("Download measures server → you (iperf3 -R), upload measures you → server. "
                                        "Several streams fill fast links better. Public servers allow one test at a "
                                        "time; busy ports are skipped automatically."))
        self.client_views.addWidget(self.client_empty)

        live = ReflowRow(12)
        gauge_card = Card(margins=(8, 8, 8, 8))
        self.gauge = SpeedGauge()
        gauge_card.body.addWidget(self.gauge, 1)
        live.add(gauge_card, width=270, stacked_height=280)
        chart_card = Card(margins=(16, 12, 16, 10))
        self.live_title = section_label(_("Throughput"))
        chart_card.body.addWidget(self.live_title)
        self.live_chart = ThroughputChart(Colors.SERIES_DOWN)
        chart_card.body.addWidget(self.live_chart, 1)
        live.add(chart_card, 1, stacked_height=240)
        self.client_views.addWidget(live)
        self.live_view = live

        done = QWidget()
        dl = QVBoxLayout(done)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(12)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.download_card = ResultCard(_("Download"), Colors.SERIES_DOWN)
        self.upload_card = ResultCard(_("Upload"), Colors.SERIES_UP)
        cards.addWidget(self.download_card, 1)
        cards.addWidget(self.upload_card, 1)
        dl.addLayout(cards)
        charts = QHBoxLayout()
        charts.setSpacing(12)
        self.download_chart = ThroughputChart(Colors.SERIES_DOWN)
        self.upload_chart = ThroughputChart(Colors.SERIES_UP)
        for title, chart in ((_("Download · Mbps per second"), self.download_chart),
                             (_("Upload · Mbps per second"), self.upload_chart)):
            card = Card(margins=(16, 12, 16, 10))
            card.body.addWidget(section_label(title))
            card.body.addWidget(chart, 1)
            charts.addWidget(card, 1)
        dl.addLayout(charts, 1)
        self.client_views.addWidget(done)
        self.done_view = done
        right.addWidget(self.client_views, 1)

        self.client_log = LogPane(_("Log"))
        self.client_log.setFixedHeight(150)
        right.addWidget(self.client_log)
        page.add(right_panel, 1)
        self.update_command()
        return page

    # ---- server list
    def load_servers(self, data):
        self.servers = data.get("servers", [])
        regions = sorted({s['continent'] for s in self.servers if s['continent']})
        current = self.region_combo.currentText()
        self.region_combo.blockSignals(True)
        self.region_combo.clear()
        self.region_combo.addItems([_("All regions")] + regions)
        if current and self.region_combo.findText(current) >= 0:
            self.region_combo.setCurrentText(current)
        elif "Europe" in regions:
            self.region_combo.setCurrentText("Europe")
        self.region_combo.blockSignals(False)

        table = self.server_table
        table.setRowCount(len(self.servers))
        for row, server in enumerate(self.servers):
            location = QTableWidgetItem(f"{server['site']}, {server['country']}")
            location.setFont(ui_font(12.5, 500))
            location.setForeground(QColor(Colors.TEXT_STRONG))
            location.setToolTip(f"{server['host']}  ports {server['ports']}")
            location.setData(Qt.UserRole, row)
            provider = QTableWidgetItem(server['provider'])
            provider.setFont(ui_font(12))
            provider.setForeground(QColor(Colors.TEXT))
            speed = QTableWidgetItem(server['gbps'] or "—")
            speed.setFont(mono_font(11.5))
            speed.setForeground(QColor(Colors.TEXT_MUTED))
            for column, item in enumerate((location, provider, speed)):
                table.setItem(row, column, item)
        self.list_source.setText(_("{count} servers · updated {date} · from iperf3serverlist.net by R0GGER (MIT). "
                                   "Availability changes often.").format(count=len(self.servers),
                                                                         date=data.get('fetched', '?')))
        self.filter_servers()

    def filter_servers(self, *_args):
        needle = self.server_filter.text().strip().lower()
        region = self.region_combo.currentText()
        shown = 0
        for row, server in enumerate(self.servers):
            haystack = " ".join((server['site'], server['country'], server['provider'], server['host'])).lower()
            visible = (region in ("", _("All regions")) or server['continent'] == region) and needle in haystack
            self.server_table.setRowHidden(row, not visible)
            shown += visible
        self.list_title.setText(_("PUBLIC SERVERS · {count}").format(count=shown))

    def on_server_selected(self):
        rows = self.server_table.selectionModel().selectedRows()
        if not rows:
            return
        server = self.servers[rows[0].row()]
        self.host_input.setText(server['host'])
        self.port_input.setText(server['ports'])

    def refresh_servers(self):
        if self.list_thread and self.list_thread.isRunning():
            return
        self.refresh_link.setText(_("Refreshing…"))
        self.list_thread = ServerListThread(self)
        self.list_thread.done.connect(self.on_servers_refreshed)
        self.list_thread.start()

    def on_servers_refreshed(self, result):
        self.refresh_link.setText(_("Refresh list"))
        if isinstance(result, Exception):
            self.client_log.append_line(_("Could not refresh the server list: {error}").format(error=result), Colors.RED)
            return
        self.load_servers(result)
        self.client_log.append_line(_("Server list updated: {count} servers.").format(count=len(result['servers'])), Colors.GREEN)

    # ---- client run
    def test_settings(self):
        host = self.host_input.text().strip()
        ports = iperf_servers.parse_ports(self.port_input.text())
        direction = selected_key(self.direction_group) or "both"
        streams = int(self.streams_combo.currentText())
        duration = int(self.duration_combo.currentText().split()[0])
        return host, ports, direction, streams, duration

    def udp_settings(self):
        """('udp' or 'tcp', target Mbit/s)."""
        return selected_key(self.protocol_group) or "tcp", self.bitrate_input.value()

    def on_protocol_changed(self, *_args):
        udp = self.udp_settings()[0] == "udp"
        for widget in (self.bitrate_box, self.bitrate_label, self.bitrate_input):
            widget.setVisible(udp)
        self.update_command()

    def update_command(self, *_):
        host, ports, direction, streams, duration = self.test_settings()
        protocol, bitrate = self.udp_settings()
        if direction == "both":
            text = (iperf_command(host, ports[0], "download", streams, duration, protocol, bitrate) + "\n"
                    + iperf_command(host, ports[0], "upload", streams, duration, protocol, bitrate))
        else:
            text = iperf_command(host, ports[0], direction, streams, duration, protocol, bitrate)
        self.command_text = text
        self.command_label.set_command(text)

    def start_client(self):
        if self.client_running:
            return
        host, ports, direction, streams, duration = self.test_settings()
        if not host:
            self.host_input.set_error(True)
            return
        self.settings.setValue("host", host)
        self.settings.setValue("ports", self.port_input.text().strip())
        protocol, bitrate = self.udp_settings()
        self.settings.setValue("protocol", protocol)
        self.settings.setValue("bitrate", bitrate)
        directions = ["download", "upload"] if direction == "both" else [direction]
        self.client_running = True
        self.update_running()
        self.run_btn.setVisible(False)
        self.stop_btn.setVisible(True)
        self.header.set_actions()
        self.samples = {"download": [], "upload": []}
        self.client_log.clear()
        self.live_chart.reset()
        self.gauge.set_value(None, Colors.BLUE, "", "Mbps")
        self.client_views.setCurrentWidget(self.live_view)
        self.client_thread = ClientThread(host, ports, directions, streams, duration, self, protocol, bitrate)
        self.client_thread.phase.connect(self.on_phase)
        self.client_thread.interval.connect(self.on_interval)
        self.client_thread.log.connect(self.client_log.append_line)
        self.client_thread.done.connect(self.on_client_done)
        self.client_thread.start()

    def on_phase(self, direction, port):
        color = Colors.SERIES_DOWN if direction == "download" else Colors.SERIES_UP
        self.samples[direction] = []
        self.live_chart.reset(color)
        self.live_title.setText(f"{i18n.upper(_(direction.capitalize()))} · {self.host_input.text().strip()}:{port}")
        self.gauge.set_value(None, color, _(direction.capitalize()), "Mbps ↓" if direction == "download" else "Mbps ↑")

    def on_interval(self, direction, seconds, value):
        self.samples[direction].append((seconds, value))
        self.live_chart.add(seconds, value)
        color = Colors.SERIES_DOWN if direction == "download" else Colors.SERIES_UP
        self.gauge.set_value(value, color)

    def stop_client(self):
        if self.client_thread and self.client_thread.isRunning():
            self.stop_btn.setEnabled(False)
            self.stop_btn.setText(_("Stopping…"))
            self.client_thread.stop()

    def on_client_done(self, results):
        self.client_running = False
        self.update_running()
        self.run_btn.setVisible(True)
        self.stop_btn.setVisible(False)
        self.stop_btn.setEnabled(True)
        self.stop_btn.setText(_("Stop"))
        results['samples'] = self.samples
        results['completed'] = datetime.now().isoformat(timespec='seconds')
        self.show_client_results(results)
        tests = results['tests']
        ok = {d: r for d, r in tests.items() if not r.get('error')}
        if ok:
            parts = [f"{'↓' if d == 'download' else '↑'} {(r.get('receiver_mbps') or r.get('sender_mbps') or 0):.0f}"
                     for d, r in ok.items()]
            recent_store().add('iperf', results['host'],
                               " · ".join(parts) + " Mbps" + (" UDP" if results.get('protocol') == 'udp' else ""), results)

    def show_client_results(self, results):
        self.last_results = results
        tests = results.get('tests', {})
        self.download_card.set_result(tests.get('download'))
        self.upload_card.set_result(tests.get('upload'))
        samples = results.get('samples', {})
        self.download_chart.set_samples(samples.get('download', []))
        self.upload_chart.set_samples(samples.get('upload', []))
        for direction, result in tests.items():
            if not result.get('error'):
                self.client_log.append_line(
                    f"{direction.capitalize()}: receiver {result.get('receiver_mbps') or 0:.1f} Mbps, "
                    f"sender {result.get('sender_mbps') or 0:.1f} Mbps ({result.get('parallel')} streams, "
                    f"{result.get('duration')} s)", Colors.GREEN)
                if result.get('protocol') == 'udp':
                    self.client_log.append_line(udp_summary_text(result), Colors.GREEN)
        self.client_views.setCurrentWidget(self.done_view)
        self.header.set_actions(self.export_btn)

    def handle_request(self, payload):
        if payload.get('open') and not self.client_running:
            entry = recent_store().get(payload['open'])
            if entry:
                self.tab_group.button(0).setChecked(True)
                self.stack.setCurrentIndex(0)
                self.host_input.setText(entry['target'])
                self.client_log.clear()
                self.show_client_results(entry.get('data', {}))

    def export_results(self):
        results = self.last_results or {}
        lines = [f"iPerf3 {str(results.get('protocol', 'tcp')).upper()} test against {results.get('host', '')}",
                 f"Completed: {results.get('completed', '')}",
                 f"Streams: {results.get('streams')}  Duration: {results.get('duration')} s", ""]
        for direction, result in results.get('tests', {}).items():
            lines.append(f"[{direction}] port {result.get('port')}")
            if result.get('error'):
                lines.append(f"  Error: {result['error']}")
                continue
            lines.append(f"  Receiver: {result.get('receiver_mbps')} Mbps   Sender: {result.get('sender_mbps')} Mbps")
            lines.append(f"  Bytes received: {result.get('received_bytes')}   Bytes sent: {result.get('sent_bytes')}")
            if result.get('protocol') == 'udp':
                lines.append(f"  UDP: jitter {result.get('jitter_ms')} ms, lost {result.get('lost_packets')}"
                             f"/{result.get('packets')} datagrams ({result.get('lost_percent')} %), "
                             f"target {result.get('bitrate_mbps')} Mbit/s per stream")
            for sample in result.get('intervals', []):
                lines.append(f"  {sample['t']:>6.1f} s  {sample['mbps']:>9.1f} Mbps")
        lines += ["", "Log:", self.client_log.plain_text()]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.save_text(_("Save Log File"), f"iperf_results_{timestamp}.txt", "\n".join(lines) + "\n")

    # ================================================================ server
    def build_server(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        control = Card(margins=(14, 12, 14, 12))
        self.server_port = QSpinBox()
        self.server_port.setRange(1, 65535)
        self.server_port.setValue(DEFAULT_PORT)
        self.server_port.setFont(mono_font(12.5))
        self.server_port.setFixedSize(100, 32)
        self.server_port.setButtonSymbols(QSpinBox.NoButtons)
        self.server_port.valueChanged.connect(self.update_connect_help)
        self.server_status_dot = StatusDot(Colors.TEXT_FAINT, 8)
        self.server_pulse = PulseDot(Colors.GREEN, 8)
        self.server_pulse.setVisible(False)
        self.server_status = Label(_("Server is stopped"), 12.5, 500, Colors.TEXT_MUTED)
        self.server_btn = button(_("Start server"), "primary", 32)
        self.server_btn.clicked.connect(self.toggle_server)
        control.body.addLayout(hbox(Label(_("Listen on TCP port"), 12, color=Colors.TEXT_MUTED), self.server_port, 14,
                                    self.server_status_dot, self.server_pulse, self.server_status, "stretch",
                                    self.server_btn, spacing=8))
        layout.addWidget(control)

        # Help beside the live chart; stacked on a narrow (portrait) window
        row = ReflowRow(12)
        help_card = Card(margins=(16, 12, 16, 12), spacing=8)
        help_card.body.addWidget(section_label(_("Connect from another device")))
        self.connect_rows = QVBoxLayout()
        self.connect_rows.setSpacing(6)
        help_card.body.addLayout(self.connect_rows)
        note = Label(_("Run one of these commands on the other device (iperf3 or this app). Without -R the other "
                      "device uploads to this one; with -R this computer sends. If nothing connects, allow the "
                      "port in your firewall, e.g. sudo firewall-cmd --add-port=5201/tcp"), 11.5,
                     color=Colors.TEXT_MUTED)
        note.setWordWrap(True)
        help_card.body.addWidget(note)
        udp_note = Label(_("UDP tests use the same port number: add -u -b 10M to the command."), 11.5,
                         color=Colors.TEXT_MUTED)
        udp_note.setWordWrap(True)
        help_card.body.addWidget(udp_note)
        help_card.body.addStretch(1)
        row.add(help_card, width=470)

        live_card = Card(margins=(16, 12, 16, 10))
        self.server_live_title = section_label(_("Live throughput"))
        live_card.body.addWidget(self.server_live_title)
        self.server_chart = ThroughputChart(Colors.SERIES_DOWN)
        live_card.body.addWidget(self.server_chart, 1)
        row.add(live_card, 1, stacked_height=240)
        layout.addWidget(row, 1)

        self.session_table = make_table([_("Time"), _("Client"), _("Protocol"), _("Direction"), _("Streams"), "Mbps"],
                                        stretch_column=3)
        for column, width in ((0, 100), (1, 220), (2, 90), (4, 90), (5, 120)):
            self.session_table.horizontalHeader().resizeSection(column, width)
        self.session_table.setFixedHeight(150)
        layout.addWidget(self.session_table)
        self.server_log = LogPane(_("Server log"))
        self.server_log.setFixedHeight(130)
        layout.addWidget(self.server_log)
        self.update_connect_help()
        return page

    def local_addresses(self):
        addresses = []
        for name, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if addr.family == socket.AF_INET and not addr.address.startswith(("127.", "169.254")):
                    addresses.append((name, addr.address))
        return addresses

    def update_connect_help(self, *_args):
        clear_layout(self.connect_rows)
        port = self.server_port.value()
        port_part = f" -p {port}" if port != DEFAULT_PORT else ""
        addresses = self.local_addresses() or [("", _("<this computer's IP>"))]
        for name, address in addresses[:3]:
            for suffix in ("", " -R"):
                command = f"iperf3 -c {address}{port_part}{suffix}"
                label = Label(command, 12, color=Colors.TEXT_STRONG, mono=True)
                label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                copy = link_button(_("Copy"))
                copy.clicked.connect(lambda _=False, c=command: QApplication.clipboard().setText(c))
                self.connect_rows.addLayout(hbox(label, "stretch", Label(name, 11, color=Colors.TEXT_MUTED,
                                                                         mono=True), copy, spacing=8))

    def toggle_server(self):
        if self.server_running:
            self.server_btn.setEnabled(False)
            self.server_btn.setText(_("Stopping…"))
            self.server_thread.stop()
            return
        self.server_thread = ServerThread(self.server_port.value(), self)
        self.server_thread.event.connect(self.on_server_event)
        self.server_running = True
        self.server_port.setEnabled(False)
        self.server_btn.setText(_("Stop server"))
        set_prop(self.server_btn, "variant", "stop")
        self.update_running()
        self.server_thread.start()

    def on_server_event(self, kind, data):
        if kind == 'listening':
            self.server_status.setText(_("Listening on port {port} · waiting for a client").format(port=data['port']))
            self.server_status.set_color(Colors.GREEN)
            self.server_status_dot.setVisible(False)
            self.server_pulse.setVisible(True)
            self.server_log.append_line(_("Server listening on TCP port {port}").format(port=data['port']), Colors.GREEN)
        elif kind == 'client':
            direction = _("this computer sends (-R)") if data['reverse'] else _("client sends")
            self.server_status.setText(_("Testing with {address}").format(address=data['address']))
            self.server_chart.reset(Colors.SERIES_DOWN if data['reverse'] else Colors.SERIES_UP)
            self.server_live_title.setText(_("LIVE · {address} · {direction}").format(address=data['address'], direction=direction))
            self.server_log.append_line(_("Accepted {address}: {streams} stream(s), {seconds} s, {direction}. Client: {version}").format(
                address=data['address'], streams=data['parallel'], seconds=f"{data['duration']:.0f}",
                direction=direction, version=data['version']))
        elif kind == 'interval':
            self.server_chart.add(data['t'], data['mbps'])
        elif kind == 'result':
            self.session_table.insertRow(0)
            values = (datetime.now().strftime("%H:%M:%S"), data['address'], str(data.get('protocol', 'tcp')).upper(),
                      data['direction'], str(data['parallel']), f"{data['local_mbps']:.1f}")
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFont(mono_font(12) if column != 3 else ui_font(12.5))
                item.setForeground(QColor(Colors.TEXT_STRONG if column == 5 else Colors.TEXT))
                self.session_table.setItem(0, column, item)
            self.server_status.setText(_("Listening on port {port} · waiting for a client").format(port=self.server_port.value()))
            self.server_log.append_line(_("Finished with {address}: {mbps} Mbps over {seconds} s").format(
                address=data['address'], mbps=f"{data['local_mbps']:.1f}", seconds=f"{data['seconds']:.1f}"), Colors.GREEN)
            if data.get('protocol') == 'udp':
                self.server_log.append_line(udp_summary_text(data), Colors.GREEN)
        elif kind == 'error':
            self.server_log.append_line(str(data), Colors.RED)
            if not self.server_thread or not self.server_thread.server.listener:
                self.server_status.setText(str(data))
                self.server_status.set_color(Colors.RED)
        elif kind == 'stopped':
            self.server_running = False
            self.update_running()
            self.server_port.setEnabled(True)
            self.server_btn.setEnabled(True)
            self.server_btn.setText(_("Start server"))
            set_prop(self.server_btn, "variant", "primary")
            self.server_pulse.setVisible(False)
            self.server_status_dot.setVisible(True)
            if "Could not" not in self.server_status.text():
                self.server_status.setText(_("Server is stopped"))
                self.server_status.set_color(Colors.TEXT_MUTED)
            self.server_log.append_line(_("Server stopped."), Colors.TEXT_MUTED)

    # ================================================================ shared
    def update_running(self):
        self.set_running(self.client_running or self.server_running)

    def cleanup(self):
        for thread in (self.client_thread, self.server_thread):
            if thread and thread.isRunning():
                thread.stop(force=True)
                # Both stop within a second; only a DNS lookup cannot be interrupted, and then the
                # thread is detached instead of blocking the exit
                finish_thread(thread, 3000)
        finish_thread(self.list_thread, 3000)
