"""Dashboard: connection path, issues, gateway latency, last speed test, adapters, quick actions."""
import logging
import statistics
import time
from datetime import datetime

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QHBoxLayout, QVBoxLayout, QWidget, QFrame, QComboBox,
                             QMessageBox, QApplication)

from gui.file_actions import open_local_file
from gui.file_dialogs import get_save_file_name
from gui.pages.base import Page, finish_thread
from gui.workers import FuncThread
from utils.i18n import _
from utils import i18n
from gui.recent import recent_store, KIND_TITLES
from gui.styles.modern_theme import Colors, ui_font
from gui.widgets.charts import ConnectionPath, Sparkline
from gui.widgets.responsive import ElidedLabel, ReflowRow
from gui.widgets.common import (Card, Label, section_label, button, link_button, hbox, clear_layout,
                                StatusDot, relative_time)
from network.detector import NetworkDetector
from network.reporting import ReportGenerator
from network.system_tools import SystemTools

REFRESH_MS = 10_000
GATEWAY_PING_INTERVAL = 2.0   # seconds; 300 samples = 10 minutes


def adapter_state(ipv4):
    """('active' | 'apipa' | 'inactive') with the existing active/APIPA rules."""
    if ipv4.startswith('169.254'):
        return 'apipa'
    if ipv4 != 'N/A' and not ipv4.startswith('127.') and not ipv4.startswith('169.'):
        return 'active'
    return 'inactive'


class NetworkInfoThread(QThread):
    info_ready = Signal(dict)

    def run(self):
        detector = NetworkDetector()
        try:
            info = detector.get_network_info()
            info['diagnostics'] = detector.detect_network_issues(info)
            info['path'] = detector.probe_connection_path(info)
            info['primary'] = detector.get_primary_interface()
            self.info_ready.emit(info)
        except Exception as e:
            logging.error(f"NetworkInfoThread.run - Error: {e}")
            self.info_ready.emit({"error": str(e)})


class GatewayPinger(QThread):
    """Pings the gateway every 2 s while the Dashboard is visible."""
    sample = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.gateway = None
        self._active = False
        self.detector = NetworkDetector()

    def run(self):
        self._active = True
        while self._active:
            started = time.monotonic()
            if self.gateway:
                try:
                    ms = self.detector._ping_time(self.gateway, timeout=1)
                except Exception:
                    # Report "no reply" and keep the loop alive instead of ending the thread
                    logging.getLogger(__name__).exception("Gateway ping failed")
                    ms = None
                self.sample.emit(ms)
            while self._active and time.monotonic() - started < GATEWAY_PING_INTERVAL:
                self.msleep(100)

    def stop(self):
        self._active = False


class TaskThread(FuncThread):
    """Runs a callable off the GUI thread (quick actions, reports); a failure is delivered through `done` as the exception."""

    def __init__(self, func, parent=None):
        super().__init__(func, parent)
        self.failed.connect(lambda _message: self.done.emit(self.error))


class DashboardPage(Page):
    overall_status = Signal(str, str, str)   # online/local/offline, iface, ip
    issues_changed = Signal(int)

    def __init__(self):
        super().__init__(_("Dashboard"), "…", scroll=True)
        self.system_tools = SystemTools()
        self.info_thread = None
        self.task_thread = None
        self.issues = []
        self.hostname = ""

        self.refresh_btn = button(_("Refresh"), "secondary")
        self.refresh_btn.clicked.connect(self.refresh_info)
        self.report_btn = button(_("Generate report"), "primary")
        self.report_btn.clicked.connect(self.generate_report)
        self.history_btn = button(_("History"), "secondary")
        self.history_btn.clicked.connect(lambda: self.navigate.emit('history', {}))
        self.header.set_actions(self.history_btn, self.refresh_btn, self.report_btn)

        # One column of blocks; the two-card rows sit side by side when they fit and stack on a narrow
        # (portrait) window
        grid = QVBoxLayout()
        grid.setSpacing(12)
        self.body.addLayout(grid)
        self.body.addStretch(1)
        self.top_row = ReflowRow(12)
        self.middle_row = ReflowRow(12)

        # Connection path
        path_card = Card(margins=(20, 14, 20, 14))
        self.path = ConnectionPath()
        path_card.body.addWidget(self.path)
        grid.addWidget(path_card)

        # Issues
        self.issues_card = Card("issues", margins=(0, 0, 0, 0), spacing=0)
        self.issues_title = section_label("", Colors.RED)
        title_row = QWidget()
        title_row.setLayout(hbox(self.issues_title, margins=(16, 12, 16, 10)))
        self.issues_card.body.addWidget(title_row)
        self.issues_rows = QVBoxLayout()
        self.issues_rows.setSpacing(0)
        self.issues_card.body.addLayout(self.issues_rows)
        self.issues_card.setVisible(False)
        grid.addWidget(self.issues_card)

        # Gateway latency
        latency_card = Card(margins=(16, 14, 16, 12))
        self.latency_now = Label("—", 12.5, 500, Colors.TEXT_STRONG, mono=True)
        self.latency_stats = Label("", 11, color=Colors.TEXT_MUTED, mono=True)
        latency_card.body.addLayout(hbox(section_label(_("Gateway latency · last 10 min")), "stretch",
                                         self.latency_now, self.latency_stats))
        self.sparkline = Sparkline(capacity=int(600 / GATEWAY_PING_INTERVAL))
        latency_card.body.addWidget(self.sparkline, 1)
        self.top_row.add(latency_card, 7)

        # Last speed test
        speed_card = Card(margins=(16, 14, 16, 14))
        self.speed_title = section_label(_("Last speed test"))
        run_link = link_button(_("Run"))
        run_link.clicked.connect(lambda: self.navigate.emit('speed', {'action': 'run'}))
        speed_card.body.addLayout(hbox(self.speed_title, "stretch", run_link))
        self.speed_values = QHBoxLayout()
        self.speed_values.setSpacing(12)
        speed_card.body.addLayout(self.speed_values)
        speed_card.body.addStretch(1)
        self.top_row.add(speed_card, 5)
        grid.addWidget(self.top_row)

        # Adapters
        adapters_card = Card(margins=(0, 0, 0, 0), spacing=0)
        adapters_head = QWidget()
        adapters_head.setLayout(hbox(section_label(_("Adapters")), margins=(16, 12, 16, 10)))
        adapters_card.body.addWidget(adapters_head)
        self.adapter_rows = QVBoxLayout()
        self.adapter_rows.setSpacing(0)
        adapters_card.body.addLayout(self.adapter_rows)
        adapters_card.body.addStretch(1)
        self.middle_row.add(adapters_card, 7)

        # Quick actions
        actions_card = Card(margins=(16, 14, 16, 14))
        actions_card.body.addWidget(section_label(_("Quick actions")))
        self.adapter_combo = QComboBox()
        self.adapter_combo.setFixedHeight(32)
        self.adapter_combo.setFont(ui_font(12.5))
        self.adapter_combo.addItem(_("All adapters"))
        self.adapter_combo.setToolTip(_("Select target adapter for IP operations"))
        actions_card.body.addWidget(self.adapter_combo)
        self.btn_renew = button(_("Renew IP"), "ghost", 30)
        self.btn_flush = button(_("Flush DNS"), "ghost", 30)
        self.btn_release = button(_("Release IP"), "ghost", 30)
        self.btn_renew.clicked.connect(lambda: self.run_quick_action("renew_ip"))
        self.btn_flush.clicked.connect(lambda: self.run_quick_action("flush_dns"))
        self.btn_release.clicked.connect(lambda: self.run_quick_action("release_ip"))
        row = hbox(self.btn_renew, self.btn_flush, self.btn_release, spacing=6)
        for i in range(3):
            row.setStretch(i, 1)
        actions_card.body.addLayout(row)
        actions_card.body.addWidget(Label(self.system_tools.privilege_note(), 11.5, color=Colors.TEXT_MUTED))
        actions_card.body.addStretch(1)
        self.middle_row.add(actions_card, 5)
        grid.addWidget(self.middle_row)

        # Recent tests
        recent_card = Card(margins=(0, 0, 0, 0), spacing=0)
        recent_head = QWidget()
        recent_head.setLayout(hbox(section_label(_("Recent tests")), margins=(16, 12, 16, 10)))
        recent_card.body.addWidget(recent_head)
        self.recent_rows = QVBoxLayout()
        self.recent_rows.setSpacing(0)
        recent_card.body.addLayout(self.recent_rows)
        grid.addWidget(recent_card)

        # Timers and threads
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_info)
        self.timer.start(REFRESH_MS)
        self.ago_timer = QTimer(self)
        self.ago_timer.timeout.connect(self.update_recent)
        self.ago_timer.start(60_000)
        self.pinger = GatewayPinger(self)
        self.pinger.sample.connect(self.on_gateway_sample)

        recent_store().changed.connect(self.update_recent)
        recent_store().changed.connect(self.update_last_speed)
        self.update_recent()
        self.update_last_speed()
        self.refresh_info()

    # ------------------------------------------------------------ lifecycle
    def showEvent(self, event):
        super().showEvent(event)
        pinger = getattr(self, "pinger", None)
        if pinger is not None and not pinger.isRunning():
            pinger.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        pinger = getattr(self, "pinger", None)
        if pinger is not None:
            pinger.stop()

    def cleanup(self):
        for name in ("timer", "ago_timer"):
            timer = getattr(self, name, None)
            if timer is not None:
                timer.stop()
        pinger = getattr(self, "pinger", None)
        if pinger is not None:
            pinger.stop()
            finish_thread(pinger, 3000)
        finish_thread(getattr(self, "info_thread", None), 3000)   # read-only lookups, safe to abandon
        finish_thread(getattr(self, "task_thread", None), 10000)  # may be writing a report

    # ------------------------------------------------------------ refresh
    def refresh_info(self):
        if self.info_thread and self.info_thread.isRunning():
            return  # a refresh is already in flight
        self.info_thread = NetworkInfoThread(self)
        self.info_thread.info_ready.connect(self.update_ui)
        self.info_thread.start()

    def update_ui(self, info):
        if info.get('error'):
            self.header.set_subtitle(_("Error: {error}").format(error=info['error']))
            self.overall_status.emit("offline", "", "")
            return

        self.hostname = info.get('hostname', '')
        self.header.set_subtitle(_("{host} · auto-refresh 10 s").format(host=self.hostname))
        gateways = [g for g in info.get('gateway', []) if g not in ('N/A', '0.0.0.0')]
        self.pinger.gateway = gateways[0] if gateways else None

        nodes = info.get('path', [])
        if nodes:
            self.path.set_nodes(nodes)

        self.update_issues(info)
        self.update_adapters(info)

        connections = info.get('connections', [])
        internet = next((c['status'] for c in connections if c['description'] == 'Internet Connection'), '')
        local = next((c['status'] for c in connections if c['description'] == 'Local Network'), '')
        status = "online" if internet == 'Connected' else "local" if local == 'Connected' else "offline"
        iface, ip = info.get('primary') or ("", None)
        self.overall_status.emit(status, iface or "", ip or "")

    # ------------------------------------------------------------ issues
    def update_issues(self, info):
        diagnostics = info.get('diagnostics', {})
        self.issues = diagnostics.get('issues', [])
        clear_layout(self.issues_rows)
        self.issues_card.setVisible(bool(self.issues))
        count = len(self.issues)
        self.issues_title.setText((_("{count} ISSUE") if count == 1 else _("{count} ISSUES")).format(count=count))
        self.issues_changed.emit(count)
        dns = [d for d in info.get('dns', []) if d != 'N/A']

        for issue in self.issues:
            kind = issue.get('type')
            critical = issue.get('severity') == 'critical'
            title, description, actions = issue.get('message', ''), issue.get('solution', ''), []
            if kind == 'dns_failure':
                title = _("DNS resolution failed")
                server = dns[0] if dns else _("Your DNS server")
                description = _("{server} did not answer. Flush the cache, or switch to 8.8.8.8 / 1.1.1.1.").format(server=server)
                flush = button(_("Flush DNS"), "danger", 28)
                flush.clicked.connect(lambda: self.run_quick_action("flush_dns"))
                actions = [flush, self._troubleshoot_button()]
            elif kind == 'apipa_address':
                adapter = issue.get('adapter', '')
                title = _("{adapter}: APIPA address").format(adapter=adapter)
                description = _("{address} is self-assigned. DHCP server not responding.").format(
                    address=issue.get('address', ''))
                renew = button(_("Renew IP · {adapter}").format(adapter=adapter), "warn", 30)
                renew.clicked.connect(lambda _=False, a=adapter: self.run_quick_action("renew_ip", a))
                actions = [renew]
            elif kind == 'gateway_unreachable':
                title = _("Gateway unreachable")
                actions = [self._troubleshoot_button()]
            elif kind == 'no_gateway':
                title = _("No default gateway")
                renew = button(_("Renew IP"), "warn", 30)
                renew.clicked.connect(lambda: self.run_quick_action("renew_ip"))
                actions = [renew]

            row = QFrame()
            row.setProperty("row", "true")
            layout = QHBoxLayout(row)
            layout.setContentsMargins(16, 10, 16, 10)
            layout.setSpacing(12)
            layout.addWidget(StatusDot(Colors.RED if critical else Colors.YELLOW, 7))
            name = Label(title, 12.5, 500, Colors.TEXT_STRONG)
            name.setFixedWidth(240)
            name.setWordWrap(True)  # long adapter names wrap instead of being cut mid-word
            layout.addWidget(name)
            text = Label(description, 12.5, color=Colors.TEXT)
            text.setWordWrap(True)
            layout.addWidget(text, 1)
            for action in actions:
                layout.addWidget(action)
            self.issues_rows.addWidget(row)

    def _troubleshoot_button(self):
        btn = button(_("Troubleshoot"), "secondary", 28)
        btn.clicked.connect(lambda: self.navigate.emit('trouble', {'action': 'run'}))
        return btn

    # ------------------------------------------------------------ adapters
    def update_adapters(self, info):
        interfaces = info.get('interfaces', [])
        active, inactive = [], []
        for iface in interfaces:
            ipv4 = iface.get('ipv4', 'N/A')
            if ipv4.startswith('127.') or iface.get('name') == 'lo':
                continue  # loopback is not an adapter
            (active if adapter_state(ipv4) != 'inactive' else inactive).append(iface)
        # Keep the existing order: active/APIPA first, then alphabetical
        active.sort(key=lambda x: x.get('name', ''))
        inactive.sort(key=lambda x: x.get('name', ''))

        clear_layout(self.adapter_rows)
        for iface in active + inactive:
            ipv4 = iface.get('ipv4', 'N/A')
            state = adapter_state(ipv4)
            row = QFrame()
            row.setProperty("row", "true")
            if state == 'apipa':
                row.setStyleSheet(f"QFrame {{ background: {Colors.SURFACE_2}; }}")
            row.setFixedHeight(34)
            layout = QHBoxLayout(row)
            layout.setContentsMargins(16, 0, 16, 0)
            layout.setSpacing(10)
            name = Label(iface.get('name', ''), 12.5, color=Colors.TEXT_STRONG if state != 'inactive' else Colors.TEXT)
            name.setFixedWidth(140)
            status_text, status_color = {
                'active': (_("● Active"), Colors.GREEN),
                'apipa': (_("● Limited"), Colors.YELLOW),
                'inactive': (_("○ Inactive"), Colors.TEXT_MUTED),
            }[state]
            status = Label(status_text, 11.5, 600, status_color)
            status.setFixedWidth(96)
            ip_color = {'active': Colors.BLUE, 'apipa': Colors.YELLOW}.get(state, Colors.TEXT_FAINT)
            ip = Label(ipv4 if state != 'inactive' else "—", 12.5, color=ip_color, mono=True)
            ip.setTextInteractionFlags(Qt.TextSelectableByMouse)
            ip.setFixedWidth(150)
            mac = ElidedLabel(iface.get('mac', 'N/A').upper(), 11.5, color=Colors.TEXT_MUTED, mono=True)
            mac.setTextInteractionFlags(Qt.TextSelectableByMouse)
            for widget in (name, status, ip):
                layout.addWidget(widget)
            layout.addWidget(mac, 1)
            self.adapter_rows.addWidget(row)

        # Adapter combo: active/APIPA adapters only
        current = self.adapter_combo.currentText()
        self.adapter_combo.blockSignals(True)
        self.adapter_combo.clear()
        self.adapter_combo.addItem(_("All adapters"))
        for iface in active:
            self.adapter_combo.addItem(iface.get('name', ''))
        index = self.adapter_combo.findText(current)
        self.adapter_combo.setCurrentIndex(max(index, 0))
        self.adapter_combo.blockSignals(False)

    # ------------------------------------------------------------ gateway latency
    def on_gateway_sample(self, ms):
        self.sparkline.add(ms)
        data = [v for v in self.sparkline.values if v is not None]
        if ms is None:
            self.latency_now.setText(_("timeout"))
            self.latency_now.set_color(Colors.RED)
        else:
            self.latency_now.setText(f"{ms:.1f} ms")
            self.latency_now.set_color(Colors.TEXT_STRONG)
        if len(data) >= 2:
            p95 = statistics.quantiles(data, n=20)[-1] if len(data) >= 3 else max(data)
            self.latency_stats.setText(_("p95 {p95:.1f} · max {max:.1f}").format(p95=p95, max=max(data)))

    # ------------------------------------------------------------ last speed test
    def update_last_speed(self):
        clear_layout(self.speed_values)
        entry = recent_store().latest('speed')
        if not entry:
            self.speed_title.setText(_("LAST SPEED TEST"))
            self.speed_values.addWidget(Label(_("No speed test yet."), 12.5, color=Colors.TEXT_MUTED))
            return
        self.speed_title.setText(_("LAST SPEED TEST · {when}").format(when=i18n.upper(relative_time(entry['time']))))
        data = entry.get('data', {})
        for title, color, value, unit in (
                (_("Download"), Colors.SERIES_DOWN, data.get('download_speed'), "Mbps"),
                (_("Upload"), Colors.SERIES_UP, data.get('upload_speed'), "Mbps"),
                ("Ping", Colors.YELLOW, data.get('ping'), "ms")):
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(Label(title, 11.5, color=color))
            column.addWidget(Label("—" if not value else f"{value:.1f}", 22, 400, Colors.TEXT_STRONG, mono=True))
            column.addWidget(Label(unit, 11.5, color=Colors.TEXT_MUTED))
            self.speed_values.addLayout(column, 1)

    # ------------------------------------------------------------ recent tests
    def update_recent(self):
        clear_layout(self.recent_rows)
        entries = recent_store().items()[:5]
        if not entries:
            row = QFrame()
            row.setProperty("row", "true")
            row.setLayout(hbox(Label(_("No tests yet. Results from Diagnose host, Port scanner, Speed test and "
                                       "iPerf3 appear here."), 12.5, color=Colors.TEXT_MUTED), margins=(16, 10, 16, 12)))
            self.recent_rows.addWidget(row)
            return
        for entry in entries:
            entry_kind = str(entry.get('kind') or 'Unknown')
            row = QFrame()
            row.setProperty("row", "true")
            row.setFixedHeight(34)
            layout = QHBoxLayout(row)
            layout.setContentsMargins(16, 0, 16, 0)
            layout.setSpacing(10)
            kind = Label(_(KIND_TITLES.get(entry_kind, entry_kind)), 12.5, color=Colors.TEXT_STRONG)
            kind.setFixedWidth(130)
            # Target and summary shorten with "…" on a narrow window (full text in the tooltip)
            target = ElidedLabel(str(entry.get('target') or ''), 12, color=Colors.TEXT, mono=True, min_chars=9)
            target.setMaximumWidth(220)
            summary = ElidedLabel(str(entry.get('summary') or ''), 12, color=Colors.TEXT_MUTED, mono=True)
            when = Label(relative_time(entry['time']) if entry.get('time') else '', 12, color=Colors.TEXT_MUTED)
            when.setFixedWidth(90)
            layout.addWidget(kind)
            layout.addWidget(target, 2)
            layout.addWidget(summary, 3)
            layout.addWidget(when)
            page = {'diagnose': 'diagnose', 'port': 'port', 'speed': 'speed', 'iperf': 'iperf',
                    'monitor': 'health'}.get(entry_kind)
            if page and entry.get('id'):
                open_link = link_button(_("Open"))
                open_link.clicked.connect(lambda _=False, p=page, e=entry['id']: self.navigate.emit(p, {'open': e}))
                layout.addWidget(open_link)
            self.recent_rows.addWidget(row)

    # ------------------------------------------------------------ actions
    def run_quick_action(self, action_name, adapter=None):
        if self.task_thread and self.task_thread.isRunning():
            return
        selected = adapter or self.adapter_combo.currentText()
        adapter_arg = None if selected == _("All adapters") else selected
        if action_name == "release_ip":
            target = adapter_arg or _("all adapters")
            answer = QMessageBox.question(self, _("Release IP"),
                                          _("Release the IP address of {target}? The connection drops until it is "
                                            "renewed.").format(target=target))
            if answer != QMessageBox.Yes:
                return
        descriptions = {"renew_ip": _("Renew IP ({adapter})").format(adapter=selected),
                        "flush_dns": _("Flush DNS"),
                        "release_ip": _("Release IP ({adapter})").format(adapter=selected)}
        funcs = {"renew_ip": lambda: self.system_tools.renew_ip(adapter_arg),
                 "flush_dns": self.system_tools.flush_dns,
                 "release_ip": lambda: self.system_tools.release_ip(adapter_arg)}
        description = descriptions[action_name]
        for btn in (self.btn_renew, self.btn_flush, self.btn_release):
            btn.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.task_thread = TaskThread(funcs[action_name], self)
        self.task_thread.done.connect(lambda result: self.on_action_done(description, result))
        self.task_thread.start()

    def on_action_done(self, description, result):
        QApplication.restoreOverrideCursor()
        for btn in (self.btn_renew, self.btn_flush, self.btn_release):
            btn.setEnabled(True)
        if isinstance(result, Exception):
            QMessageBox.critical(self, _("Error"), _("An error occurred: {error}").format(error=result))
            return
        success, output = result
        if success:
            QMessageBox.information(self, _("Success"),
                                    _("{action} completed successfully.\n\nOutput:\n{output}").format(
                                        action=description, output=output))
            self.refresh_info()
        else:
            QMessageBox.warning(self, _("Failed"),
                                _("{action} failed.\n\nError:\n{output}").format(action=description, output=output))

    def generate_report(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = get_save_file_name(self, _("Save Network Report"), f"network_report_{timestamp}.txt",
                                       _("Text Files (*.txt);;All Files (*)"))
        if not file_path:
            return
        self.report_btn.setEnabled(False)
        self.report_btn.setText(_("Generating…"))
        self.task_thread = TaskThread(lambda: ReportGenerator().generate_text_report(file_path), self)
        self.task_thread.done.connect(self.on_report_done)
        self.task_thread.start()

    def on_report_done(self, result):
        self.report_btn.setEnabled(True)
        self.report_btn.setText(_("Generate report"))
        if isinstance(result, Exception):
            QMessageBox.critical(self, _("Error"), _("Failed to generate report: {error}").format(error=result))
            return
        msg = QMessageBox(self)
        msg.setWindowTitle(_("Report Generated"))
        msg.setText(_("Report saved successfully:\n{path}").format(path=result))
        msg.setStandardButtons(QMessageBox.Open | QMessageBox.Ok)
        if msg.exec() == QMessageBox.Open:
            open_local_file(result)
