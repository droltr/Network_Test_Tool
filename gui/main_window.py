import logging

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QIcon, QPixmap, QAction, QActionGroup, QDesktopServices
from PySide6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QMessageBox, QApplication)

from .file_dialogs import get_save_file_name
from .workers import FuncThread
from .pages.base import finish_thread
from .pages.dashboard import DashboardPage
from .pages.diagnose import DiagnosePage
from .pages.port_scanner import PortScannerPage
from .pages.speed_test import SpeedTestPage
from .pages.advanced import AdvancedPage
from .pages.iperf import IperfPage
from .pages.game import GamePage
from .pages.office import OfficePage
from .pages.health import HealthPage
from .pages.troubleshooter import TroubleshooterPage
from .pages.history import HistoryPage
from . import user_settings
from .recent import enable_history  # noqa: F401  (kept importable from this module)
from .styles.modern_theme import (ModernTheme, THEMES, SYSTEM_CHOICE, apply_theme, load_fonts, ui_font,
                                  resolve_theme)
from .tray import TrayController
from .widgets.sidebar import Sidebar, AppMark, NAV_GROUPS
from utils import i18n
from utils.i18n import _, N_

logger = logging.getLogger(__name__)

# Theme names live in the theme module; marked here so the catalog check sees them (translated where shown)
THEME_TITLES = (N_("One Dark"), N_("Bauhaus light"), N_("Bauhaus dark"))
LANGUAGE_MENU = (("system", N_("System default")), ("en", "English"), ("tr", "T\u00fcrk\u00e7e"))


def _settings():
    return QSettings("NetworkTools", "NetworkTestTool")


class MainWindow(QMainWindow):
    # Narrow enough for a portrait 1080 px monitor, also at 125 % display scaling (864 logical px): the
    # pages reflow or scroll below their comfortable width instead of forcing a wider window. The height
    # keeps the whole sidebar (navigation, Ask AI and status card) visible.
    MIN_SIZE = (720, 760)
    # The window that is currently shown; switching the theme replaces it in the same process
    current = None
    _update_thread = None   # worker of the manual update check (Help menu)

    def __init__(self, theme_choice=None):
        """theme_choice is the saved choice ("system" or a theme key); None reads the saved setting."""
        super().__init__()
        if theme_choice is None:
            theme_choice = _settings().value("theme", SYSTEM_CHOICE, type=str)
        self.theme_choice = theme_choice if theme_choice in THEMES else SYSTEM_CHOICE
        # Saved settings take effect here: the test targets and the local history database (results are
        # kept in it from here on, never in unit tests that only use RecentStore); NTT_HISTORY_DB moves the file
        values = user_settings.apply()
        if not isinstance(values, dict):
            values = user_settings.read()
        self._quitting = False   # True while the app is really closing (never hide to the tray then)
        self.go_actions = {}
        self.language_choice = values.get("language", "system")
        self.setWindowTitle("Network Test Tool")
        self.resize(1280, 800)
        self.setMinimumSize(*self.MIN_SIZE)
        self.setWindowIcon(self.app_icon())
        self.create_menu_bar()
        self.setup_ui()
        self.sidebar.setVisible(bool(values.get("sidebar_visible", True)))
        self.sidebar_action.blockSignals(True)   # restoring the saved state must not write it back
        self.sidebar_action.setChecked(not self.sidebar.isHidden())
        self.sidebar_action.blockSignals(False)
        self.setup_tray(values)
        self.apply_theme()
        self.show_page("dashboard")
        MainWindow.current = self

    def setup_ui(self):
        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.show_page)
        self.sidebar.ask_ai.connect(self.open_ask_ai)
        layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("pages")
        layout.addWidget(self.stack, 1)

        self.pages = {
            "dashboard": DashboardPage(),
            "history": HistoryPage(),
            "diagnose": DiagnosePage(),
            "port": PortScannerPage(),
            "speed": SpeedTestPage(),
            "iperf": IperfPage(),
            "game": GamePage(),
            "office": OfficePage(),
            "health": HealthPage(),
            "advanced": AdvancedPage(),
            "trouble": TroubleshooterPage(),
        }
        for key, page in self.pages.items():
            self.stack.addWidget(page)
            page.running_changed.connect(lambda running, k=key: self._set_running(k, running))
            page.navigate.connect(self.navigate)

        dashboard = self.pages["dashboard"]
        dashboard.overall_status.connect(self.sidebar.status_card.set_status)
        dashboard.issues_changed.connect(self.sidebar.items["dashboard"].set_count)

    def setup_tray(self, values):
        """The optional notification-area icon: created only when the setting asks for it."""
        self.tray = TrayController(self.app_icon(), self)
        self.tray.show_requested.connect(self.restore_from_tray)
        self.tray.quit_requested.connect(self.quit_app)
        self.pages["dashboard"].overall_status.connect(self.tray.set_status)
        self.tray.configure(values.get("close_to_tray", False), values.get("notify_offline", True))

    def restore_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        """Really close the window and end the app (File > Exit, the tray's Quit)."""
        was_hidden = self.isHidden()
        self._quitting = True
        self.close()
        if was_hidden:
            # Closing a window that is already hidden may not count as "last window closed"
            QApplication.quit()

    def _settings_dialog(self):
        from .dialogs.settings import SettingsDialog
        return SettingsDialog(self)

    def open_settings(self):
        dialog = self._settings_dialog()
        dialog.applied.connect(self.apply_user_settings)
        dialog.exec()

    def apply_user_settings(self, values):
        self.tray.configure(values.get("close_to_tray", False), values.get("notify_offline", True))
        language = values.get("language", self.language_choice)
        if language != self.language_choice:
            # After the dialog has closed: this window is replaced, and the dialog must not be destroyed
            # while its own signal is still being delivered
            QTimer.singleShot(0, lambda: self.choose_language(language))

    def set_sidebar_visible(self, visible):
        visible = bool(visible)
        self.sidebar.setVisible(visible)
        values = user_settings.read()
        values["sidebar_visible"] = visible
        try:
            user_settings.write(values)
        except ValueError:
            logger.warning("Could not store the sidebar setting", exc_info=True)

    # Pages that are opened from another page and have no sidebar item: the sidebar item to keep highlighted
    NAV_PARENT = {"history": "dashboard"}

    def _set_running(self, key, running):
        item = self.sidebar.items.get(key)
        if item is not None:
            item.set_running(running)

    def show_page(self, key):
        self.stack.setCurrentWidget(self.pages[key])
        self.sidebar.set_active(key if key in self.sidebar.items else self.NAV_PARENT.get(key))

    def navigate(self, key, payload):
        self.show_page(key)
        self.pages[key].handle_request(payload or {})

    def session_logs(self):
        """Logs from this session that can go into the AI package."""
        logs = {}
        trouble_log = self.pages["trouble"].log.plain_text().strip()
        if trouble_log:
            logs["Troubleshooter log"] = trouble_log
        logs.update(self.pages["health"].session_logs())
        logs.update(self.pages["game"].session_logs())
        logs.update(self.pages["office"].session_logs())
        return logs

    def open_ask_ai(self):
        from .dialogs.ask_ai import AskAiDialog
        AskAiDialog(self.session_logs, self).exec()

    def apply_theme(self):
        self.setStyleSheet(ModernTheme().get_stylesheet())

    def closeEvent(self, event):
        if not self._quitting and self.tray.should_hide_on_close():
            # Keep running in the notification area: no cleanup, the pages stay alive
            event.ignore()
            self.hide()
            return
        # Call cleanup for all pages that might have running threads or timers
        for page in self.pages.values():
            page.cleanup()
        finish_thread(self._update_thread, 7000)
        self.tray.dispose()
        super().closeEvent(event)

    def create_menu_bar(self):
        menu_bar = self.menuBar()

        # File menu
        file_menu = menu_bar.addMenu(_("File"))

        exit_action = QAction(_("Exit"), self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.quit_app)
        settings_action = QAction(_("Settings..."), self)
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self.open_settings)
        file_menu.addAction(settings_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)

        # View menu: theme choice, applied at once (the window is rebuilt in this process)
        view_menu = menu_bar.addMenu(_("View"))
        theme_menu = view_menu.addMenu(_("Theme"))
        group = QActionGroup(self)
        self.theme_actions = {}
        choices = {SYSTEM_CHOICE: _("Follow system"), **{k: _(t) for k, t in THEMES.items()}}
        for key, title in choices.items():
            action = QAction(title, self, checkable=True)
            action.setChecked(key == self.theme_choice)
            action.triggered.connect(lambda _=False, k=key: self.choose_theme(k))
            group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[key] = action

        language_menu = view_menu.addMenu(_("Language"))
        language_group = QActionGroup(self)
        self.language_actions = {}
        for key, title in LANGUAGE_MENU:
            action = QAction(_(title), self, checkable=True)
            action.setChecked(key == self.language_choice)
            action.triggered.connect(lambda _checked=False, k=key: self.choose_language(k))
            language_group.addAction(action)
            language_menu.addAction(action)
            self.language_actions[key] = action

        self.sidebar_action = QAction(_("Show sidebar"), self, checkable=True)
        self.sidebar_action.setShortcut("Ctrl+B")
        self.sidebar_action.setChecked(True)
        self.sidebar_action.toggled.connect(self.set_sidebar_visible)
        view_menu.addAction(self.sidebar_action)

        # Go menu: every page from the keyboard (Ctrl+1 .. Ctrl+9, Ctrl+0), in sidebar order
        go_menu = menu_bar.addMenu(_("Go"))
        entries = [entry for _group, items in NAV_GROUPS for entry in items]
        for index, (key, title) in enumerate(entries):
            action = QAction(_(title), self)
            if index < 10:
                action.setShortcut("Ctrl+%d" % ((index + 1) % 10))
            action.triggered.connect(lambda _=False, k=key: self.show_page(k))
            go_menu.addAction(action)
            self.go_actions[key] = action
        go_menu.addSeparator()
        history_action = QAction(_("History"), self)
        history_action.setShortcut("Ctrl+Shift+H")
        history_action.triggered.connect(lambda: self.show_page("history"))
        go_menu.addAction(history_action)
        self.go_actions["history"] = history_action
        ask_action = QAction(_("Ask AI agent"), self)
        ask_action.triggered.connect(self.open_ask_ai)
        go_menu.addAction(ask_action)
        self.go_actions["ask_ai"] = ask_action

        # Help menu
        help_menu = menu_bar.addMenu(_("Help"))

        guide_action = QAction(_("User guide"), self)
        guide_action.setShortcut("F1")
        guide_action.triggered.connect(lambda: self.show_help("User-Guide-Network-Status.md"))
        purpose_action = QAction(_("Purpose of this tool"), self)
        purpose_action.triggered.connect(lambda: self.show_help("Home.md"))
        help_menu.addAction(purpose_action)
        help_menu.addAction(guide_action)
        bundle_action = QAction(_("Save support bundle..."), self)
        bundle_action.triggered.connect(self.save_support_bundle)
        help_menu.addAction(bundle_action)
        update_action = QAction(_("Check for updates..."), self)
        update_action.triggered.connect(self.check_for_updates)
        help_menu.addAction(update_action)
        self.update_action = update_action
        help_menu.addSeparator()
        about_action = QAction(_("About"), self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)

    def _support_settings_text(self):
        """Non-sensitive app state for the support bundle (no QSettings dump: it holds typed hosts)."""
        import PySide6
        from PySide6.QtCore import qVersion
        page_key = next((k for k, p in self.pages.items() if p is self.stack.currentWidget()), "unknown")
        lines = [
            f"theme choice: {self.theme_choice}",
            f"window size: {self.width()}x{self.height()}",
            f"current page: {page_key}",
            f"Qt: {qVersion()}",
            f"PySide6: {PySide6.__version__}",
            f"Qt platform: {QApplication.platformName()}",
        ]
        return "\n".join(lines) + "\n"

    def save_support_bundle(self):
        """Help > Save support bundle: write one zip the user can send to whoever helps them."""
        title = _("Support bundle")
        answer = QMessageBox.question(
            self, title,
            _("Mask public IP addresses, MAC addresses and the computer name in the bundle?\n\n"
              "The file is saved on this computer only. Nothing is sent."),
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
        if answer not in (QMessageBox.Yes, QMessageBox.No):
            return
        from network import support_bundle
        path = get_save_file_name(self, title, support_bundle.default_name(), _("Zip archive (*.zip)"))
        if not path:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            result = support_bundle.build_bundle(path, mask=(answer == QMessageBox.Yes),
                                                 extra={"settings.txt": self._support_settings_text()})
        except OSError as exc:
            logger.warning("Could not save the support bundle %s: %s", path, exc)
            failure = exc
        else:
            failure = None
        finally:
            QApplication.restoreOverrideCursor()
        if failure is not None:
            QMessageBox.warning(self, title, _("Could not save the support bundle:\n{path}\n\n{reason}").format(
                path=path, reason=failure.strerror or failure))
            return
        QMessageBox.information(self, title, _("Saved {count} files to:\n{path}").format(
            count=len(result["files"]), path=result["path"]))

    def check_for_updates(self):
        """Help > Check for updates: one manual request off the GUI thread; nothing is downloaded."""
        thread = self._update_thread
        if thread is not None and thread.isRunning():
            return
        from network import update_check
        thread = FuncThread(update_check.check, self)
        thread.done.connect(self.show_update_result)
        thread.failed.connect(lambda message: self.show_update_result(
            {"status": "error", "current": None, "latest": None, "url": None, "error": message}))
        self._update_thread = thread
        thread.start()

    def show_update_result(self, result):
        """Tell the user what the update check found; the browser opens only on the user's click."""
        title = _("Check for updates")
        status = result.get("status")
        current, latest = result.get("current"), result.get("latest")
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Information)
        open_button = None
        if status == "update":
            box.setText(_("Version {latest} is available. You have {current}.").format(latest=latest, current=current))
            open_button = box.addButton(_("Open download page"), QMessageBox.AcceptRole)
            box.addButton(_("Close"), QMessageBox.RejectRole)
        else:
            if status == "current":
                box.setText(_("You have the latest version ({current}).").format(current=current))
            elif status == "ahead":
                box.setText(_("This version ({current}) is newer than the latest release ({latest}).").format(
                    current=current, latest=latest))
            else:
                box.setIcon(QMessageBox.Warning)
                box.setText(_("Could not check for updates."))
                if result.get("error"):
                    box.setInformativeText(str(result["error"]))
            box.addButton(_("Close"), QMessageBox.RejectRole)
        box.exec()
        if open_button is not None and box.clickedButton() is open_button and result.get("url"):
            QDesktopServices.openUrl(QUrl(result["url"]))

    @staticmethod
    def app_icon():
        icon = QIcon()
        for size in (16, 32, 48, 64, 128, 256):
            mark = AppMark(size, ground="#141414")
            pixmap = QPixmap(size, size)
            mark.render(pixmap)
            icon.addPixmap(pixmap)
        return icon

    def busy_pages(self):
        """Titles of the pages that have work running (a test, a recording, a server)."""
        return [key for key, page in self.pages.items() if page.running]

    def choose_theme(self, choice):
        if choice == self.theme_choice:
            return
        if self.busy_pages():
            answer = QMessageBox.question(
                self, _("Theme"), _("A test is running. Switching the theme stops it. Switch now?"))
            if answer != QMessageBox.Yes:
                self.theme_actions[self.theme_choice].setChecked(True)
                return
        _settings().setValue("theme", choice)
        self.switch_theme(choice)

    def choose_language(self, choice):
        """Menu handler: ask when a test is running, then switch (a declined switch restores the menu)."""
        if choice == self.language_choice:
            return
        if self.busy_pages():
            answer = QMessageBox.question(
                self, _("Language"), _("A test is running. Switching the language stops it. Switch now?"))
            if answer != QMessageBox.Yes:
                self.language_actions[self.language_choice].setChecked(True)
                return
        self.switch_language(choice)

    def switch_language(self, choice):
        """Store the language choice ("system", "en" or "tr"), select it and rebuild the window."""
        if choice not in user_settings.LANGUAGE_CHOICES:
            choice = "system"
        values = user_settings.read()
        values["language"] = choice
        try:
            user_settings.write(values)
        except ValueError:
            logger.warning("Could not store the language setting", exc_info=True)
        i18n.set_language(i18n.resolve(choice))
        return self._rebuild(self.theme_choice)

    def switch_theme(self, choice):
        """Replace this window with a new one in the new theme, in the same process.

        Widgets read the colour tokens when they are built, so the window cannot be restyled
        in place; see _rebuild.
        """
        return self._rebuild(choice)

    def _rebuild(self, theme_choice):
        """Replace this window with a new one built with the current theme tokens and language.

        Widgets read the colour tokens and the translated texts when they are built, so neither can
        change in place. The old window is closed first (its pages stop their threads and timers),
        then the tokens are set and a new window takes over its geometry and page.
        """
        app = QApplication.instance()
        geometry = self.saveGeometry()
        state = self.saveState()
        page_key = next((k for k, p in self.pages.items() if p is self.stack.currentWidget()), "dashboard")
        quit_on_close = app.quitOnLastWindowClosed()
        app.setQuitOnLastWindowClosed(False)   # closing the old window must not end the app
        try:
            self._quitting = True   # the old window must close for real, never hide to the tray
            self.close()
            apply_theme(resolve_theme(theme_choice))
            load_fonts()
            app.setFont(ui_font(12.5))
            window = MainWindow(theme_choice)
            window.restoreGeometry(geometry)
            window.restoreState(state)
            window.show_page(page_key)
            MainWindow.current = window
            window.show()
        finally:
            app.setQuitOnLastWindowClosed(quit_on_close)
        self.deleteLater()
        return window

    def show_help(self, topic):
        from .dialogs.help import HelpDialog
        dialog = HelpDialog(topic, self)
        dialog.show()

    def show_about_dialog(self):
        from .dialogs.help import AboutDialog
        AboutDialog(self).exec()
