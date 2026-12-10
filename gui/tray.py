"""Optional notification-area (system tray) icon controller.

The controller owns the QSystemTrayIcon, its context menu, the tooltip and the "connection lost /
restored" balloon messages. It creates no icon until configure() asks for one.
"""
import sys
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from utils.i18n import _

# Module-level factory so tests can replace the icon class with a fake.
_icon_class = QSystemTrayIcon

APP_NAME = "Network Test Tool"
MESSAGE_TIMEOUT_MS = 5000
MESSAGE_MIN_INTERVAL = 30.0  # seconds between two notifications


class TrayController(QObject):
    show_requested = Signal()
    quit_requested = Signal()

    def __init__(self, icon, parent=None):
        super().__init__(parent)
        self._qicon = icon
        self._tray = None
        self._menu = None
        self._close_to_tray = False
        self._notify_offline = False
        self._status = None
        self._iface = ""
        self._ip = ""
        self._last_message_at = None
        self._now = time.monotonic

    @staticmethod
    def available():
        try:
            return bool(QSystemTrayIcon.isSystemTrayAvailable())
        except Exception:
            return False

    def configure(self, close_to_tray, notify_offline):
        self._close_to_tray = bool(close_to_tray)
        self._notify_offline = bool(notify_offline)
        if self._close_to_tray and self.available():
            if self._tray is None:
                self._create()
        else:
            self._destroy()

    def active(self):
        return self._tray is not None and bool(self._tray.isVisible())

    def should_hide_on_close(self):
        return self._close_to_tray and self.active()

    def set_status(self, status, iface, ip):
        previous = self._status
        self._status = status
        self._iface = iface or ""
        self._ip = ip or ""
        self._update_tooltip()
        if self._notify_offline and self.active():
            self._maybe_notify(previous, status)

    def dispose(self):
        self._destroy()

    # ----- internals -----

    def _create(self):
        tray = _icon_class(self._qicon, self)
        menu = QMenu()
        show_action = QAction(_("Show window"), menu)
        show_action.triggered.connect(lambda *_: self.show_requested.emit())
        quit_action = QAction(_("Quit"), menu)
        quit_action.triggered.connect(lambda *_: self.quit_requested.emit())
        menu.addAction(show_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self._menu = menu
        self._tray = tray
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_activated)
        self._update_tooltip()
        tray.show()

    def _destroy(self):
        tray, self._tray = self._tray, None
        menu, self._menu = self._menu, None
        if tray is not None:
            try:
                tray.hide()
                if hasattr(tray, "deleteLater"):
                    tray.deleteLater()
            except RuntimeError:
                pass  # the Qt object is already gone
        if menu is not None:
            try:
                menu.deleteLater()
            except RuntimeError:
                pass

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_requested.emit()
        elif reason == QSystemTrayIcon.Trigger and sys.platform != "darwin":
            self.show_requested.emit()

    def _tooltip_text(self):
        if self._status == "online":
            detail = ", ".join(p for p in (self._iface, self._ip) if p)
            if detail:
                return _("{app}: Online ({detail})").format(app=APP_NAME, detail=detail)
            return _("{app}: Online").format(app=APP_NAME)
        if self._status == "local":
            return _("{app}: Local network only").format(app=APP_NAME)
        if self._status == "offline":
            return _("{app}: Offline").format(app=APP_NAME)
        return APP_NAME

    def _update_tooltip(self):
        if self._tray is not None:
            self._tray.setToolTip(self._tooltip_text())

    def _maybe_notify(self, previous, status):
        if previous is None or previous == status:
            return
        if status == "offline" and previous in ("online", "local"):
            title, text = _("Connection lost"), _("The network connection was lost.")
        elif status == "online" and previous == "offline":
            title, text = _("Connection restored"), _("The network connection is back.")
        else:
            return
        now = self._now()
        if self._last_message_at is not None and now - self._last_message_at < MESSAGE_MIN_INTERVAL:
            return
        self._last_message_at = now
        self._tray.showMessage(title, text, self._qicon, MESSAGE_TIMEOUT_MS)
