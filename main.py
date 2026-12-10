import sys
import os

"""
Network Test Tool
GitHub: https://github.com/droltr/Network_Test_Tool
"""

# Add the src directory to Python path
src_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, src_path)

from utils.paths import log_file_path
from utils.app_log import setup_logging, install_exception_hooks, log_path


def _install_error_dialog():
    """Show unexpected errors from any thread in one dialog at a time (log only when offscreen)."""
    from PySide6.QtCore import QObject, Signal, Slot

    class ErrorNotifier(QObject):
        error = Signal(str, str)

        def __init__(self):
            super().__init__()
            self._open = False
            self.error.connect(self._show)  # queued automatically when emitted from another thread

        @Slot(str, str)
        def _show(self, summary, details):
            if self._open:
                return
            self._open = True
            try:
                from PySide6.QtWidgets import QMessageBox
                msg = QMessageBox()
                msg.setIcon(QMessageBox.Critical)
                msg.setWindowTitle("Unexpected error")
                msg.setText("An unexpected error occurred. The app keeps running; "
                            "the details were written to %s." % log_path())
                msg.setInformativeText(summary)
                msg.setDetailedText(details)
                msg.exec()
            finally:
                self._open = False

    notifier = ErrorNotifier()
    notify = None if os.environ.get("QT_QPA_PLATFORM") == "offscreen" else notifier.error.emit
    install_exception_hooks(notify)
    return notifier


def remove_stale_debug_log(folders=None):
    """Delete network_detector_debug.log, which 0.9.x builds wrote and nothing writes any more.

    Only that file name, only in the app's own folders: the state dir (where logs live) and the
    application folder (0.9.x wrote it relative to the working directory, normally there). Errors ignored.
    """
    try:
        if folders is None:
            from utils import paths
            app_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else src_path
            folders = [paths.state_dir(), app_dir]
        for folder in folders:
            try:
                path = os.path.join(folder, "network_detector_debug.log")
                if os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass
    except Exception:
        pass


def _attach_windows_console():
    """The release build is a windowed app: reuse the console it was started from, if any. Best effort."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.kernel32.AttachConsole(-1)  # ATTACH_PARENT_PROCESS
        for name in ("stdout", "stderr"):
            if getattr(sys, name) is None:
                setattr(sys, name, open("CONOUT$", "w", encoding="utf-8", errors="replace"))
    except Exception:
        pass


def main():
    from network.cli import wants_cli
    if wants_cli(sys.argv[1:]):
        _attach_windows_console()
        from network.cli import main as cli_main
        sys.exit(cli_main(sys.argv[1:]))
    from PySide6.QtWidgets import QApplication
    setup_logging()
    remove_stale_debug_log()
    app = QApplication(sys.argv)
    _notifier = _install_error_dialog()  # keep a reference so it is not garbage collected
    try:
        app.setApplicationName("Network Test Tool")
        app.setOrganizationName("NetworkTools")
        # Matches the .desktop file so Linux shells group the window correctly
        app.setDesktopFileName("network-test-tool")

        from PySide6.QtCore import QSettings
        from gui.styles.modern_theme import apply_theme, load_fonts, ui_font, resolve_theme, SYSTEM_CHOICE
        # The theme must be active before any widget is built; NTT_THEME overrides it for testing.
        # No saved choice means "Follow system" (dark when the system setting cannot be read).
        choice = os.environ.get("NTT_THEME") or QSettings("NetworkTools", "NetworkTestTool").value(
            "theme", SYSTEM_CHOICE, type=str)
        apply_theme(resolve_theme(choice))
        # The language is chosen before any widget is built; NTT_LANG ("en" or "tr") overrides it for testing.
        from gui import user_settings
        from utils import i18n
        lang = os.environ.get("NTT_LANG")
        i18n.set_language(lang if lang in ("en", "tr") else i18n.resolve(user_settings.read()["language"]))
        load_fonts()
        app.setFont(ui_font(12.5))

        from gui.main_window import MainWindow
        window = MainWindow(choice)
        window.show()
        code = app.exec()
        from gui.pages.base import leave_process
        leave_process(code)
        sys.exit(code)
    except Exception as e:
        from PySide6.QtWidgets import QMessageBox
        import traceback
        error_msg = f"An error occurred: {e}\n\n" + traceback.format_exc()
        crash_log = log_file_path("crash_log.txt")

        # Log the error
        with open(crash_log, "a") as f:
            f.write(f"\n\n--- Crash at {sys.argv[0]} ---\n")
            f.write(error_msg)

        msg = QMessageBox()
        msg.setIcon(QMessageBox.Critical)
        msg.setWindowTitle("Application Error")
        msg.setText(f"A critical error occurred. Please check {crash_log} for details.")
        msg.setDetailedText(error_msg)
        msg.exec()
        sys.exit(1)


if __name__ == "__main__":
    main()
