"""History: results kept in the local database, with a trend chart and a table."""
import logging
from datetime import datetime, timedelta, timezone

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QPainterPath
from PySide6.QtWidgets import (QWidget, QSizePolicy, QComboBox, QMessageBox, QTableWidgetItem, QStackedWidget,
                             QHBoxLayout, QVBoxLayout)

from gui.file_dialogs import get_save_file_name
from gui.pages.base import Page
from gui.recent import recent_store, history_store, KIND_TITLES
from gui.styles.modern_theme import Colors, mono_font, ui_font
from gui.widgets.charts import nice_ceiling, axis_label
from gui.widgets.common import Card, Label, EmptyPane, button, chip_group, selected_key, make_table, hbox
from gui.widgets.responsive import ReflowRow
from utils.i18n import _, N_

KIND_CHOICES = [(None, N_("All")), ('speed', N_("Speed test")), ('diagnose', N_("Diagnose host")),
                ('iperf', N_("iPerf3")), ('port', N_("Port scanner"))]
RANGE_CHOICES = [(7, N_("7 days")), (30, N_("30 days")), (365, N_("1 year")), (0, N_("All"))]
METRIC_TITLES = {
    'download_mbps': N_("Download (Mbps)"), 'upload_mbps': N_("Upload (Mbps)"), 'ping_ms': "Ping (ms)",
    'bufferbloat_added_ms': N_("Bufferbloat, added delay (ms)"),
    'avg_ms': N_("Average latency (ms)"), 'loss_pct': N_("Packet loss (%)"), 'hops': N_("Hops"),
    'mbps_download': N_("Download (Mbps)"), 'mbps_upload': N_("Upload (Mbps)"),
    'open_ports': N_("Open ports"), 'ports_scanned': N_("Ports scanned"),
}
ROW_LIMIT = 500


def metric_title(name):
    return _(METRIC_TITLES.get(name, name))


def local_text(iso_time):
    """An ISO 8601 UTC timestamp as local 'YYYY-MM-DD HH:MM'."""
    try:
        return datetime.fromisoformat(iso_time).astimezone().strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return str(iso_time)


class TrendChart(QWidget):
    """One metric over time: gridlines with mono y labels, a blue line with points, dates underneath."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(170)
        self.points = []   # (datetime, value), oldest first

    def set_points(self, points):
        parsed = []
        for stamp, value in points:
            try:
                parsed.append((datetime.fromisoformat(stamp), float(value)))
            except (TypeError, ValueError):
                continue
        self.points = parsed
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        left, right, top, bottom = 46, 14, 10, 24
        plot = QRectF(left, top, max(self.width() - left - right, 1), max(self.height() - top - bottom, 1))
        peak = max((v for _t, v in self.points), default=0)
        step = nice_ceiling(max(peak * 1.1, 0.3) / 3) if peak > 0 else 1
        y_max = step * 3
        p.setFont(mono_font(11))
        for i in range(4):
            y = plot.bottom() - plot.height() * i / 3
            p.setPen(QPen(QColor(Colors.BORDER), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            if i:
                p.setPen(QColor(Colors.TEXT_MUTED))
                p.drawText(QRectF(0, y - 8, left - 6, 16), Qt.AlignRight | Qt.AlignVCenter, axis_label(step * i))
        if not self.points:
            p.setPen(QColor(Colors.TEXT_MUTED))
            p.setFont(ui_font(12))
            p.drawText(plot, Qt.AlignCenter, _("No values for this metric in the selected range"))
            return
        first, last = self.points[0][0], self.points[-1][0]
        span = (last - first).total_seconds()

        def x_of(when):
            return plot.left() + (plot.width() / 2 if span <= 0 else plot.width() * (when - first).total_seconds() / span)

        def y_of(value):
            return plot.bottom() - plot.height() * min(max(value, 0), y_max) / y_max

        path = QPainterPath()
        for index, (when, value) in enumerate(self.points):
            point = QPointF(x_of(when), y_of(value))
            path.moveTo(point) if index == 0 else path.lineTo(point)
        pen = QPen(QColor(Colors.BLUE), 2)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(QColor(Colors.BLUE))
        radius = 2.5 if len(self.points) <= 60 else 1.5
        for when, value in self.points:
            p.drawEllipse(QPointF(x_of(when), y_of(value)), radius, radius)
        p.setPen(QColor(Colors.TEXT_MUTED))
        p.setFont(mono_font(11))
        footer = QRectF(plot.left(), self.height() - bottom + 4, plot.width(), bottom - 4)
        p.drawText(footer, Qt.AlignLeft | Qt.AlignVCenter, first.astimezone().strftime("%Y-%m-%d"))
        if span > 0:
            p.drawText(footer, Qt.AlignRight | Qt.AlignVCenter, last.astimezone().strftime("%Y-%m-%d"))


class HistoryPage(Page):
    def __init__(self, store=None):
        super().__init__(_("History"), _("Results kept on this computer"), scroll=True)
        self._store = store
        self.rows = []
        self._loading = False

        self.export_btn = button(_("Export CSV"), "secondary", 30)
        self.export_btn.clicked.connect(self.export_csv)
        self.clear_btn = button(_("Clear history"), "danger", 30)
        self.clear_btn.clicked.connect(self.clear_history)
        self.back_btn = button(_("Back to Dashboard"), "ghost", 30)
        self.back_btn.clicked.connect(lambda: self.navigate.emit('dashboard', {}))
        self.header.set_actions(self.back_btn, self.export_btn, self.clear_btn)

        controls = Card("sunken", margins=(14, 10, 14, 10), spacing=8)
        self.kind_group, kind_row = chip_group(self, [(k, _(t)) for k, t in KIND_CHOICES], None)
        self.range_group, range_row = chip_group(self, [(k, _(t)) for k, t in RANGE_CHOICES], 30)
        self.metric_combo = QComboBox()
        self.metric_combo.setMinimumWidth(240)
        self.metric_combo.setFont(ui_font(12.5))
        for group in (self.kind_group, self.range_group):
            group.buttonClicked.connect(lambda _b: self.refresh())
        self.metric_combo.currentIndexChanged.connect(lambda _i: self.update_chart())
        # Type and Range share a line when they fit and stack on a narrow window
        row1 = ReflowRow(10)
        type_box = QWidget()
        type_box.setLayout(hbox(Label(_("Type"), 12.5, color=Colors.TEXT_MUTED), kind_row, "stretch", spacing=10))
        range_box = QWidget()
        range_box.setLayout(hbox(Label(_("Range"), 12.5, color=Colors.TEXT_MUTED), range_row, spacing=10))
        row1.add(type_box, 1)
        row1.add(range_box)
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        row2.addWidget(Label(_("Trend"), 12.5, color=Colors.TEXT_MUTED))
        row2.addWidget(self.metric_combo)
        row2.addStretch(1)
        controls.body.addWidget(row1)
        controls.body.addLayout(row2)
        self.body.addWidget(controls)

        self.views = QStackedWidget()
        self.body.addWidget(self.views, 1)
        self.empty = EmptyPane(_("No history yet"),
                               _("Results of speed tests, host diagnoses, iPerf3 runs and port scans appear here "
                                 "after they finish."))
        self.views.addWidget(self.empty)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)
        chart_card = Card("card", margins=(16, 12, 16, 10), spacing=6)
        self.chart_title = Label("", 12.5, 600, Colors.TEXT_STRONG)
        self.chart = TrendChart()
        chart_card.body.addWidget(self.chart_title)
        chart_card.body.addWidget(self.chart)
        content_layout.addWidget(chart_card)
        self.table = make_table([_("Time"), _("Type"), _("Target"), _("Summary")], stretch_column=3)
        self.table.setMinimumHeight(260)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(2, 220)
        content_layout.addWidget(self.table, 1)
        self.views.addWidget(content)
        self.content = content

        recent_store().changed.connect(self.refresh)

    # ------------------------------------------------------------ data
    @property
    def store(self):
        return self._store or history_store()

    def set_store(self, store):
        self._store = store
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def current_kind(self):
        return selected_key(self.kind_group)

    def current_since(self):
        days = selected_key(self.range_group)
        return datetime.now(timezone.utc) - timedelta(days=days) if days else None

    def refresh(self, *_args):
        store = self.store
        kind, since = self.current_kind(), self.current_since()
        self.rows = store.query(kind=kind, since=since, limit=ROW_LIMIT) if store else []
        self.fill_table()
        self.fill_metrics()
        self.update_chart()
        self.views.setCurrentWidget(self.content if self.rows else self.empty)
        has_any = bool(store and store.count())
        self.export_btn.setEnabled(bool(self.rows))
        self.clear_btn.setEnabled(has_any)
        if not self.rows:
            if has_any:
                self.empty.set_text(_("Nothing in this range"), _("Pick another type or a longer range."))
            else:
                self.empty.set_text(_("No history yet"),
                                    _("Results of speed tests, host diagnoses, iPerf3 runs and port scans "
                                      "appear here after they finish."))

    def fill_table(self):
        self.table.setRowCount(len(self.rows))
        for index, row in enumerate(self.rows):
            values = (local_text(row['time']), _(KIND_TITLES.get(row['kind'], row['kind'])),
                      row['target'], row['summary'])
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setFont(mono_font(12) if column in (0, 2) else ui_font(12.5))
                item.setForeground(QColor(Colors.TEXT_MUTED if column == 0 else Colors.TEXT))
                self.table.setItem(index, column, item)

    def fill_metrics(self):
        names = sorted({name for row in self.rows for name in row['metrics']},
                       key=lambda n: metric_title(n))
        previous = self.metric_combo.currentData()
        self.metric_combo.blockSignals(True)
        self.metric_combo.clear()
        for name in names:
            self.metric_combo.addItem(metric_title(name), name)
        index = self.metric_combo.findData(previous)
        self.metric_combo.setCurrentIndex(index if index >= 0 else 0)
        self.metric_combo.setEnabled(bool(names))
        self.metric_combo.blockSignals(False)

    def update_chart(self):
        metric = self.metric_combo.currentData()
        store = self.store
        points = []
        if store and metric:
            points = store.series(self.current_kind(), metric, since=self.current_since())
        self.chart_title.setText(metric_title(metric) if metric else _("Trend"))
        self.chart.set_points(points)

    # ------------------------------------------------------------ actions
    def export_csv(self):
        store = self.store
        if not store:
            return
        stamp = datetime.now().strftime("%Y%m%d")
        path = get_save_file_name(self, _("Export history"), f"network-test-history-{stamp}.csv",
                                  _("CSV Files (*.csv);;All Files (*)"))
        if not path:
            return
        try:
            store.export_csv(path, kind=self.current_kind())
        except OSError as exc:
            logging.getLogger(__name__).warning("Could not export history to %s: %s", path, exc)
            QMessageBox.warning(self, _("Export history"),
                                _("Could not save the file:\n{path}\n\n{reason}").format(
                                    path=path, reason=exc.strerror or exc))

    def clear_history(self):
        store = self.store
        if not store:
            return
        answer = QMessageBox.question(
            self, _("Clear history"),
            _("Delete all saved results from the history database? This cannot be undone.\n"
              "The recent results on the Dashboard are not affected."))
        if answer != QMessageBox.Yes:
            return
        store.delete_all()
        self.refresh()
