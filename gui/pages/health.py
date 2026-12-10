"""Network health: configuration scan (VPN leftovers, dead DNS, proxy, MTU) and a connection monitor."""
import csv
import logging
import os
import threading
from datetime import datetime

from PySide6.QtCore import Qt, QThread, QStandardPaths, QRectF, QPointF, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QButtonGroup, QComboBox,
                             QScrollArea, QFrame, QTableWidgetItem, QSizePolicy, QMessageBox,
                             QDialog, QPlainTextEdit, QApplication)
from PySide6.QtCore import QTimer

from gui.file_dialogs import get_existing_directory, get_save_file_name
from gui.file_actions import open_local_file  # noqa: F401  (patched by tests)
from gui.app_settings import app_settings
from gui.pages.base import Page, finish_thread
from gui.recent import recent_store
from gui.styles.modern_theme import Colors, mono_font, ui_font
from utils.i18n import _, N_
from utils import i18n
from gui.widgets.common import (Card, Label, LineInput, EmptyPane, StatusDot, PulseDot, section_label, button,
                                link_button, hbox, make_table, clear_layout, set_prop, cell_widget)
from gui.widgets.charts import _dashed_pen
from gui.widgets.responsive import FlowLayout, ReflowRow
from network import health, wifi, wifi_walk
from network.monitor import ConnectionMonitor, SessionRecorder, session_markdown, write_session_report_files
from network.system_tools import SystemTools
from network.wifi_walk import WalkSession

def status_colors():
    """Status token colours, resolved at call time so an in-process theme switch is honoured."""
    return {"ok": Colors.GREEN, "info": Colors.BLUE, "warn": Colors.YELLOW, "fail": Colors.RED}


STATUS_LABELS = {"ok": N_("OK"), "info": N_("Info"), "warn": N_("Check"), "fail": N_("Problem")}
TARGET_TITLES = {"gateway": N_("Gateway"), "dns": "DNS", "internet": N_("Internet"), "custom": N_("Custom host")}
ACTION_LABELS = {"flush_dns": N_("Flush DNS"), "renew_ip": N_("Renew IP")}


class ScanThread(QThread):
    progress = Signal(str, object)
    done = Signal(list)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cancel_event = threading.Event()

    def cancel(self):
        """Stop before the next check starts (a check that is already running still finishes)."""
        self.cancel_event.set()

    def run(self):
        try:
            results = health.run_scan(self.progress.emit, cancel=self.cancel_event)
        except Exception as exc:
            logging.getLogger(__name__).exception("Network health scan failed")
            self.failed.emit(str(exc) or exc.__class__.__name__)
            return
        self.done.emit(results)


class MonitorThread(QThread):
    event = Signal(str, object)

    def __init__(self, monitor, parent=None):
        super().__init__(parent)
        self.monitor = monitor
        monitor.callback = self.event.emit
        self.error = None

    def run(self):
        try:
            self.monitor.run()
        except Exception as exc:
            # finished still fires, and on_monitor_stopped resets the page; the message is shown there
            logging.getLogger(__name__).exception("Connection monitor failed")
            self.error = str(exc) or exc.__class__.__name__

    def stop(self):
        self.monitor.stop()


class ActionThread(QThread):
    done = Signal(str, bool, str)

    def __init__(self, action, parent=None):
        super().__init__(parent)
        self.action = action

    def run(self):
        try:
            tools = SystemTools()
            ok, output = tools.flush_dns() if self.action == "flush_dns" else tools.renew_ip()
        except Exception as exc:
            logging.getLogger(__name__).exception("Health action %s failed", self.action)
            ok, output = False, str(exc) or exc.__class__.__name__
        self.done.emit(self.action, ok, output)


class AvailabilityTimeline(QWidget):
    """One row per target: a thin cell per probe, green when it answered, red when not."""

    def __init__(self, capacity=600, parent=None):
        super().__init__(parent)
        self.capacity = capacity
        self.rows = {}
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def reset(self):
        self.rows = {}
        self.update()

    def add(self, results):
        for target, result in results.items():
            row = self.rows.setdefault(target, [])
            row.append(result["ok"])
            del row[:-self.capacity]
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        label_w = 86
        targets = list(self.rows)
        if not targets:
            p.setPen(QColor(Colors.TEXT_MUTED))
            p.setFont(ui_font(12))
            p.drawText(self.rect(), Qt.AlignCenter, _("Start the monitor to see availability over time"))
            return
        row_h = min(26.0, (self.height() - 18) / len(targets))
        width = self.width() - label_w
        cell = width / self.capacity
        for i, target in enumerate(targets):
            y = i * row_h
            p.setPen(QColor(Colors.TEXT_MUTED))
            p.setFont(ui_font(11.5))
            p.drawText(QRectF(0, y, label_w - 8, row_h - 6), Qt.AlignVCenter | Qt.AlignLeft,
                       _(TARGET_TITLES.get(target, target)))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(Colors.BG_SUNKEN))
            p.drawRect(QRectF(label_w, y + 3, width, row_h - 10))
            values = self.rows[target]
            offset = self.capacity - len(values)
            for j, ok in enumerate(values):
                p.setBrush(QColor(Colors.GREEN if ok else Colors.RED))
                p.drawRect(QRectF(label_w + (offset + j) * cell, y + 3, max(cell, 1.0), row_h - 10))
        p.setPen(QColor(Colors.TEXT_MUTED))
        p.setFont(mono_font(10.5))
        p.drawText(QRectF(label_w, self.height() - 16, width, 14), Qt.AlignLeft,
                   _("−{count} probes").format(count=self.capacity))
        p.drawText(QRectF(label_w, self.height() - 16, width, 14), Qt.AlignRight, _("now"))


LOCATION_SETTINGS = "ms-settings:privacy-location"
QUALITY_LABELS = {"good": N_("Good"), "fair": N_("Fair"), "weak": N_("Weak"), "none": N_("No data")}


def quality_color(quality):
    return {"good": Colors.GREEN, "fair": Colors.YELLOW, "weak": Colors.RED}.get(quality, Colors.TEXT_FAINT)


def short_bssid(bssid):
    """Last three bytes of an access point address, e.g. '…dd:ee:01' (the full address is in the reports)."""
    return "…" + bssid[-8:] if bssid and len(bssid) > 8 else (bssid or "—")


class WalkThread(QThread):
    """Reads wifi_status() every `interval` seconds off the GUI thread and emits each sample."""
    sample = Signal(object, object)     # (this thread, wifi_status() dict)
    ended = Signal(object)              # (this thread) emitted last in run(); the page's staleness check uses it

    def __init__(self, interval, parent=None):
        super().__init__(parent)
        self.interval = interval
        self.stop_event = threading.Event()

    def stop(self):
        self.stop_event.set()

    def run(self):
        try:
            while not self.stop_event.is_set():
                try:
                    status = wifi.wifi_status()
                except Exception as exc:   # wifi_status() never raises; a worker must not die silently anyway
                    logging.getLogger(__name__).exception("Wi-Fi walk sample failed")
                    status = {"connected": False, "available": False, "reason": "error",
                              "message": str(exc) or exc.__class__.__name__}
                if self.stop_event.is_set():
                    break
                self.sample.emit(self, status)
                self.stop_event.wait(self.interval)
        finally:
            self.ended.emit(self)


class WalkChart(QWidget):
    """Signal (dBm) over time with dashed quality lines and vertical markers for spots and roams."""
    Y_MIN, Y_MAX = -100.0, -30.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points = []     # (seconds, dBm or None when not connected)
        self.markers = []    # (seconds, "spot" | "roam", label)
        self.setMinimumHeight(170)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def reset(self):
        self.points, self.markers = [], []
        self.update()

    def add(self, seconds, dbm):
        self.points.append((seconds, dbm))
        self.update()

    def set_markers(self, markers):
        self.markers = list(markers)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.points:
            p.setPen(QColor(Colors.TEXT_MUTED))
            p.setFont(ui_font(12))
            p.drawText(self.rect(), Qt.AlignCenter, _("Start the walk to see the signal over time"))
            return
        left, top, bottom = 44, 18, 22
        plot = QRectF(left, top, self.width() - left - 8, self.height() - top - bottom)
        x_max = max(30.0, self.points[-1][0])

        def x_of(seconds):
            return plot.left() + plot.width() * min(seconds, x_max) / x_max

        def y_of(dbm):
            clamped = max(self.Y_MIN, min(self.Y_MAX, dbm))
            return plot.bottom() - plot.height() * (clamped - self.Y_MIN) / (self.Y_MAX - self.Y_MIN)

        p.setFont(mono_font(10.5))
        p.setPen(QPen(QColor(Colors.BORDER), 1))
        p.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))
        for level in (wifi_walk.GOOD_DBM, wifi_walk.FAIR_DBM):
            y = y_of(level)
            p.setPen(_dashed_pen(Colors.BORDER, 1, (2, 3)))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(Colors.TEXT_MUTED))
            p.drawText(QRectF(0, y - 8, left - 6, 16), Qt.AlignRight | Qt.AlignVCenter, f"{level}")
        p.setPen(QColor(Colors.TEXT_MUTED))
        footer = QRectF(plot.left(), self.height() - bottom + 4, plot.width(), bottom - 4)
        p.drawText(footer, Qt.AlignLeft | Qt.AlignVCenter, "0:00")
        p.drawText(footer, Qt.AlignRight | Qt.AlignVCenter, wifi_walk.format_duration(x_max))
        p.drawText(QRectF(0, 0, left - 6, top), Qt.AlignRight | Qt.AlignVCenter, "dBm")

        for seconds, kind, label in self.markers:
            color = Colors.BLUE if kind == "spot" else Colors.YELLOW
            x = x_of(seconds)
            p.setPen(_dashed_pen(color, 1, (4, 3)))
            p.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            if kind == "spot":
                p.setPen(QColor(color))
                p.drawText(QRectF(x + 3, 0, 120, top), Qt.AlignLeft | Qt.AlignVCenter, label)

        pen = QPen(QColor(Colors.BLUE), 1.8)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        path = None
        for seconds, dbm in self.points:
            if dbm is None:
                if path is not None:
                    p.drawPath(path)
                path = None
                continue
            point = QPointF(x_of(seconds), y_of(dbm))
            if path is None:
                path = QPainterPath(point)
                path.lineTo(point)
            else:
                path.lineTo(point)
        if path is not None:
            p.drawPath(path)


class TargetCard(Card):
    def __init__(self, title):
        super().__init__(margins=(14, 10, 14, 10), spacing=3)
        self.dot = StatusDot(Colors.TEXT_FAINT, 8)
        self.title = Label(title, 12.5, 600, Colors.TEXT_STRONG)
        self.address = Label("", 11, color=Colors.TEXT_MUTED, mono=True)
        self.body.addLayout(hbox(self.dot, self.title, "stretch", self.address, spacing=6))
        self.value = Label("—", 18, 400, Colors.TEXT_FAINT, mono=True)
        self.detail = Label("", 11.5, color=Colors.TEXT_MUTED)
        self.body.addWidget(self.value)
        self.body.addWidget(self.detail)

    def update_result(self, result, stat, outages):
        self.dot.set_state(Colors.GREEN if result["ok"] else Colors.RED)
        self.address.setText(result.get("address", ""))
        if result["ok"]:
            self.value.setText(f"{result['ms']:.1f} ms" if result["ms"] is not None else _("ok"))
            self.value.set_color(Colors.TEXT_STRONG)
        else:
            self.value.setText(_("no reply"))
            self.value.set_color(Colors.RED)
        loss = 100 * (stat["sent"] - stat["ok"]) / stat["sent"] if stat["sent"] else 0
        self.detail.setText(
            _("{loss}% lost · {count} outage").format(loss=f"{loss:.1f}", count=outages) if outages == 1
            else _("{loss}% lost · {count} outages").format(loss=f"{loss:.1f}", count=outages))


def report_files(md_path):
    """{'md', 'csv', 'html'} next to a saved session report, for the files that exist."""
    if not md_path:
        return {}
    base = os.path.splitext(md_path)[0]
    return {k: base + "." + k for k in ("html", "md", "csv") if os.path.exists(base + "." + k)}


class ReportDialog(QDialog):
    """Shows a session report with open-report, copy and open-file actions."""

    def __init__(self, text, path=None, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)   # shown modeless; do not pile up hidden dialogs
        self.setWindowTitle(_("Monitor session report"))
        self.resize(900, 640)
        self.setStyleSheet(f"QDialog {{ background: {Colors.BG}; }}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        view = QPlainTextEdit(text)
        view.setReadOnly(True)
        view.setFont(mono_font(11.5))
        view.setStyleSheet(f"QPlainTextEdit {{ border: 1px solid {Colors.BORDER}; border-radius: 8px; }}")
        layout.addWidget(view, 1)
        files = report_files(path)
        buttons = []
        if files.get("html"):
            open_report = button(_("Open report"), "primary", 32)
            open_report.setToolTip(_("Open the HTML report in your browser"))
            open_report.clicked.connect(lambda: open_local_file(files["html"]))
            buttons.append(open_report)
        copy = button(_("Copy report"), "secondary" if buttons else "primary", 32)
        copy.clicked.connect(lambda: QApplication.clipboard().setText(text))
        buttons.append(copy)
        if files.get("md"):
            open_file = button(_("Open file"), "secondary", 32)
            open_file.setToolTip(_("Open the Markdown report"))
            open_file.clicked.connect(lambda: open_local_file(files["md"]))
            buttons.append(open_file)
        if files:
            folder = os.path.dirname(os.path.abspath(next(iter(files.values()))))
            open_folder = button(_("Open folder"), "secondary", 32)
            open_folder.clicked.connect(lambda: open_local_file(folder))
            buttons.append(open_folder)
        close = button(_("Close"), "secondary", 32)
        close.clicked.connect(self.accept)
        if files:
            # One line for all files: 'folder: name.html · .md · .csv'
            ordered = [files[k] for k in ("html", "md", "csv") if k in files]
            names = [os.path.basename(ordered[0])] + [os.path.splitext(p)[1] for p in ordered[1:]]
            # File names only: a long folder path would widen the dialog; the folder is in the tooltip
            path_text = _("Saved:") + " " + " · ".join(names)
        else:
            path_text = os.path.basename(path) if path else ""
        path_label = Label(path_text, 11, color=Colors.TEXT_MUTED, mono=True)
        path_label.setWordWrap(True)
        path_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        path_label.setToolTip("\n".join(files.values()) if files else (path or ""))
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.files = files
        row = hbox(*buttons, 10, path_label, close, spacing=8)
        row.setStretchFactor(path_label, 1)
        layout.addLayout(row)


class HealthPage(Page):
    WALK_INTERVAL = 1.0     # seconds between Wi-Fi samples during a walk test (tests make it tiny)

    def __init__(self):
        super().__init__(_("Network health"))
        self.settings = app_settings("Health")
        self.scan_thread = None
        self.monitor_thread = None
        self.monitor = None
        self.action_thread = None
        self.walk_thread = None
        self.walk_session = None       # created with the first usable sample
        self.walk_stopping = False
        self.walk_problem = None       # (kind, message) when the first sample showed the walk cannot run
        self.walk_limit_hit = False
        self.scan_results = []
        self.recorder = None
        self.session_owns_monitor = False
        self.last_session_text = ""
        self.record_timer = QTimer(self)
        self.record_timer.timeout.connect(self.update_recording_status)

        self.tab_group = QButtonGroup(self)
        for index, text in enumerate((_("Health scan"), _("Connection monitor"), _("Wi-Fi walk test"))):
            tab = button(text, "tab", 47)
            tab.setCheckable(True)
            self.tab_group.addButton(tab, index)
            self.header.tabs.addWidget(tab)
        self.tab_group.idClicked.connect(self.show_tab)
        self.header.subtitle.setVisible(False)
        self.body.setContentsMargins(20, 14, 20, 16)
        self.stack = QStackedWidget()
        self.body.addWidget(self.stack, 1)
        self.stack.addWidget(self.build_scan())
        self.stack.addWidget(self.build_monitor())
        self.stack.addWidget(self.build_walk())
        self.tab_group.button(0).setChecked(True)

    def show_tab(self, index):
        self.stack.setCurrentIndex(index)
        # The scan summary belongs to the scan tab only
        self.header.subtitle.setVisible(index == 0 and bool(self.scan_results))

    # ================================================================ scan
    def build_scan(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        bar = Card(margins=(14, 12, 14, 12))
        intro = Label(_("Looks for problems that ping tests miss: routes or DNS servers left by a removed VPN, "
                        "virtual adapters, proxies, MTU black holes, broken IPv6."), 12.5, color=Colors.TEXT)
        intro.setWordWrap(True)
        self.scan_btn = button(_("Run scan"), "primary", 34, width=150)
        self.scan_btn.clicked.connect(self.start_scan)
        self.copy_scan_btn = button(_("Copy report"), "secondary", 34)
        self.copy_scan_btn.clicked.connect(self.copy_scan_report)
        self.export_scan_btn = button(_("Export report"), "secondary", 34)
        self.export_scan_btn.clicked.connect(self.export_scan_report)
        self.copy_scan_btn.setEnabled(False)
        self.export_scan_btn.setEnabled(False)
        # The buttons go under the text when the window is too narrow for both on one line
        intro.setMinimumWidth(320)
        scan_buttons = QWidget()
        scan_buttons.setLayout(hbox(self.copy_scan_btn, self.export_scan_btn, self.scan_btn, spacing=8))
        scan_row = ReflowRow(12)
        scan_row.add(intro, 1)
        scan_row.add(scan_buttons)
        bar.body.addWidget(scan_row)
        layout.addWidget(bar)

        self.scan_views = QStackedWidget()
        self.scan_empty = EmptyPane(_("No scan yet"), _("About 5–15 seconds. Nothing is changed on your system."))
        self.scan_views.addWidget(self.scan_empty)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        self.scan_rows = QVBoxLayout(holder)
        self.scan_rows.setContentsMargins(0, 0, 0, 0)
        self.scan_rows.setSpacing(10)
        scroll.setWidget(holder)
        self.scan_views.addWidget(scroll)
        self.scan_list = scroll
        layout.addWidget(self.scan_views, 1)
        return page

    def start_scan(self):
        if self.scan_thread and self.scan_thread.isRunning():
            return
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText(_("Scanning…"))
        self.copy_scan_btn.setEnabled(False)
        self.export_scan_btn.setEnabled(False)
        self.set_running(True)
        clear_layout(self.scan_rows)
        self.scan_results = []
        self.pending = {}
        for check_id, title, _func in health.CHECKS:
            row = self.result_row({"title": title, "status": "pending", "summary": _("waiting"), "details": [],
                                   "fix": "", "action": None})
            self.pending[check_id] = row
            self.scan_rows.addWidget(row)
        self.scan_rows.addStretch(1)
        self.scan_views.setCurrentWidget(self.scan_list)
        self.scan_thread = ScanThread(self)
        self.scan_thread.progress.connect(self.on_scan_progress)
        self.scan_thread.done.connect(self.on_scan_done)
        self.scan_thread.failed.connect(self.on_scan_failed)
        self.scan_thread.finished.connect(self.update_running)
        self.scan_thread.start()

    def scan_report_text(self):
        """The scan as plain text with a small header (app, version, date and time)."""
        from version import __display_version__
        header = f"Network Test Tool {__display_version__}\n{datetime.now():%Y-%m-%d %H:%M:%S}\n\n"
        return header + health.scan_as_text(self.scan_results) + "\n"

    def copy_scan_report(self):
        if self.scan_results:
            self.copy_text(self.scan_report_text())

    def export_scan_report(self):
        if not self.scan_results:
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.save_text(_("Export report"), f"health-scan-{stamp}.txt", self.scan_report_text())

    def on_scan_progress(self, check_id, result):
        row = self.pending.get(check_id)
        if not row:
            return
        index = self.scan_rows.indexOf(row)
        if result is None:
            row.summary.setText(_("checking…"))
            row.summary.set_color(Colors.BLUE)
            return
        new_row = self.result_row(result)
        self.scan_rows.insertWidget(index, new_row)
        row.deleteLater()
        self.pending[check_id] = new_row

    def on_scan_done(self, results):
        self.scan_results = results
        for check_id, row in list(self.pending.items()):
            if not any(r["id"] == check_id for r in results):
                row.deleteLater()   # check does not apply to this OS
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText(_("Run scan again"))
        self.copy_scan_btn.setEnabled(bool(results))
        self.export_scan_btn.setEnabled(bool(results))
        problems = [r for r in results if r["status"] in ("warn", "fail")]
        self.header.set_subtitle(_("Completed {time}").format(time=f"{datetime.now():%H:%M}") + " · "
                                 + (_("{count} item(s) to check").format(count=len(problems)) if problems
                                    else _("no problems found")))
        self.header.subtitle.setVisible(True)

    def on_scan_failed(self, message):
        for row in list(self.pending.values()):
            row.deleteLater()
        self.pending = {}
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText(_("Run scan again"))
        self.header.set_subtitle(_("Scan failed at {time}").format(time=f"{datetime.now():%H:%M}"))
        self.header.subtitle.setVisible(True)
        QMessageBox.warning(self, _("Network health scan"),
                            _("The scan could not be completed.") + f"\n\n{message}")

    def result_row(self, result):
        card = Card(margins=(14, 10, 14, 10), spacing=4)
        status = result["status"]
        color = status_colors().get(status, Colors.TEXT_FAINT)
        if status == "pending":
            dot = StatusDot(Colors.TEXT_FAINT, 8, "dashed")
            badge = Label("", 11, 600, Colors.TEXT_MUTED)
        else:
            dot = StatusDot(color, 8)
            badge = Label(i18n.upper(_(STATUS_LABELS[status])), 11, 600, color)
        title = Label(_(result["title"]), 13, 600, Colors.TEXT_STRONG)
        title.setFixedWidth(210)
        summary = Label(result["summary"], 12.5, color=Colors.TEXT)
        summary.setWordWrap(True)
        top = hbox(dot, title, summary, spacing=10)
        top.setStretchFactor(summary, 1)
        if result.get("action"):
            action = button(_(ACTION_LABELS[result["action"]]), "ghost", 28)
            action.clicked.connect(lambda _=False, a=result["action"], b=action: self.run_action(a, b))
            top.addWidget(action)
        badge.setFixedWidth(70)
        badge.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(badge)
        card.body.addLayout(top)
        if status in ("warn", "fail") and result["status"] != "pending":
            card.setStyleSheet(f"QFrame[card=\"card\"] {{ border-color: {color}; }}")
        for line in result.get("details", [])[:8]:
            detail = Label(line, 11.5, color=Colors.TEXT_MUTED, mono=True)
            detail.setWordWrap(True)
            detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
            detail.setContentsMargins(242, 0, 0, 0)
            card.body.addWidget(detail)
        if result.get("fix"):
            fix = Label(_("Fix:") + " " + result["fix"], 12, color=Colors.YELLOW if status != "ok" else Colors.TEXT_MUTED)
            fix.setWordWrap(True)
            fix.setContentsMargins(242, 2, 0, 0)
            card.body.addWidget(fix)
        card.summary = summary
        return card

    def run_action(self, action, btn):
        if self.action_thread and self.action_thread.isRunning():
            return
        btn.setEnabled(False)
        btn.setText(_("Working…"))
        self.action_thread = ActionThread(action, self)
        self.action_thread.done.connect(lambda a, ok, out, b=btn: self.on_action_done(a, ok, out, b))
        self.action_thread.start()

    def on_action_done(self, action, ok, output, btn):
        try:
            btn.setEnabled(True)
            btn.setText(_(ACTION_LABELS[action]))
        except RuntimeError:
            pass   # the row was rebuilt meanwhile
        if ok:
            QMessageBox.information(self, _(ACTION_LABELS[action]),
                                    _("Done.") + f"\n\n{output.strip()}\n\n" + _("Run the scan again to check the result."))
        else:
            QMessageBox.warning(self, _(ACTION_LABELS[action]), _("Failed.") + f"\n\n{output.strip()}")

    # ================================================================ monitor
    def build_monitor(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        control = Card(margins=(14, 12, 14, 12), spacing=10)
        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["1 s", "2 s", "5 s", "10 s"])
        self.threshold_combo = QComboBox()
        self.threshold_combo.addItems([_("1 failed probe"), _("2 failed probes"), _("3 failed probes")])
        self.threshold_combo.setCurrentIndex(1)
        for combo, width in ((self.interval_combo, 80), (self.threshold_combo, 150)):
            combo.setFont(ui_font(12))
            combo.setFixedSize(width, 30)
        self.extra_host = LineInput(_("optional, e.g. a game or work server"), height=30)
        self.extra_host.setFixedWidth(260)
        self.monitor_btn = button(_("Start monitor"), "primary", 32)
        self.monitor_btn.clicked.connect(self.toggle_monitor)
        # Each label stays with its control; the groups wrap onto more lines on a narrow window
        settings_host = QWidget()
        settings_row = FlowLayout(settings_host, spacing=16, line_spacing=8)
        for items in ((Label(_("Probe every"), 12, color=Colors.TEXT_MUTED), self.interval_combo),
                      (Label(_("Outage after"), 12, color=Colors.TEXT_MUTED), self.threshold_combo),
                      (Label(_("Extra host"), 12, color=Colors.TEXT_MUTED), self.extra_host)):
            group = QWidget()
            group.setLayout(hbox(*items, spacing=6))
            settings_row.addWidget(group)
        settings_line = hbox(settings_host, self.monitor_btn, spacing=6)
        settings_line.setStretchFactor(settings_host, 1)
        settings_line.setAlignment(self.monitor_btn, Qt.AlignTop)
        control.body.addLayout(settings_line)
        documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser("~")
        self.log_folder = LineInput(_("Log folder"), height=30)
        self.log_folder.setText(self.settings.value("log_folder", os.path.join(documents, "network-test-tool"),
                                                    type=str))
        browse = button(_("Browse…"), "secondary", 30)
        browse.clicked.connect(self.choose_log_folder)
        self.open_log = link_button(_("Open log folder"))
        self.open_log.clicked.connect(lambda: open_local_file(
            os.path.expanduser(self.log_folder.text())))
        control.body.addLayout(hbox(Label(_("Save CSV log to"), 12, color=Colors.TEXT_MUTED), self.log_folder, browse,
                                    self.open_log, spacing=6))
        self.monitor_pulse = PulseDot(Colors.GREEN, 8)
        self.monitor_pulse.setVisible(False)
        self.monitor_status = Label(_("Stopped. The monitor keeps running when you switch pages."), 12,
                                    color=Colors.TEXT_MUTED)
        self.monitor_status.setWordWrap(True)
        control.body.addLayout(hbox(self.monitor_pulse, self.monitor_status, "stretch", spacing=6))
        layout.addWidget(control)

        record = Card(margins=(14, 10, 14, 10))
        self.session_label = LineInput(_("Session label (optional), e.g. \"video call\" or \"evening drops\""),
                                       height=30, mono=False)
        self.session_label.setMinimumWidth(180)
        self.session_label.setMaximumWidth(330)
        self.record_dot = PulseDot(Colors.RED, 9)
        self.record_dot.setVisible(False)
        self.record_status = Label(_("Record a session to get a report for just that time window. The monitor keeps "
                                     "logging either way."), 12, color=Colors.TEXT_MUTED)
        self.record_status.setWordWrap(True)   # wraps instead of widening the page on a narrow window
        self.record_btn = button(_("Start recording"), "secondary", 32)
        self.record_btn.clicked.connect(self.toggle_recording)
        record_row = hbox(section_label(_("Session")), 6, self.session_label, 8, self.record_dot,
                          self.record_status, self.record_btn, spacing=6)
        record_row.setStretchFactor(self.session_label, 1)
        record_row.setStretchFactor(self.record_status, 2)
        record.body.addLayout(record_row)
        layout.addWidget(record)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.target_cards = {}
        for key in ("gateway", "dns", "internet", "custom"):
            card = TargetCard(_(TARGET_TITLES[key]))
            cards.addWidget(card, 1)
            self.target_cards[key] = card
        layout.addLayout(cards)

        timeline_card = Card(margins=(16, 12, 16, 10))
        timeline_card.body.addWidget(section_label(_("Availability")))
        self.timeline = AvailabilityTimeline()
        timeline_card.body.addWidget(self.timeline, 1)
        layout.addWidget(timeline_card, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.event_table = make_table([_("Time"), _("Event"), _("Layer"), _("Duration")], stretch_column=1)
        for column, width in ((0, 150), (2, 130), (3, 80)):
            self.event_table.horizontalHeader().resizeSection(column, width)
        self.event_table.setFixedHeight(190)
        bottom.addWidget(self.event_table, 3)
        self.session_table = make_table([_("Session"), _("Duration"), _("Verdict"), ""], stretch_column=2)
        for column, width in ((0, 150), (1, 80), (3, 70)):
            self.session_table.horizontalHeader().resizeSection(column, width)
        self.session_table.setFixedHeight(190)
        bottom.addWidget(self.session_table, 2)
        layout.addLayout(bottom)
        self.load_sessions()
        self.target_cards["custom"].setVisible(False)
        return page

    def report_folder(self):
        """Where session reports go: the log folder, or the default one when it is empty (an empty log
        folder only means the monitor writes no CSV log)."""
        folder = self.log_folder.text().strip()
        if not folder:
            documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser("~")
            folder = os.path.join(documents, "network-test-tool")
        return os.path.expanduser(folder)

    def choose_log_folder(self):
        folder = get_existing_directory(self, _("Choose log folder"), self.log_folder.text())
        if folder:
            self.log_folder.setText(folder)
            self.settings.setValue("log_folder", folder)

    def toggle_monitor(self):
        if self.monitor_thread and self.monitor_thread.isRunning():
            self.monitor_btn.setEnabled(False)
            self.monitor_btn.setText(_("Stopping…"))
            self.monitor_thread.stop()
            return
        folder = os.path.expanduser(self.log_folder.text().strip())
        self.settings.setValue("log_folder", folder)
        self.monitor = ConnectionMonitor(
            interval=float(self.interval_combo.currentText().split()[0]),
            fail_threshold=int(self.threshold_combo.currentText().split()[0]),
            extra_host=self.extra_host.text(), log_dir=folder or None)
        self.timeline.reset()
        self.event_table.setRowCount(0)
        self.target_cards["custom"].setVisible(bool(self.extra_host.text().strip()))
        self.monitor_thread = MonitorThread(self.monitor, self)
        self.monitor_thread.event.connect(self.on_monitor_event)
        self.monitor_thread.finished.connect(self.on_monitor_stopped)
        self.monitor_btn.setText(_("Stop monitor"))
        set_prop(self.monitor_btn, "variant", "stop")
        for widget in (self.interval_combo, self.threshold_combo, self.extra_host, self.log_folder):
            widget.setEnabled(False)
        self.monitor_pulse.setVisible(True)
        self.update_running()
        self.monitor_thread.start()

    def on_monitor_event(self, kind, data):
        if kind == "sample":
            results = data["results"]
            if self.recorder:
                self.recorder.add_sample(data["time"], results)
            self.timeline.add(results)
            outages = {}
            for event in self.monitor.events:
                if event["type"] == "outage":
                    outages[event["target"]] = outages.get(event["target"], 0) + 1
            for target, result in results.items():
                stat = self.monitor.stats.get(target, {"sent": 0, "ok": 0})
                self.target_cards[target].update_result(result, stat, outages.get(target, 0))
            elapsed = int((datetime.now() - self.monitor.started).total_seconds())
            log = (" · " + _("log {name}").format(name=os.path.basename(self.monitor.csv_path))
                   if self.monitor.csv_path else "")
            self.monitor_status.setText(
                _("Running for {time} · {rounds} rounds").format(
                    time=f"{elapsed // 3600:02d}:{elapsed // 60 % 60:02d}:{elapsed % 60:02d}",
                    rounds=self.monitor.samples) + log)
            self.monitor_status.set_color(Colors.GREEN)
        elif kind == "outage":
            self.add_event(data["start"], _("{target} stopped answering").format(
                               target=_(TARGET_TITLES.get(data['target'], data['target']))),
                           _(data["layer"]), _("ongoing"), Colors.RED)
        elif kind == "restore":
            self.add_event(data["end"], _("{target} is back").format(
                               target=_(TARGET_TITLES.get(data['target'], data['target']))),
                           _(data["layer"]), f"{data['duration']:.1f} s", Colors.GREEN)
        elif kind == "change":
            if self.recorder:
                self.recorder.add_change(data)
            self.add_event(data["time"], data["message"], _("Interface"), "", Colors.YELLOW)
        elif kind == "error":
            self.monitor_status.setText(str(data))
            self.monitor_status.set_color(Colors.RED)

    def add_event(self, when, text, layer, duration, color):
        self.event_table.insertRow(0)
        values = (when.replace("T", " "), text, layer, duration)
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setFont(mono_font(12) if column in (0, 3) else ui_font(12.5))
            item.setForeground(QColor(color if column == 1 else Colors.TEXT))
            self.event_table.setItem(0, column, item)

    def on_monitor_stopped(self):
        if self.recorder:
            self.finish_recording()
        self.monitor_btn.setEnabled(True)
        self.monitor_btn.setText(_("Start monitor"))
        set_prop(self.monitor_btn, "variant", "primary")
        for widget in (self.interval_combo, self.threshold_combo, self.extra_host, self.log_folder):
            widget.setEnabled(True)
        self.monitor_pulse.setVisible(False)
        if self.monitor:
            outages = sum(1 for e in self.monitor.events if e["type"] == "outage")
            self.monitor_status.setText(
                _("Stopped after {rounds} rounds · {outages} outage(s)").format(
                    rounds=self.monitor.samples, outages=outages)
                + (" · " + _("log {name}").format(name=os.path.basename(self.monitor.csv_path))
                   if self.monitor.csv_path else ""))
            self.monitor_status.set_color(Colors.TEXT_MUTED)
            error = getattr(self.monitor_thread, "error", None)
            if error:
                self.monitor_status.setText(_("Monitor stopped after an error: {error}").format(error=error))
                self.monitor_status.set_color(Colors.RED)
        self.update_running()

    # ================================================================ sessions
    def toggle_recording(self):
        if self.recorder:
            self.finish_recording()
            return
        monitor_running = bool(self.monitor_thread and self.monitor_thread.isRunning())
        self.session_owns_monitor = not monitor_running
        if not monitor_running:
            self.toggle_monitor()
        self.recorder = SessionRecorder(self.session_label.text(), fail_threshold=self.monitor.fail_threshold,
                                        interval=self.monitor.interval)
        self.record_btn.setText(_("Stop recording"))
        set_prop(self.record_btn, "variant", "stop")
        self.session_label.setEnabled(False)
        self.record_dot.setVisible(True)
        self.record_timer.start(1000)
        self.update_recording_status()
        self.update_running()

    def update_recording_status(self):
        if not self.recorder:
            return
        elapsed = int((datetime.now() - self.recorder.started).total_seconds())
        rounds = len(self.recorder.samples)
        internet = [r["internet"]["ok"] for _w, r in self.recorder.samples if "internet" in r]
        loss = 100 * internet.count(False) / len(internet) if internet else 0
        self.record_status.setText(
            _("Recording {time} · {rounds} rounds · {outages} outage(s) · {loss}% loss").format(
                time=f"{elapsed // 3600:02d}:{elapsed // 60 % 60:02d}:{elapsed % 60:02d}", rounds=rounds,
                outages=self.recorder.outage_count, loss=f"{loss:.1f}"))
        self.record_status.set_color(Colors.TEXT_STRONG)

    def finish_recording(self):
        recorder, self.recorder = self.recorder, None
        self.record_timer.stop()
        report = recorder.stop()
        folder = self.report_folder()
        path = None
        save_error = None
        try:
            path = write_session_report_files(recorder, report, folder)["md"]
        except OSError as e:
            save_error = _("Could not save the report: {error}").format(error=e)
        text = session_markdown(report)
        self.last_session_text = text
        summary = recorder.summary_line(report)
        recent_store().add('monitor', report['label'] or _("Connection monitor"), summary,
                           {"report": report, "file": path})
        self.record_btn.setText(_("Start recording"))
        set_prop(self.record_btn, "variant", "secondary")
        self.session_label.setEnabled(True)
        self.record_dot.setVisible(False)
        if save_error:
            self.record_status.setText(save_error + " · " + _("Last session: {verdict}").format(verdict=_(report['verdict'])))
            self.record_status.set_color(Colors.RED)
        else:
            self.record_status.setText(_("Last session: {verdict}").format(verdict=_(report['verdict'])) + f" · {summary}")
            self.record_status.set_color(Colors.RED if report['outages'] else Colors.GREEN)
        self.load_sessions()
        if self.session_owns_monitor and self.monitor_thread and self.monitor_thread.isRunning():
            self.toggle_monitor()
        self.session_owns_monitor = False
        self.update_running()
        ReportDialog(text, path, self).show()

    def load_sessions(self):
        entries = recent_store().items('monitor')[:20]
        self.session_table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            report = entry['data'].get('report', {})
            when = datetime.fromisoformat(report.get('started', entry['time']))
            label = f"{when:%d.%m %H:%M}" + (f" · {report['label']}" if report.get('label') else "")
            duration = report.get('duration_s', 0)
            verdict_color = Colors.RED if report.get('outages') else Colors.GREEN
            for column, (text, color, font) in enumerate((
                    (label, Colors.TEXT_STRONG, ui_font(12.5)),
                    (f"{duration // 60}m {duration % 60:02d}s", Colors.TEXT, mono_font(12)),
                    (_(report.get('verdict', '')), verdict_color, ui_font(12.5)))):
                item = QTableWidgetItem(text)
                item.setForeground(QColor(color))
                item.setFont(font)
                self.session_table.setItem(row, column, item)
            view = link_button(_("Report"))
            view.clicked.connect(lambda _=False, e=entry['id']: self.show_session(e))
            self.session_table.setCellWidget(row, 3, cell_widget(view))

    def show_session(self, entry_id):
        entry = recent_store().get(entry_id)
        if entry:
            data = entry['data']
            ReportDialog(session_markdown(data['report']), data.get('file'), self).show()

    def handle_request(self, payload):
        if payload.get('open'):
            self.tab_group.button(1).setChecked(True)
            self.show_tab(1)
            self.show_session(payload['open'])

    # ================================================================ Wi-Fi walk test
    def build_walk(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        control = Card(margins=(14, 12, 14, 12), spacing=10)
        intro = Label(_("Walk around with this computer and press Mark spot in each room. You get the signal "
                        "for every spot and the places where the computer switched access points. Nothing is "
                        "saved unless you export it."), 12.5, color=Colors.TEXT)
        intro.setWordWrap(True)
        self.walk_btn = button(_("Start walk"), "primary", 32, width=130)
        self.walk_btn.clicked.connect(self.toggle_walk)
        control.body.addLayout(hbox(intro, 12, self.walk_btn, spacing=8))
        self.spot_input = LineInput(_("Spot name, e.g. Kitchen"), height=30, mono=False)
        self.spot_input.setFixedWidth(260)
        self.spot_input.returnPressed.connect(self.mark_spot)
        self.mark_btn = button(_("Mark spot"), "secondary", 32)
        self.mark_btn.clicked.connect(self.mark_spot)
        self.mark_btn.setEnabled(False)
        self.copy_walk_btn = button(_("Copy report"), "secondary", 32)
        self.copy_walk_btn.clicked.connect(self.copy_walk_report)
        self.export_walk_btn = button(_("Export CSV"), "secondary", 32)
        self.export_walk_btn.clicked.connect(self.export_walk_csv)
        self.copy_walk_btn.setEnabled(False)
        self.export_walk_btn.setEnabled(False)
        # Wraps onto a second line on a narrow window
        walk_host = QWidget()
        walk_row = FlowLayout(walk_host, spacing=8)
        for widget in (self.spot_input, self.mark_btn, self.copy_walk_btn, self.export_walk_btn):
            walk_row.addWidget(widget)
        control.body.addWidget(walk_host)
        self.walk_pulse = PulseDot(Colors.GREEN, 8)
        self.walk_pulse.setVisible(False)
        self.walk_status = Label(_("Not started."), 12, color=Colors.TEXT_MUTED)
        self.walk_status.setWordWrap(True)
        control.body.addLayout(hbox(self.walk_pulse, self.walk_status, "stretch", spacing=6))
        layout.addWidget(control)

        self.walk_notice = Card("note", margins=(14, 10, 14, 10), spacing=6)
        notice_text = Label(_("Windows is hiding Wi-Fi details (network name, access point, link rate) from this app because "
                              "location access is off for desktop apps. Turn on “Let desktop apps access your "
                              "location”, then run the check again."), 12.5, color=Colors.TEXT)
        notice_text.setWordWrap(True)
        location_btn = button(_("Open location settings"), "ghost", 30)
        location_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(LOCATION_SETTINGS)))
        notice_row = hbox(StatusDot(Colors.YELLOW, 8), notice_text, 8, location_btn, spacing=8)
        notice_row.setStretchFactor(notice_text, 1)
        self.walk_notice.body.addLayout(notice_row)
        self.walk_notice.setVisible(False)
        layout.addWidget(self.walk_notice)

        live = Card(margins=(14, 10, 14, 10))
        self.walk_values = {}
        cells = []
        for key, caption in (("ssid", _("Network")), ("signal", _("Signal")), ("ap", _("Access point")),
                             ("band", _("Band"))):
            value = Label("—", 13, 600, Colors.TEXT_STRONG, mono=True)
            self.walk_values[key] = value
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(section_label(caption))
            column.addWidget(value)
            cells.append(column)
        live_row = QHBoxLayout()
        for column in cells:
            live_row.addLayout(column, 1)
        live.body.addLayout(live_row)
        layout.addWidget(live)

        chart_card = Card(margins=(16, 12, 16, 10))
        chart_card.body.addWidget(section_label(_("Signal over time")))
        self.walk_chart = WalkChart()
        chart_card.body.addWidget(self.walk_chart, 1)
        layout.addWidget(chart_card, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.walk_spot_table = make_table([_("Name"), _("Average"), _("Weakest"), _("Quality"), _("Access points"),
                                           _("Samples")], stretch_column=4)
        for column, width in ((0, 130), (1, 90), (2, 90), (3, 80), (5, 70)):
            self.walk_spot_table.horizontalHeader().resizeSection(column, width)
        self.walk_spot_table.setFixedHeight(190)
        bottom.addWidget(self.walk_spot_table, 3)
        self.walk_roam_table = make_table([_("Time"), _("From"), _("To"), _("Spot")], stretch_column=3)
        for column, width in ((0, 60), (1, 100), (2, 100)):
            self.walk_roam_table.horizontalHeader().resizeSection(column, width)
        self.walk_roam_table.setFixedHeight(190)
        bottom.addWidget(self.walk_roam_table, 2)
        layout.addLayout(bottom)
        return page

    def toggle_walk(self):
        if self.walk_thread and self.walk_thread.isRunning():
            self.stop_walk()
        else:
            self.start_walk()

    def start_walk(self):
        if self.walk_thread and self.walk_thread.isRunning():
            return
        self.walk_session = None
        self.walk_stopping = False
        self.walk_problem = None
        self.walk_limit_hit = False
        self.walk_chart.reset()
        self.walk_spot_table.setRowCount(0)
        self.walk_roam_table.setRowCount(0)
        self.walk_notice.setVisible(False)
        for value in self.walk_values.values():
            value.setText("—")
        self.copy_walk_btn.setEnabled(False)
        self.export_walk_btn.setEnabled(False)
        self.walk_btn.setText(_("Stop"))
        set_prop(self.walk_btn, "variant", "stop")
        self.walk_status.setText(_("Checking the Wi-Fi connection…"))
        self.walk_status.set_color(Colors.TEXT_MUTED)
        thread = WalkThread(self.WALK_INTERVAL, self)
        thread.sample.connect(self.on_walk_sample)      # bound slots: delivered on the GUI thread
        thread.ended.connect(self.on_walk_finished)
        self.walk_thread = thread
        thread.start()
        self.update_running()      # after start(): isRunning() is True from here on

    def stop_walk(self):
        if not (self.walk_thread and self.walk_thread.isRunning()) or self.walk_stopping:
            return
        self.walk_stopping = True
        self.walk_btn.setEnabled(False)
        self.walk_btn.setText(_("Stopping…"))
        self.mark_btn.setEnabled(False)
        self.walk_thread.stop()

    def walk_blocker(self, status):
        """(kind, text) when this status means a walk cannot run, else None."""
        if status.get("reason") == "location_permission":
            return "location", _("Windows is blocking Wi-Fi details, so the walk was not started.")
        if status.get("connected"):
            return None
        if status.get("reason") == "no_wifi":
            return "no_wifi", _("No Wi-Fi adapter was found on this computer, so the walk was not started.")
        if status.get("reason") == "disconnected":
            return "disconnected", _("This computer is not connected to a Wi-Fi network. Connect to the network "
                                     "you want to test, then start the walk.")
        text = _("The Wi-Fi status could not be read, so the walk was not started.")
        return "error", text + (f" {status['message']}" if status.get("message") else "")

    def on_walk_sample(self, thread, status):
        if thread is not self.walk_thread or self.walk_stopping:
            return
        if self.walk_session is None:
            problem = self.walk_blocker(status)
            if problem:
                self.walk_problem = problem
                self.walk_stopping = True
                thread.stop()
                return
            self.walk_session = WalkSession()
            self.mark_btn.setEnabled(True)
            self.walk_pulse.setVisible(True)
        session = self.walk_session
        if not session.add_sample(status):
            self.walk_limit_hit = True
            self.stop_walk()
            return
        sample = session.samples[-1]
        self.walk_chart.add(sample["t"], sample["rssi_dbm"])
        self.update_walk_readout(sample, status)
        self.refresh_walk_views()
        self.walk_status.setText(_("Walking for {time} · {count} samples · current spot: {spot}").format(
            time=wifi_walk.format_duration(sample["t"]), count=len(session.samples), spot=session.current_spot()))
        self.walk_status.set_color(Colors.GREEN)

    def update_walk_readout(self, sample, status):
        values = self.walk_values
        if not sample["connected"]:
            values["ssid"].setText(_("Not connected"))
            values["signal"].setText("—")
            values["ap"].setText("—")
            values["band"].setText("—")
            return
        values["ssid"].setText(sample["ssid"] or "—")
        if sample["rssi_dbm"] is None:
            values["signal"].setText("—")
        else:
            values["signal"].setText(f"{sample['rssi_dbm']} dBm · {sample['signal_percent']}%")
        values["ap"].setText(short_bssid(sample["bssid"]))
        band = [sample["band"]] if sample["band"] else []
        if sample["channel"]:
            band.append(_("channel {number}").format(number=sample["channel"]))
        values["band"].setText(" · ".join(band) or "—")

    def refresh_walk_views(self):
        """Spot table, roam list and chart markers from the session."""
        session = self.walk_session
        if session is None:
            return
        spots = session.spots()
        roams = session.roams()
        self.walk_spot_table.setRowCount(len(spots))
        for row, spot in enumerate(spots):
            avg = f"{spot['avg_dbm']:g} dBm" if spot["avg_dbm"] is not None else "—"
            weakest = f"{spot['min_dbm']} dBm" if spot["min_dbm"] is not None else "—"
            values = (spot["name"], avg, weakest, _(QUALITY_LABELS[spot["quality"]]),
                      ", ".join(short_bssid(b) for b in spot["bssids"]) or "—", str(spot["samples"]))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFont(ui_font(12.5) if column in (0, 3) else mono_font(12))
                item.setForeground(QColor(quality_color(spot["quality"]) if column == 3 else Colors.TEXT))
                self.walk_spot_table.setItem(row, column, item)
        self.walk_roam_table.setRowCount(len(roams))
        for row, roam in enumerate(roams):
            values = (wifi_walk.format_duration(roam["t"]), short_bssid(roam["from_bssid"]),
                      short_bssid(roam["to_bssid"]), roam["spot"])
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFont(mono_font(12) if column < 3 else ui_font(12.5))
                item.setForeground(QColor(Colors.YELLOW if column == 2 else Colors.TEXT))
                self.walk_roam_table.setItem(row, column, item)
        markers = [(spot["start_t"], "spot", spot["name"]) for spot in spots[1:]]
        markers += [(roam["t"], "roam", roam["spot"]) for roam in roams]
        self.walk_chart.set_markers(markers)

    def mark_spot(self):
        if self.walk_session is None or self.walk_stopping:
            return
        name = self.walk_session.mark(self.spot_input.text())
        self.spot_input.clear()
        self.refresh_walk_views()
        self.walk_status.setText(_("Marked spot: {name}").format(name=name))
        self.walk_status.set_color(Colors.GREEN)

    def on_walk_finished(self, thread):
        if thread is not self.walk_thread:
            return      # a stale signal of an earlier walk
        thread.wait(2000)       # run() has returned; let the thread fully end so isRunning() is False below
        self.walk_stopping = False
        self.walk_btn.setEnabled(True)
        self.walk_btn.setText(_("Start walk"))
        set_prop(self.walk_btn, "variant", "primary")
        self.mark_btn.setEnabled(False)
        self.walk_pulse.setVisible(False)
        session = self.walk_session
        if self.walk_problem:
            kind, text = self.walk_problem
            self.walk_notice.setVisible(kind == "location")
            self.walk_status.setText(text)
            self.walk_status.set_color(Colors.RED)
        elif session is not None and session.samples:
            summary = session.summary()
            text = _("Walk finished: {time}, {spots} spot(s), {roams} roam(s)").format(
                time=wifi_walk.format_duration(summary["duration_s"]), spots=summary["spots"],
                roams=summary["roams"])
            if self.walk_limit_hit:
                text = _("The walk reached the 2 hour limit and was stopped.") + " " + text
            self.walk_status.setText(text)
            self.walk_status.set_color(Colors.TEXT_MUTED)
            self.copy_walk_btn.setEnabled(True)
            self.export_walk_btn.setEnabled(True)
        else:
            self.walk_status.setText(_("Stopped."))
            self.walk_status.set_color(Colors.TEXT_MUTED)
        self.update_running()

    @staticmethod
    def copy_text(text):
        QApplication.clipboard().setText(text)

    def copy_walk_report(self):
        if self.walk_session is not None:
            self.copy_text(self.walk_session.as_text())

    def export_walk_csv(self):
        session = self.walk_session
        if session is None or not session.samples:
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        path = get_save_file_name(self, _("Export CSV"), f"wifi-walk-{stamp}.csv",
                                  _("CSV Files (*.csv);;All Files (*)"))
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(session.to_csv_rows())
        except OSError as exc:
            logging.getLogger(__name__).warning("Could not export the Wi-Fi walk to %s: %s", path, exc)
            QMessageBox.warning(self, _("Export CSV"), _("Could not save the file:\n{path}\n\n{reason}").format(
                path=path, reason=exc.strerror or exc))

    # ================================================================ shared
    def update_running(self):
        scanning = bool(self.scan_thread and self.scan_thread.isRunning())
        monitoring = bool(self.monitor_thread and self.monitor_thread.isRunning())
        walking = bool(self.walk_thread and self.walk_thread.isRunning())
        self.set_running(scanning or monitoring or walking or bool(self.recorder))

    def session_logs(self):
        logs = {}
        if self.scan_results:
            logs["Network health scan"] = health.scan_as_text(self.scan_results)
        if self.monitor and self.monitor.samples:
            logs["Connection monitor"] = self.monitor.summary_text()
        if self.recorder:
            logs["Monitor session (in progress)"] = session_markdown(self.recorder.report())
        elif self.last_session_text:
            logs["Last monitor session report"] = self.last_session_text
        if self.walk_session is not None and self.walk_session.samples:
            logs["Wi-Fi walk test"] = self.walk_session.as_text()
        return logs

    def cleanup(self):
        if self.recorder:
            # Save what was recorded so far instead of losing it on exit
            recorder, self.recorder = self.recorder, None
            report = recorder.stop()
            path = None
            try:
                path = write_session_report_files(recorder, report, self.report_folder())["md"]
            except OSError:
                pass   # still listed under Recent tests, without a file
            recent_store().add('monitor', report['label'] or _("Connection monitor"),
                               recorder.summary_line(report), {"report": report, "file": path})
        if self.monitor_thread and self.monitor_thread.isRunning():
            self.monitor_thread.stop()
            finish_thread(self.monitor_thread, 8000)
        if self.walk_thread and self.walk_thread.isRunning():
            self.walk_thread.stop()
            finish_thread(self.walk_thread, 8000)
        if self.scan_thread and self.scan_thread.isRunning():
            self.scan_thread.cancel()
        for thread in (self.scan_thread, self.action_thread):
            finish_thread(thread, 20000)
