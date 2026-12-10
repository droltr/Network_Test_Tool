"""Advanced: ARP table, active connections, NetBIOS lookup, internet address, DNS comparison and VPN comparison as header sub-tabs."""
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QButtonGroup,
                               QTableWidgetItem, QProgressBar, QScrollArea, QFrame, QComboBox, QGridLayout)

from gui.pages.base import Page, finish_thread
from gui.workers import FuncThread
from gui.styles.modern_theme import Colors, mono_font, ui_font
from gui.widgets.responsive import ReflowRow
from gui.widgets.common import (Card, Label, LineInput, LogPane, StatusDot, Badge, EmptyPane, button, link_button,
                                hbox, make_table, cell_widget, section_label)
from network import dns_compare, internet_address, lan_scan, vpn_compare
from network.advanced import AdvancedDiagnostics
from utils.i18n import _, N_

# Progress step names reported by network.internet_address.lookup(); shown through _() at display time
IP_STEPS = (N_("Asking for the public address"), N_("Checking the first hops"), N_("Checking IPv6"),
            N_("Looking up the provider"))
# Texts of internet_address.NAT_LABELS / NAT_EXPLANATIONS, marked so the catalog check sees them
_NAT_TEXTS = (
    N_("Direct public address"), N_("Behind one router (normal)"), N_("Carrier-grade NAT (CGNAT)"),
    N_("Double NAT"), N_("Could not determine"),
    N_("This device has the public address itself, so incoming connections can reach it unless a firewall "
       "blocks them. Port forwarding is not needed; check the firewall for hosting games or remote access."),
    N_("One router shares the public address between your devices. This is normal: games and remote access "
       "work with a port forward on the router, or with UPnP. No sign of carrier-grade NAT was found."),
    N_("Your provider shares one public address between many customers, so port forwarding on your own "
       "router cannot work and hosting or remote access from outside fails. Ask the provider for a public "
       "(static) address, or use a relay or VPN service."),
    N_("Two routers in a row translate your traffic. Port forwarding must be set on both, which often "
       "fails for games and remote access. Put the second router in bridge or access-point mode, or "
       "forward the ports on both."),
    N_("The public address could not be found, so the situation cannot be judged. Check the internet "
       "connection and that UDP port 3478 is not blocked, then try again."),
)

# Texts of network.vpn_compare (verdicts, progress steps, notes), marked so the catalog check sees them
_VPN_TEXTS = (
    N_("No VPN effect seen"), N_("VPN works well"), N_("VPN is slower"), N_("VPN is much slower"),
    N_("VPN loses packets"), N_("Not enough data"),
    N_("Your public address and adapters did not change, so the VPN is probably not active, or it only sends "
       "part of your traffic through the tunnel (split tunnelling). Connect the VPN and measure again."),
    N_("The VPN adds little delay and no extra packet loss. Calls, games and browsing should feel the same as "
       "without it."),
    N_("The VPN adds a noticeable delay. Browsing and video are fine, but games and calls may feel less "
       "responsive. A VPN server closer to you can help."),
    N_("The VPN adds a large delay. Pages open slowly, calls lag and online games are hard to play. Try a "
       "closer VPN server or another protocol."),
    N_("The VPN loses packets that the plain connection did not. Calls and games stutter or drop, and "
       "downloads slow down. Try another VPN server or protocol, or a wired connection."),
    N_("A measurement is missing key values (public address, latency or packet loss), so the two cannot be "
       "compared. Check the internet connection and measure again."),
    N_("Looking up the public address"), N_("Checking VPN adapters"), N_("Measuring latency"),
    N_("Measuring DNS speed"),
    N_("A VPN adapter was already active during the first measurement. Disconnect the VPN before measuring "
       "without it."),
    N_("The public address is missing from one measurement, so a change cannot be shown."),
    N_("No ping reply was measured on one side, so the delay cannot be compared."),
    N_("Both measurements are needed."),
    N_("DNS speed could not be compared."),
    N_("The internet provider seen from outside changed, which is expected with a VPN."),
)


def status_colors():
    return {'ESTABLISHED': Colors.GREEN, 'LISTEN': Colors.BLUE}


Worker = FuncThread   # kept for existing imports


def text_item(text, font, color):
    item = QTableWidgetItem(text)
    item.setFont(font)
    item.setForeground(QColor(color))
    return item


class AdvancedPage(Page):
    ip_progress = Signal(str)          # emitted from the worker thread, delivered on the GUI thread
    dns_progress = Signal(int, int)
    scan_progress = Signal(int, int)
    vpn_progress = Signal(str)

    def __init__(self):
        super().__init__(_("Advanced"))
        self.tool = AdvancedDiagnostics()
        self.workers = []
        self.ip_cancel = threading.Event()
        self.dns_cancel = threading.Event()
        self.scan_cancel = threading.Event()
        self.scan_running = False
        self.scan_result = None
        self.scan_subnets = []
        self.ip_running = False
        self.dns_running = False
        self.ip_result = None
        self.dns_result = None
        self.vpn_cancel = threading.Event()
        self.vpn_running = False
        self.vpn_slot = None
        self.vpn_snapshots = {"before": None, "after": None}
        self.vpn_result = None
        self.connections = []
        self.conn_filter = "all"

        # Underline tabs in the page header
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        for index, text in enumerate((_("ARP table"), _("Connections"), _("NetBIOS"), _("Internet address"),
                                     _("DNS comparison"), _("VPN comparison"))):
            tab = button(text, "tab", 47)
            tab.setCheckable(True)
            self.tab_group.addButton(tab, index)
            self.header.tabs.addWidget(tab)
        self.tab_group.idClicked.connect(self.show_tab)
        self.header.subtitle.setVisible(False)
        self.body.setContentsMargins(20, 14, 20, 18)

        self.stack = QStackedWidget()
        self.body.addWidget(self.stack, 1)
        self.stack.addWidget(self.build_arp())
        self.stack.addWidget(self.build_connections())
        self.stack.addWidget(self.build_netbios())
        self.stack.addWidget(self.build_internet_address())
        self.stack.addWidget(self.build_dns_compare())
        self.stack.addWidget(self.build_vpn_compare())
        self.ip_progress.connect(self.on_ip_progress)
        self.dns_progress.connect(self.on_dns_progress)
        self.scan_progress.connect(self.on_scan_progress)
        self.vpn_progress.connect(self.on_vpn_progress)
        self.loaded = set()
        self.tab_group.button(0).setChecked(True)

    def showEvent(self, event):
        super().showEvent(event)
        self.show_tab(self.tab_group.checkedId())

    def show_tab(self, index):
        self.stack.setCurrentIndex(index)
        if index not in self.loaded and index in (0, 1):
            self.loaded.add(index)
            (self.refresh_arp if index == 0 else self.refresh_conns)()

    def run_worker(self, func, callback, on_error=None):
        worker = Worker(func, self)
        worker.done.connect(callback)
        worker.failed.connect(on_error or self.on_worker_failed)
        worker.finished.connect(lambda: self.workers.remove(worker))
        self.workers.append(worker)
        worker.start()
        return worker

    def on_worker_failed(self, message):
        """A background lookup raised: re-enable the controls so the page is not stuck."""
        self.arp_refresh.setEnabled(True)
        self.conn_refresh.setEnabled(True)
        self.nbt_btn.setEnabled(True)

    # ------------------------------------------------------------ ARP
    def build_arp(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.arp_filter = LineInput(_("Filter IP or MAC"), height=32, mono=False)
        self.arp_filter.setMinimumWidth(160)   # narrower on a narrow window
        self.arp_filter.setMaximumWidth(300)
        self.arp_filter.textChanged.connect(self.filter_arp)
        self.arp_count = Label("", 12.5, color=Colors.TEXT_MUTED)
        self.arp_refresh = button(_("Refresh"), "secondary", 32)
        self.arp_refresh.clicked.connect(self.refresh_arp)
        layout.addLayout(hbox(self.arp_filter, 6, self.arp_count, "stretch", self.arp_refresh))
        self.arp_table = make_table([_("IP address"), _("MAC address"), _("Type"), _("Interface"), ""], stretch_column=1)
        header = self.arp_table.horizontalHeader()
        header.resizeSection(0, 300)
        header.resizeSection(2, 120)
        header.resizeSection(3, 120)
        header.resizeSection(4, 90)
        layout.addWidget(self.arp_table, 1)

        self.scan_note = Label(self.scan_note_text(None), 12, color=Colors.TEXT_MUTED)
        self.scan_note.setWordWrap(True)
        layout.addWidget(self.scan_note)
        self.scan_btn = button(_("Scan local network"), "primary", 32)
        self.scan_btn.clicked.connect(self.start_scan)
        self.scan_cancel_btn = button(_("Cancel"), "secondary", 32)
        self.scan_cancel_btn.setEnabled(False)
        self.scan_cancel_btn.clicked.connect(self.cancel_scan)
        self.scan_choice = QComboBox()
        self.scan_choice.setFixedHeight(32)
        self.scan_choice.setVisible(False)
        self.scan_choice.currentIndexChanged.connect(self.on_scan_choice)
        self.scan_copy_btn = button(_("Copy list"), "secondary", 32)
        self.scan_copy_btn.setEnabled(False)
        self.scan_copy_btn.clicked.connect(self.copy_scan_list)
        self.scan_status = Label("", 12.5, color=Colors.TEXT_MUTED)
        layout.addLayout(hbox(self.scan_btn, self.scan_cancel_btn, self.scan_choice, self.scan_status, "stretch",
                              self.scan_copy_btn))
        self.scan_bar = QProgressBar()
        self.scan_bar.setTextVisible(False)
        self.scan_bar.setRange(0, 100)
        self.scan_bar.setFixedHeight(6)
        self.scan_bar.setVisible(False)
        layout.addWidget(self.scan_bar)
        self.scan_table = make_table([_("IP address"), _("Name"), _("MAC address"), _("Responded"), ""],
                                     stretch_column=1)
        header = self.scan_table.horizontalHeader()
        header.resizeSection(0, 200)
        header.resizeSection(2, 180)
        header.resizeSection(3, 110)
        header.resizeSection(4, 190)
        self.scan_table.setVisible(False)
        layout.addWidget(self.scan_table, 1)
        return page

    @staticmethod
    def scan_note_text(network):
        if network:
            return _("Sends one ping to each address of your own network ({network}). "
                     "Use it only on networks you are allowed to scan.").format(network=network)
        return _("Sends one ping to each address of your own network. Use it only on networks you are allowed to scan.")

    def selected_network(self):
        index = self.scan_choice.currentIndex()
        if 0 <= index < len(self.scan_subnets):
            return self.scan_subnets[index]["network"]
        return None

    def on_scan_choice(self, _index):
        self.scan_note.setText(self.scan_note_text(self.selected_network()))

    def start_scan(self):
        if self.scan_running:
            return
        self.scan_running = True
        self.scan_cancel.clear()
        self.scan_btn.setEnabled(False)
        self.scan_cancel_btn.setEnabled(True)
        self.scan_copy_btn.setEnabled(False)
        self.scan_bar.setValue(0)
        self.scan_bar.setVisible(True)
        self.scan_status.setText(_("Looking for your network…"))
        self.update_running()
        cancel = self.scan_cancel
        progress = self.scan_progress.emit      # called on the worker thread; the signal hops to the GUI thread
        chosen = self.selected_network()

        def job():
            subnets = lan_scan.local_subnets()
            if not subnets:
                return {"subnets": [], "result": None}
            if chosen is None and len(subnets) > 1:
                return {"subnets": subnets, "result": None}      # let the user pick one first
            network = chosen if chosen in [s["network"] for s in subnets] else subnets[0]["network"]
            return {"subnets": subnets, "result": lan_scan.scan(network, progress=progress, cancel=cancel)}

        self.run_worker(job, self.on_scan_done, self.on_scan_failed)

    def cancel_scan(self):
        self.scan_cancel.set()
        self.scan_cancel_btn.setEnabled(False)
        if self.scan_running:
            self.scan_status.setText(_("Cancelling…"))

    def end_scan(self):
        self.scan_running = False
        self.scan_btn.setEnabled(True)
        self.scan_cancel_btn.setEnabled(False)
        self.scan_bar.setVisible(False)
        self.update_running()

    def on_scan_progress(self, done, total):
        if not self.scan_running:
            return
        self.scan_bar.setValue(int(100 * done / total) if total else 0)
        if not self.scan_cancel.is_set():
            self.scan_status.setText(f"{done} / {total}")

    def on_scan_failed(self, message):
        self.end_scan()
        self.scan_status.setText(_("The scan failed: {message}").format(message=message))

    def fill_scan_choice(self, subnets):
        previous = self.selected_network()
        self.scan_subnets = list(subnets)
        self.scan_choice.blockSignals(True)
        self.scan_choice.clear()
        for item in self.scan_subnets:
            self.scan_choice.addItem(_("{network} on {interface}").format(network=item["network"],
                                                                          interface=item["interface"]))
        keep = next((i for i, item in enumerate(self.scan_subnets) if item["network"] == previous), 0)
        if self.scan_subnets:
            self.scan_choice.setCurrentIndex(keep)
        self.scan_choice.blockSignals(False)
        self.scan_choice.setVisible(len(self.scan_subnets) > 1)
        self.on_scan_choice(keep)

    def on_scan_done(self, outcome):
        cancelled = self.scan_cancel.is_set()
        self.end_scan()
        try:
            subnets, result = outcome["subnets"], outcome["result"]
            self.fill_scan_choice(subnets)
            if not subnets:
                self.scan_status.setText(_("No private IPv4 network was found on an active adapter."))
            elif result is None:
                self.scan_status.setText(_("Several networks were found. Choose one, then scan again."))
            elif result.get("error"):
                self.scan_status.setText(_("The scan failed: {message}").format(message=result["error"]))
            else:
                self.show_scan_result(result)
                if cancelled:
                    self.scan_status.setText(_("Cancelled"))
                else:
                    self.scan_status.setText(_("{count} devices found in {seconds} s").format(
                        count=len(result["devices"]), seconds=f"{result.get('duration_s', 0):.1f}"))
        except Exception as exc:  # a malformed result must not leave the page stuck
            self.scan_status.setText(_("The scan failed: {message}").format(message=exc))

    def show_scan_result(self, result):
        self.scan_result = result
        self.scan_copy_btn.setEnabled(True)
        self.scan_table.setVisible(True)
        devices = result.get("devices") or []
        table = self.scan_table
        table.setRowCount(len(devices))
        for i, device in enumerate(devices):
            table.setItem(i, 0, text_item(device["ip"], mono_font(12.5), Colors.TEXT_STRONG))
            table.setItem(i, 1, text_item(device.get("name") or "—", ui_font(12.5), Colors.TEXT))
            table.setItem(i, 2, text_item(device.get("mac") or "—", mono_font(12), Colors.TEXT))
            table.setItem(i, 3, text_item(_("Yes") if device.get("responded") else _("No"), ui_font(12),
                                          Colors.GREEN if device.get("responded") else Colors.TEXT_MUTED))
            marks = [text for text, on in ((_("This PC"), device.get("self")), (_("Gateway"), device.get("gateway")))
                     if on]
            table.setItem(i, 4, text_item(", ".join(marks), ui_font(12, 600), Colors.BLUE))

    def copy_scan_list(self):
        if self.scan_result is not None:
            self.copy_text(lan_scan.as_text(self.scan_result))
            self.scan_status.setText(_("List copied"))

    def refresh_arp(self):
        self.arp_refresh.setEnabled(False)
        self.run_worker(self.tool.get_arp_table, self.update_arp_table)

    def update_arp_table(self, data):
        self.arp_refresh.setEnabled(True)
        data = sorted(data, key=lambda e: tuple(int(p) if p.isdigit() else 0 for p in e['ip'].split('.')))
        self.arp_table.setRowCount(len(data))
        for i, entry in enumerate(data):
            self.arp_table.setItem(i, 0, text_item(entry['ip'], mono_font(12.5), Colors.TEXT_STRONG))
            self.arp_table.setItem(i, 1, text_item(entry['mac'], mono_font(12), Colors.TEXT))
            if entry['type'] == 'static':
                self.arp_table.setCellWidget(i, 2, cell_widget(Badge(_("static"), Colors.PURPLE)))
                self.arp_table.setItem(i, 2, QTableWidgetItem(""))
            else:
                self.arp_table.setItem(i, 2, text_item(_(entry['type']), ui_font(11.5), Colors.TEXT_MUTED))
            self.arp_table.setItem(i, 3, text_item(entry.get('interface') or '', mono_font(12), Colors.TEXT_MUTED))
            ping = link_button(_("Ping"))
            ping.clicked.connect(lambda _=False, ip=entry['ip']: self.navigate.emit('diagnose', {'target': ip}))
            self.arp_table.setCellWidget(i, 4, cell_widget(ping))
        interfaces = sorted({e.get('interface') for e in data if e.get('interface')})
        self.arp_count.setText(_("{count} entries").format(count=len(data)) + (f" · {', '.join(interfaces)}" if interfaces else ""))
        self.filter_arp(self.arp_filter.text())

    def filter_arp(self, text):
        needle = text.strip().lower()
        for row in range(self.arp_table.rowCount()):
            haystack = " ".join(self.arp_table.item(row, c).text().lower() for c in (0, 1, 3)
                                if self.arp_table.item(row, c))
            self.arp_table.setRowHidden(row, bool(needle) and needle not in haystack)

    # ------------------------------------------------------------ connections
    def build_connections(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.conn_filter_input = LineInput(_("Filter process, address or port"), height=32, mono=False)
        self.conn_filter_input.setMinimumWidth(160)   # narrower on a narrow window
        self.conn_filter_input.setMaximumWidth(300)
        self.conn_filter_input.textChanged.connect(self.apply_conn_filter)
        self.chips = {}
        chip_group = QButtonGroup(self)
        for key in ("all", "established", "listening"):
            chip = button("", "chip", 24)
            chip.setCheckable(True)
            chip.clicked.connect(lambda _=False, k=key: self.set_conn_filter(k))
            chip_group.addButton(chip)
            self.chips[key] = chip
        self.chips["all"].setChecked(True)
        self.conn_refresh = button(_("Refresh"), "secondary", 32)
        self.conn_refresh.clicked.connect(self.refresh_conns)
        layout.addLayout(hbox(self.conn_filter_input, 4, self.chips["all"], self.chips["established"],
                              self.chips["listening"], "stretch", self.conn_refresh, spacing=6))
        self.conn_table = make_table([_("Process"), "PID", _("Proto"), _("Local"), _("Remote"), _("Status")], stretch_column=4)
        header = self.conn_table.horizontalHeader()
        for column, width in ((0, 220), (1, 80), (2, 70), (3, 250), (5, 130)):
            header.resizeSection(column, width)
        layout.addWidget(self.conn_table, 1)
        return page

    def refresh_conns(self):
        self.conn_refresh.setEnabled(False)
        self.run_worker(lambda: self.tool.get_active_connections(include_all=True), self.update_conn_table)

    def update_conn_table(self, data):
        self.conn_refresh.setEnabled(True)
        order = {'ESTABLISHED': 0, 'LISTEN': 1}
        self.connections = sorted(data, key=lambda c: (order.get(c['status'], 2), c['process'].lower()))
        counts = {
            "all": len(data),
            "established": sum(1 for c in data if c['status'] == 'ESTABLISHED'),
            "listening": sum(1 for c in data if c['status'] == 'LISTEN'),
        }
        for key, title in (("all", _("All")), ("established", _("Established")), ("listening", _("Listening"))):
            self.chips[key].setText(f"{title} {counts[key]}")
            self.chips[key].setFont(ui_font(12, 600 if self.chips[key].isChecked() else 500))

        table = self.conn_table
        table.setRowCount(len(self.connections))
        for i, c in enumerate(self.connections):
            name = c['process'] if c['process'] != "Unknown" else "—"
            table.setItem(i, 0, text_item(name, ui_font(12.5, 500), Colors.TEXT_STRONG))
            table.setItem(i, 1, text_item(str(c['pid']) if c['pid'] else "—", mono_font(12), Colors.TEXT_MUTED))
            table.setItem(i, 2, text_item(c['proto'], mono_font(12), Colors.TEXT))
            table.setItem(i, 3, text_item(c['local'], mono_font(12), Colors.TEXT))
            table.setItem(i, 4, text_item(c['remote'], mono_font(12), Colors.TEXT))
            status = c['status'] if c['status'] not in ('NONE', '') else "—"
            color = status_colors().get(status, Colors.YELLOW if status.endswith('WAIT') else Colors.TEXT_MUTED)
            table.setItem(i, 5, text_item(status, ui_font(11, 600), color))
        self.apply_conn_filter()

    def set_conn_filter(self, key):
        self.conn_filter = key
        for chip_key, chip in self.chips.items():
            chip.setFont(ui_font(12, 600 if chip_key == key else 500))
        self.apply_conn_filter()

    def apply_conn_filter(self, _text=None):
        needle = self.conn_filter_input.text().strip().lower()
        for row, c in enumerate(self.connections):
            visible = (self.conn_filter == "all"
                       or (self.conn_filter == "established" and c['status'] == 'ESTABLISHED')
                       or (self.conn_filter == "listening" and c['status'] == 'LISTEN'))
            if needle:
                haystack = f"{c['process']} {c['pid']} {c['local']} {c['remote']} {c['status']}".lower()
                visible = visible and needle in haystack
            self.conn_table.setRowHidden(row, not visible)

    # ------------------------------------------------------------ NetBIOS
    def build_netbios(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.nbt_input = LineInput(_("Enter IP address"), height=32)
        self.nbt_input.setMinimumWidth(160)   # narrower on a narrow window
        self.nbt_input.setMaximumWidth(300)
        self.nbt_input.returnPressed.connect(self.run_nbt_lookup)
        self.nbt_btn = button(_("Lookup"), "primary", 32)
        self.nbt_btn.clicked.connect(self.run_nbt_lookup)
        layout.addLayout(hbox(self.nbt_input, self.nbt_btn, "stretch"))

        self.nbt_banner = Card("banner", margins=(14, 10, 14, 10))
        self.nbt_banner_title = Label("", 12.5, 600, Colors.TEXT_STRONG)
        self.nbt_banner_text = Label("", 12.5, color=Colors.TEXT)
        self.nbt_banner_text.setWordWrap(True)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.addWidget(self.nbt_banner_title)
        text_col.addWidget(self.nbt_banner_text)
        self.nbt_ping = button(_("Ping this IP"), "secondary", 30)
        self.nbt_ping.clicked.connect(lambda: self.navigate.emit('diagnose', {'target': self.nbt_input.text().strip()}))
        banner_row = QHBoxLayout()
        banner_row.setSpacing(12)
        banner_row.addWidget(StatusDot(Colors.RED, 7))
        banner_row.addLayout(text_col, 1)
        banner_row.addWidget(self.nbt_ping)
        self.nbt_banner.body.addLayout(banner_row)
        self.nbt_banner.setVisible(False)
        layout.addWidget(self.nbt_banner)

        self.nbt_output = LogPane(_("Output"))
        layout.addWidget(self.nbt_output, 1)
        return page

    def run_nbt_lookup(self):
        ip = self.nbt_input.text().strip()
        if not ip:
            self.nbt_input.set_error(True)
            return
        self.nbt_btn.setEnabled(False)
        self.nbt_output.clear()
        self.nbt_output.append_line(_("Looking up status of {ip}").format(ip=ip), Colors.TEXT_MUTED)
        self.run_worker(lambda: self.tool.lookup_netbios(ip), lambda result: self.on_nbt_result(ip, result),
                        lambda message: self.on_nbt_failed(ip, message))

    def on_nbt_failed(self, ip, message):
        self.nbt_btn.setEnabled(True)
        self.nbt_input.set_error(True)
        self.nbt_output.clear()
        self.nbt_output.append_line(_("Lookup of {ip} failed: {message}").format(ip=ip, message=message), Colors.RED)

    def on_nbt_result(self, ip, result):
        self.nbt_btn.setEnabled(True)
        self.nbt_output.clear()
        for line in (result['output'] or "").splitlines():
            self.nbt_output.append_line(line, Colors.RED if line.startswith("No reply") else None)
        if result['ok']:
            self.nbt_banner.setVisible(False)
            self.nbt_input.set_error(False)
            return
        self.nbt_input.set_error(True)
        if "not found" in (result['error'] or "") and "nmblookup" in result['error']:
            self.nbt_banner_title.setText(_("NetBIOS lookup is not available"))
            self.nbt_banner_text.setText(result['error'])
            self.nbt_ping.setVisible(False)
        else:
            self.nbt_banner_title.setText(_("No response from {ip}").format(ip=ip))
            self.nbt_banner_text.setText(_("The host is offline or does not answer NetBIOS name queries (UDP 137)."))
            self.nbt_ping.setVisible(True)
        if not result['output']:
            self.nbt_output.append_line(result['error'], Colors.RED)
        self.nbt_banner.setVisible(True)

    # ------------------------------------------------------------ shared
    def update_running(self):
        self.set_running(self.ip_running or self.dns_running or self.scan_running or self.vpn_running)

    @staticmethod
    def tone_color(kind):
        if kind in ("none", "nat"):
            return Colors.GREEN
        if kind in ("cgnat", "double_nat", "possible_double_nat"):
            return Colors.YELLOW
        return Colors.TEXT_MUTED

    @staticmethod
    def copy_text(text):
        QApplication.clipboard().setText(text)

    # ------------------------------------------------------------ internet address
    def build_internet_address(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.ip_check_btn = button(_("Check"), "primary", 32)
        self.ip_check_btn.clicked.connect(self.start_ip_check)
        self.ip_cancel_btn = button(_("Cancel"), "secondary", 32)
        self.ip_cancel_btn.setEnabled(False)
        self.ip_cancel_btn.clicked.connect(self.cancel_ip_check)
        self.ip_copy_summary = button(_("Copy summary"), "secondary", 32)
        self.ip_copy_summary.setEnabled(False)
        self.ip_copy_summary.clicked.connect(self.copy_ip_summary)
        self.ip_status = Label("", 12.5, color=Colors.TEXT_MUTED)
        layout.addLayout(hbox(self.ip_check_btn, self.ip_cancel_btn, self.ip_status, "stretch", self.ip_copy_summary))

        self.ip_empty = EmptyPane(
            _("Find out how the internet sees this computer"),
            _("The check shows your public address and whether the connection is behind carrier-grade NAT or a "
              "second router. It contacts the Microsoft Teams STUN server, the first four hops toward the "
              "internet test target, one Cloudflare IPv6 address (only if this computer has a global IPv6 "
              "address) and Team Cymru's DNS service to name the provider."))
        layout.addWidget(self.ip_empty, 1)

        self.ip_results = QScrollArea()
        self.ip_results.setWidgetResizable(True)
        self.ip_results.setFrameShape(QFrame.NoFrame)
        self.ip_results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        col = QVBoxLayout(holder)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)

        card = Card()
        card.body.addWidget(section_label(_("Public address")))
        self.ip_public = Label("", 20, 600, Colors.TEXT_STRONG, mono=True)
        self.ip_public.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ip_provider = Label("", 12.5, color=Colors.TEXT_MUTED)
        self.ip_copy_btn = button(_("Copy"), "secondary", 28)
        self.ip_copy_btn.clicked.connect(lambda: self.copy_text(self.ip_public_value or ""))
        self.ip_public_value = ""
        card.body.addLayout(hbox(self.ip_public, "stretch", self.ip_copy_btn))
        card.body.addWidget(self.ip_provider)
        col.addWidget(card)

        card = Card()
        card.body.addWidget(section_label(_("Connection type")))
        self.ip_nat_badge = Badge("", Colors.TEXT_MUTED)
        self.ip_nat_badge.setFont(ui_font(13, 600))
        card.body.addLayout(hbox(self.ip_nat_badge, "stretch"))
        self.ip_nat_text = Label("", 12.5, color=Colors.TEXT)
        self.ip_nat_text.setWordWrap(True)
        card.body.addWidget(self.ip_nat_text)
        self.ip_evidence_box = QVBoxLayout()
        self.ip_evidence_box.setSpacing(2)
        card.body.addLayout(self.ip_evidence_box)
        col.addWidget(card)

        card = Card()
        card.body.addWidget(section_label(_("IPv6")))
        self.ip_v6 = Label("", 12.5, color=Colors.TEXT)
        self.ip_v6.setWordWrap(True)
        card.body.addWidget(self.ip_v6)
        col.addWidget(card)

        card = Card()
        card.body.addWidget(section_label(_("Local addresses")))
        self.ip_local = Label("", 12.5, color=Colors.TEXT, mono=True)
        self.ip_local.setWordWrap(True)
        self.ip_gateway = Label("", 12.5, color=Colors.TEXT_MUTED, mono=True)
        card.body.addWidget(self.ip_local)
        card.body.addWidget(self.ip_gateway)
        col.addWidget(card)

        self.ip_errors = Label("", 12, color=Colors.TEXT_MUTED)
        self.ip_errors.setWordWrap(True)
        col.addWidget(self.ip_errors)
        col.addStretch(1)
        self.ip_results.setWidget(holder)
        self.ip_results.setVisible(False)
        layout.addWidget(self.ip_results, 1)
        return page

    def start_ip_check(self):
        if self.ip_running:
            return
        self.ip_running = True
        self.ip_cancel.clear()
        self.ip_check_btn.setEnabled(False)
        self.ip_cancel_btn.setEnabled(True)
        self.ip_status.setText(_("Checking…"))
        self.update_running()
        cancel = self.ip_cancel
        progress = self.ip_progress.emit      # called on the worker thread; the signal hops to the GUI thread
        self.run_worker(lambda: internet_address.lookup(cancel=cancel, progress=progress),
                        self.on_ip_result, self.on_ip_failed)

    def cancel_ip_check(self):
        self.ip_cancel.set()
        self.ip_cancel_btn.setEnabled(False)
        if self.ip_running:
            self.ip_status.setText(_("Cancelling…"))

    def end_ip_check(self):
        self.ip_running = False
        self.ip_check_btn.setEnabled(True)
        self.ip_cancel_btn.setEnabled(False)
        self.update_running()

    def on_ip_progress(self, step):
        if self.ip_running and not self.ip_cancel.is_set():
            self.ip_status.setText(_(step))

    def on_ip_failed(self, message):
        self.end_ip_check()
        self.ip_status.setText(_("The check failed: {message}").format(message=message))

    def on_ip_result(self, result):
        cancelled = self.ip_cancel.is_set()
        self.end_ip_check()
        try:
            self.show_ip_result(result)
        except Exception as exc:  # a malformed result must not leave the page stuck
            self.ip_status.setText(_("The check failed: {message}").format(message=exc))
            return
        if cancelled:
            self.ip_status.setText(_("Cancelled"))
        else:
            self.ip_status.setText(_("Finished in {seconds} s").format(seconds=f"{result.get('duration_s', 0):.1f}"))

    def show_ip_result(self, result):
        self.ip_result = result
        self.ip_empty.setVisible(False)
        self.ip_results.setVisible(True)
        self.ip_copy_summary.setEnabled(True)
        kind = result.get("nat") if result.get("nat") in internet_address.NAT_KINDS else "unknown"

        self.ip_public_value = result.get("public_ip") or ""
        self.ip_public.setText(self.ip_public_value or _("Unknown"))
        self.ip_copy_btn.setEnabled(bool(self.ip_public_value))
        asn = result.get("asn")
        if asn:
            provider = f"AS{asn.get('asn', '')} {asn.get('owner', '')}".strip()
            self.ip_provider.setText(_("Provider: {provider}").format(provider=provider))
        else:
            self.ip_provider.setText(_("Provider: not known"))

        self.ip_nat_badge.setText(_(internet_address.NAT_LABELS[kind]))
        self.ip_nat_badge.set_tone(self.tone_color(kind))
        self.ip_tone_kind = kind
        self.ip_nat_text.setText(_(internet_address.NAT_EXPLANATIONS[kind]))
        while self.ip_evidence_box.count():
            item = self.ip_evidence_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for line in result.get("evidence") or []:
            label = Label(f"• {line}", 12, color=Colors.TEXT_MUTED)
            label.setWordWrap(True)
            self.ip_evidence_box.addWidget(label)

        v6 = result.get("ipv6") or {}
        if not v6.get("has_global"):
            text = _("No global IPv6 address on this computer; IPv4 is used.")
        elif v6.get("reachable") is True:
            text = _("IPv6 works: a global address exists and the internet answers over IPv6.")
        elif v6.get("reachable") is False:
            text = _("A global IPv6 address exists, but IPv6 does not reach the internet.")
        else:
            text = _("A global IPv6 address exists; reachability was not checked.")
        addresses = v6.get("addresses") or []
        self.ip_v6.setText(text + ("\n" + "\n".join(addresses) if addresses else ""))

        self.ip_local.setText(", ".join(result.get("local_ips") or []) or _("none"))
        self.ip_gateway.setText(_("Gateway: {address}").format(address=result.get("gateway") or _("unknown")))
        errors = result.get("errors") or []
        self.ip_errors.setText("\n".join(f"• {e}" for e in errors))
        self.ip_errors.setVisible(bool(errors))

    def copy_ip_summary(self):
        if self.ip_result is not None:
            self.copy_text(internet_address.as_text(self.ip_result))
            self.ip_status.setText(_("Summary copied"))

    # ------------------------------------------------------------ DNS comparison
    def build_dns_compare(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.dns_start_btn = button(_("Start"), "primary", 32)
        self.dns_start_btn.clicked.connect(self.start_dns_compare)
        self.dns_cancel_btn = button(_("Cancel"), "secondary", 32)
        self.dns_cancel_btn.setEnabled(False)
        self.dns_cancel_btn.clicked.connect(self.cancel_dns_compare)
        self.dns_copy_summary = button(_("Copy summary"), "secondary", 32)
        self.dns_copy_summary.setEnabled(False)
        self.dns_copy_summary.clicked.connect(self.copy_dns_summary)
        self.dns_status = Label("", 12.5, color=Colors.TEXT_MUTED)
        layout.addLayout(hbox(self.dns_start_btn, self.dns_cancel_btn, self.dns_status, "stretch",
                              self.dns_copy_summary))
        self.dns_bar = QProgressBar()
        self.dns_bar.setTextVisible(False)
        self.dns_bar.setRange(0, 100)
        self.dns_bar.setFixedHeight(6)
        self.dns_bar.setVisible(False)
        layout.addWidget(self.dns_bar)

        self.dns_table = make_table([_("Server"), _("Provider"), _("Median"), _("Average"), _("Min"), _("Max"),
                                     _("Failed")], stretch_column=1)
        header = self.dns_table.horizontalHeader()
        for column, width in ((0, 170), (2, 90), (3, 90), (4, 90), (5, 90), (6, 80)):
            header.resizeSection(column, width)
        layout.addWidget(self.dns_table, 1)
        self.dns_recommendation = Label("", 13, 600, Colors.TEXT_STRONG)
        self.dns_recommendation.setWordWrap(True)
        layout.addWidget(self.dns_recommendation)
        self.dns_note = Label("", 12, color=Colors.TEXT_MUTED)
        self.dns_note.setWordWrap(True)
        layout.addWidget(self.dns_note)
        self.dns_fastest_row = None
        self.update_dns_note()
        return page

    def update_dns_note(self):
        try:
            names = ", ".join(dns_compare.default_names())
        except Exception:  # settings unreadable: leave the names out
            names = ""
        text = _("DNS speed affects how fast names resolve, not download speed.")
        if names:
            text += " " + _("Names queried: {names}.").format(names=names)
        self.dns_note.setText(text)

    def start_dns_compare(self):
        if self.dns_running:
            return
        self.dns_running = True
        self.dns_cancel.clear()
        self.dns_start_btn.setEnabled(False)
        self.dns_cancel_btn.setEnabled(True)
        self.dns_bar.setValue(0)
        self.dns_bar.setVisible(True)
        self.dns_status.setText(_("Starting…"))
        self.update_dns_note()
        self.update_running()
        cancel = self.dns_cancel
        progress = self.dns_progress.emit
        self.run_worker(lambda: dns_compare.compare(progress=progress, cancel=cancel),
                        self.on_dns_result, self.on_dns_failed)

    def cancel_dns_compare(self):
        self.dns_cancel.set()
        self.dns_cancel_btn.setEnabled(False)
        if self.dns_running:
            self.dns_status.setText(_("Cancelling…"))

    def end_dns_compare(self):
        self.dns_running = False
        self.dns_start_btn.setEnabled(True)
        self.dns_cancel_btn.setEnabled(False)
        self.dns_bar.setVisible(False)
        self.update_running()

    def on_dns_progress(self, done, total):
        if not self.dns_running:
            return
        self.dns_bar.setValue(int(100 * done / total) if total else 0)
        if not self.dns_cancel.is_set():
            self.dns_status.setText(f"{done} / {total}")

    def on_dns_failed(self, message):
        self.end_dns_compare()
        self.dns_status.setText(_("The comparison failed: {message}").format(message=message))

    def on_dns_result(self, rows):
        cancelled = self.dns_cancel.is_set()
        self.end_dns_compare()
        try:
            self.show_dns_rows(rows)
        except Exception as exc:
            self.dns_status.setText(_("The comparison failed: {message}").format(message=exc))
            return
        self.dns_status.setText(_("Cancelled") if cancelled else _("Done"))

    @staticmethod
    def provider_name(row):
        known = dict(dns_compare.PUBLIC_RESOLVERS).get(row.get("server"))
        if row.get("system"):
            return _("System DNS ({provider})").format(provider=known) if known else _("System DNS")
        return known or row.get("label") or "—"

    def recommendation_text(self, rows):
        rec = dns_compare.recommendation(rows)
        answering = [r for r in rows if r.get("ok") and r.get("median_ms") is not None]
        if rec["kind"] == "no_data" or not answering:
            return _("No DNS server answered, so there is nothing to compare.")
        fastest = min(answering, key=lambda r: r["median_ms"])
        system = [r for r in answering if r.get("system")]
        best_sys = min(system, key=lambda r: r["median_ms"]) if system else None
        if rec["kind"] == "keep" and best_sys:
            return _("The system DNS ({server}, median {system_ms} ms) is close to the fastest ({fastest_ms} ms), "
                     "so there is no clear gain from changing it.").format(
                server=best_sys["server"], system_ms=f"{best_sys['median_ms']:.0f}",
                fastest_ms=f"{fastest['median_ms']:.0f}")
        pub = rec.get("server") or fastest
        if best_sys:
            return _("{provider} ({server}) answered in a median of {ms} ms, while the system DNS ({system_server}) "
                     "took {system_ms} ms.").format(
                provider=pub.get("label"), server=pub["server"], ms=f"{pub['median_ms']:.0f}",
                system_server=best_sys["server"], system_ms=f"{best_sys['median_ms']:.0f}")
        reason = (_("The system DNS did not answer") if any(r.get("system") for r in rows)
                  else _("No system DNS server was found"))
        return _("{reason}; {provider} ({server}) answered in a median of {ms} ms.").format(
            reason=reason, provider=pub.get("label"), server=pub["server"], ms=f"{pub['median_ms']:.0f}")

    def show_dns_rows(self, rows):
        self.dns_result = rows
        self.dns_copy_summary.setEnabled(bool(rows))
        fastest = next((i for i, r in enumerate(rows) if r.get("ok") and r.get("median_ms") is not None), None)
        self.dns_fastest_row = fastest
        table = self.dns_table
        table.setRowCount(len(rows))

        def ms(value):
            return "—" if value is None else f"{value:.0f} ms"

        for i, row in enumerate(rows):
            best = i == fastest
            strong = Colors.GREEN if best else Colors.TEXT_STRONG
            weight = 600 if best else 500
            table.setItem(i, 0, text_item(row["server"], mono_font(12.5, weight), strong))
            table.setItem(i, 1, text_item(self.provider_name(row), ui_font(12.5, weight),
                                          Colors.GREEN if best else Colors.TEXT))
            for column, key in ((2, "median_ms"), (3, "avg_ms"), (4, "min_ms"), (5, "max_ms")):
                table.setItem(i, column, text_item(ms(row.get(key)), mono_font(12, weight),
                                                   Colors.GREEN if best else Colors.TEXT))
            failed = row.get("failed", 0)
            table.setItem(i, 6, text_item(f"{failed} / {row.get('sent', 0)}", mono_font(12),
                                          Colors.YELLOW if failed else Colors.TEXT_MUTED))
        self.dns_recommendation.setText(self.recommendation_text(rows) if rows else "")

    def copy_dns_summary(self):
        if self.dns_result is not None:
            self.copy_text(dns_compare.as_text(self.dns_result))
            self.dns_status.setText(_("Summary copied"))

    # ------------------------------------------------------------ VPN comparison
    VPN_ROWS = (("public_ip", N_("Public address")), ("provider", N_("Provider")), ("latency", N_("Latency")),
                ("loss", N_("Packet loss")), ("jitter", N_("Jitter")), ("dns", N_("DNS")),
                ("adapters", N_("VPN adapter")))
    VPN_TONES = {"no_vpn_effect": "YELLOW", "vpn_ok": "GREEN", "vpn_slower": "YELLOW", "vpn_much_slower": "RED",
                 "vpn_loss": "RED", "incomplete": "TEXT_MUTED"}

    def build_vpn_compare(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.vpn_cancel_btn = button(_("Cancel"), "secondary", 32)
        self.vpn_cancel_btn.setEnabled(False)
        self.vpn_cancel_btn.clicked.connect(self.cancel_vpn_measure)
        self.vpn_clear_btn = button(_("Clear"), "secondary", 32)
        self.vpn_clear_btn.setEnabled(False)
        self.vpn_clear_btn.clicked.connect(self.clear_vpn)
        self.vpn_copy_summary = button(_("Copy summary"), "secondary", 32)
        self.vpn_copy_summary.setEnabled(False)
        self.vpn_copy_summary.clicked.connect(self.copy_vpn_summary)
        self.vpn_status = Label("", 12.5, color=Colors.TEXT_MUTED)
        layout.addLayout(hbox(self.vpn_cancel_btn, self.vpn_status, "stretch", self.vpn_clear_btn,
                              self.vpn_copy_summary))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        col = QVBoxLayout(holder)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)

        self.vpn_measure_btns = {}
        self.vpn_time = {}
        self.vpn_values = {}
        self.vpn_errors = {}
        cards = []
        for slot, title in (("before", _("Without VPN")), ("after", _("With VPN"))):
            card = Card()
            card.body.addWidget(section_label(title))
            btn = button(_("Measure"), "primary", 32)
            btn.clicked.connect(lambda _checked=False, which=slot: self.start_vpn_measure(which))
            self.vpn_measure_btns[slot] = btn
            self.vpn_time[slot] = Label(_("Not measured yet"), 12, color=Colors.TEXT_MUTED)
            card.body.addLayout(hbox(btn, self.vpn_time[slot], "stretch"))
            grid = QGridLayout()
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            self.vpn_values[slot] = {}
            for row, (key, name) in enumerate(self.VPN_ROWS):
                grid.addWidget(Label(_(name), 12, color=Colors.TEXT_MUTED), row, 0)
                value = Label("—", 12.5, color=Colors.TEXT_STRONG, mono=True)
                value.setTextInteractionFlags(Qt.TextSelectableByMouse)
                value.setWordWrap(True)
                grid.addWidget(value, row, 1)
                self.vpn_values[slot][key] = value
            card.body.addLayout(grid)
            errors = Label("", 11.5, color=Colors.TEXT_MUTED)
            errors.setWordWrap(True)
            errors.setVisible(False)
            self.vpn_errors[slot] = errors
            card.body.addWidget(errors)
            cards.append(card)
        hint = Label(_("Connect your VPN, then measure again."), 12.5, color=Colors.TEXT_MUTED)
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        # Before / hint / after side by side; stacked on a narrow (portrait) window
        row = ReflowRow(12)
        row.add(cards[0], 1)
        row.add(hint, width=150)
        row.add(cards[1], 1)
        col.addWidget(row)

        self.vpn_result_card = Card()
        self.vpn_result_card.body.addWidget(section_label(_("What the VPN changes")))
        self.vpn_badge = Badge("", Colors.TEXT_MUTED)
        self.vpn_badge.setFont(ui_font(13, 600))
        self.vpn_result_card.body.addLayout(hbox(self.vpn_badge, "stretch"))
        self.vpn_explanation = Label("", 12.5, color=Colors.TEXT)
        self.vpn_explanation.setWordWrap(True)
        self.vpn_result_card.body.addWidget(self.vpn_explanation)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        self.vpn_deltas = {}
        for row_index, (key, name) in enumerate((("public_ip", N_("Public address")), ("provider", N_("Provider")),
                                                  ("latency", N_("Latency")), ("loss", N_("Packet loss")),
                                                  ("jitter", N_("Jitter")), ("dns", N_("DNS")))):
            grid.addWidget(Label(_(name), 12, color=Colors.TEXT_MUTED), row_index, 0)
            value = Label("—", 12.5, color=Colors.TEXT_STRONG, mono=True)
            grid.addWidget(value, row_index, 1)
            self.vpn_deltas[key] = value
        self.vpn_result_card.body.addLayout(grid)
        self.vpn_notes = Label("", 12, color=Colors.TEXT_MUTED)
        self.vpn_notes.setWordWrap(True)
        self.vpn_result_card.body.addWidget(self.vpn_notes)
        self.vpn_result_card.setVisible(False)
        col.addWidget(self.vpn_result_card)
        col.addStretch(1)
        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)
        return page

    def start_vpn_measure(self, slot):
        if self.vpn_running:
            return
        self.vpn_running = True
        self.vpn_slot = slot
        self.vpn_cancel.clear()
        for btn in self.vpn_measure_btns.values():
            btn.setEnabled(False)
        self.vpn_cancel_btn.setEnabled(True)
        self.vpn_clear_btn.setEnabled(False)
        self.vpn_status.setText(_("Measuring…"))
        self.update_running()
        cancel = self.vpn_cancel
        progress = self.vpn_progress.emit      # called on the worker thread; the signal hops to the GUI thread
        label = "Without VPN" if slot == "before" else "With VPN"
        self.run_worker(lambda: vpn_compare.measure(label, progress=progress, cancel=cancel),
                        lambda snapshot, which=slot: self.on_vpn_result(which, snapshot), self.on_vpn_failed)

    def cancel_vpn_measure(self):
        self.vpn_cancel.set()
        self.vpn_cancel_btn.setEnabled(False)
        if self.vpn_running:
            self.vpn_status.setText(_("Cancelling…"))

    def end_vpn_measure(self):
        self.vpn_running = False
        self.vpn_slot = None
        for btn in self.vpn_measure_btns.values():
            btn.setEnabled(True)
        self.vpn_cancel_btn.setEnabled(False)
        self.vpn_clear_btn.setEnabled(any(self.vpn_snapshots.values()))
        self.update_running()

    def on_vpn_progress(self, step):
        if self.vpn_running and not self.vpn_cancel.is_set():
            self.vpn_status.setText(_(step))

    def on_vpn_failed(self, message):
        self.end_vpn_measure()
        self.vpn_status.setText(_("The measurement failed: {message}").format(message=message))

    def on_vpn_result(self, slot, snapshot):
        cancelled = self.vpn_cancel.is_set()
        self.end_vpn_measure()
        if cancelled:
            self.vpn_status.setText(_("Cancelled"))      # a partial snapshot is not kept
            return
        try:
            self.vpn_snapshots[slot] = snapshot
            self.show_vpn_snapshot(slot, snapshot)
            self.update_vpn_result()
        except Exception as exc:  # a malformed snapshot must not leave the page stuck
            self.vpn_snapshots[slot] = None
            self.vpn_status.setText(_("The measurement failed: {message}").format(message=exc))
            return
        self.vpn_clear_btn.setEnabled(True)
        self.vpn_copy_summary.setEnabled(True)
        self.vpn_status.setText(_("Done"))

    @staticmethod
    def vpn_ms(value):
        return "—" if value is None else f"{value:.1f} ms"

    def show_vpn_snapshot(self, slot, snap):
        lat = snap.get("latency") or {}
        dns = snap.get("dns") or {}
        loss = lat.get("loss_pct")
        values = self.vpn_values[slot]
        values["public_ip"].setText(snap.get("public_ip") or "—")
        values["provider"].setText(snap.get("provider") or "—")
        values["latency"].setText(self.vpn_ms(lat.get("avg_ms")))
        values["loss"].setText("—" if loss is None else f"{loss:.1f} %")
        values["jitter"].setText(self.vpn_ms(lat.get("jitter_ms")))
        values["dns"].setText(self.vpn_ms(dns.get("median_ms")) + (f" ({dns['server']})" if dns.get("server") else ""))
        values["adapters"].setText(", ".join(snap.get("vpn_adapters") or []) or _("none"))
        self.vpn_time[slot].setText(_("Measured at {time}").format(time=str(snap.get("time") or "")[11:19] or "—"))
        errors = snap.get("errors") or []
        self.vpn_errors[slot].setText("\n".join(f"• {e}" for e in errors))
        self.vpn_errors[slot].setVisible(bool(errors))

    @staticmethod
    def vpn_changed_text(value):
        return "—" if value is None else (_("changed") if value else _("unchanged"))

    def update_vpn_result(self):
        before, after = self.vpn_snapshots["before"], self.vpn_snapshots["after"]
        if not before or not after:
            self.vpn_result = None
            self.vpn_result_card.setVisible(False)
            return
        result = vpn_compare.compare(before, after)
        self.vpn_result = result
        verdict = result["verdict"] if result["verdict"] in vpn_compare.VERDICT_LABELS else "incomplete"
        self.vpn_badge.setText(_(vpn_compare.VERDICT_LABELS[verdict]))
        self.vpn_badge.set_tone(getattr(Colors, self.VPN_TONES[verdict]))
        self.vpn_explanation.setText(_(vpn_compare.VERDICT_EXPLANATIONS[verdict]))
        deltas = self.vpn_deltas
        deltas["public_ip"].setText(self.vpn_changed_text(result["ip_changed"]))
        deltas["provider"].setText(self.vpn_changed_text(result["provider_changed"]))
        deltas["latency"].setText(vpn_compare.signed(result["latency_delta_ms"], "ms"))
        deltas["loss"].setText(vpn_compare.signed(result["loss_delta_pct"], "%"))
        deltas["jitter"].setText(vpn_compare.signed(result["jitter_delta_ms"], "ms"))
        deltas["dns"].setText(vpn_compare.signed(result["dns_delta_ms"], "ms"))
        notes = result.get("notes") or []
        self.vpn_notes.setText("\n".join(f"• {_(n)}" for n in notes))
        self.vpn_notes.setVisible(bool(notes))
        self.vpn_result_card.setVisible(True)

    def clear_vpn(self):
        if self.vpn_running:
            return
        self.vpn_snapshots = {"before": None, "after": None}
        self.vpn_result = None
        for slot in ("before", "after"):
            for label in self.vpn_values[slot].values():
                label.setText("—")
            self.vpn_time[slot].setText(_("Not measured yet"))
            self.vpn_errors[slot].setText("")
            self.vpn_errors[slot].setVisible(False)
        self.vpn_result_card.setVisible(False)
        self.vpn_clear_btn.setEnabled(False)
        self.vpn_copy_summary.setEnabled(False)
        self.vpn_status.setText("")

    def copy_vpn_summary(self):
        before, after = self.vpn_snapshots["before"], self.vpn_snapshots["after"]
        if before or after:
            self.copy_text(vpn_compare.as_text(before, after, self.vpn_result))
            self.vpn_status.setText(_("Summary copied"))

    def cleanup(self):
        self.ip_cancel.set()
        self.dns_cancel.set()
        self.scan_cancel.set()
        self.vpn_cancel.set()
        for worker in list(self.workers):
            finish_thread(worker, 5000)
