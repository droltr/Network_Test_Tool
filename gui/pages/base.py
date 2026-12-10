"""Page shell: a 48px header (title, subtitle, actions) above the page body."""
import atexit
import html
import logging
import os
import sys
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QScrollArea, QMessageBox

from gui.file_dialogs import get_save_file_name
from gui.styles import modern_theme
from gui.styles.modern_theme import Colors, mono_font, ui_font
from gui.widgets.common import Label
from utils.i18n import _


logger = logging.getLogger(__name__)

# Threads that did not finish in time; referenced here so they are never destroyed while running
_detached_threads = []


def finish_thread(thread, timeout_ms):
    """Wait at most timeout_ms for a QThread to finish; never blocks the GUI thread longer.

    A thread that is still running (e.g. stuck in a DNS lookup that cannot be interrupted) is detached:
    unparented (setParent(None)) and kept referenced at module level, so neither its parent nor Python
    destroys the QThread object while it runs ("QThread: Destroyed while thread is still running" aborts
    the app). It finishes on its own; leave_process() and the atexit wait deal with it at process exit.
    Returns True if the thread has finished."""
    if thread is None or not thread.isRunning() or thread.wait(timeout_ms):
        return True
    thread.setParent(None)
    _detached_threads.append(thread)
    return False


def detached_threads_running():
    """Return the detached threads that are still running; finished or deleted ones are pruned."""
    running = []
    for thread in list(_detached_threads):
        try:
            alive = thread.isRunning()
        except RuntimeError:  # the C++ object is already deleted
            alive = False
        if alive:
            running.append(thread)
    _detached_threads[:] = running
    return running


def wait_for_detached_threads(timeout_ms):
    """Wait for the running detached threads with one shared deadline. True if none is running afterwards."""
    try:
        deadline = time.monotonic() + timeout_ms / 1000.0
        for thread in detached_threads_running():
            remaining_ms = max(0, int((deadline - time.monotonic()) * 1000))
            try:
                thread.wait(remaining_ms)
            except RuntimeError:
                pass
        return not detached_threads_running()
    except Exception:
        return False


# Runs at interpreter exit, before PySide6's own exit cleanup (atexit is LIFO and PySide6 was imported
# first). PySide6 destroys Python-owned QObjects then, and destroying a running QThread aborts the process
# ("QThread: Destroyed while thread is still running"). Waiting here gives detached threads time to end.
# It must not call os._exit: the exit code is unknown here and a failing run must keep its code.
atexit.register(wait_for_detached_threads, 5000)


def leave_process(code):
    """End the application after the event loop returned; for the normal exit path.

    A running QThread cannot be destroyed safely, so if a detached thread is still busy after a short
    wait, the process ends with os._exit(code) without running destructors. This is the PySide6
    replacement for the old sip.transferto ownership transfer. Otherwise it simply returns."""
    if wait_for_detached_threads(2000):
        return
    logger.warning("Exiting while %d background thread(s) are still busy", len(detached_threads_running()))
    logging.shutdown()
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except Exception:
            pass
    os._exit(code)


class PageHeader(QFrame):
    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("pageHeader")
        self.setFixedHeight(48)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(10)
        self.title = Label(title, 15, 600, Colors.TEXT_STRONG)
        self.subtitle = Label(subtitle, 12.5, color=Colors.TEXT_MUTED)
        layout.addWidget(self.title)
        layout.addSpacing(2)
        self.tabs = QHBoxLayout()
        self.tabs.setSpacing(18)
        layout.addLayout(self.tabs)
        layout.addWidget(self.subtitle)
        layout.addStretch(1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        layout.addLayout(self.actions)

    def set_subtitle(self, text, mono=False):
        self.subtitle.setFont(mono_font(12) if mono else ui_font(12.5))
        self.subtitle.setText(text)

    def set_subtitle_parts(self, mono_text, text):
        """Mono host or address followed by muted UI text, e.g. '8.8.8.8 · completed 19:04'."""
        self.subtitle.setFont(ui_font(12.5))
        self.subtitle.setText(f'<span style="font-family: \'{modern_theme.MONO_FAMILY}\'; font-size: 9pt;">'
                              f'{html.escape(mono_text)}</span>&nbsp;&nbsp;· {html.escape(text)}')

    def set_actions(self, *buttons):
        """Show exactly these action buttons (others added before are hidden)."""
        for i in range(self.actions.count()):
            widget = self.actions.itemAt(i).widget()
            if widget:
                widget.setVisible(widget in buttons)
        for btn in buttons:
            if self.actions.indexOf(btn) < 0:
                self.actions.addWidget(btn)
            btn.setVisible(True)


class Page(QWidget):
    """Base class for sidebar pages."""

    running_changed = Signal(bool)
    navigate = Signal(str, object)   # page key, payload

    def __init__(self, title, subtitle="", scroll=False, parent=None):
        super().__init__(parent)
        self.setObjectName("pageBody")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = PageHeader(title, subtitle)
        outer.addWidget(self.header)

        self.body_widget = QWidget()
        self.body = QVBoxLayout(self.body_widget)
        self.body.setContentsMargins(20, 18, 20, 18)
        self.body.setSpacing(12)
        if scroll:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.NoFrame)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            area.setWidget(self.body_widget)
            outer.addWidget(area, 1)
        else:
            outer.addWidget(self.body_widget, 1)
        self._running = False

    def set_running(self, running):
        if running != self._running:
            self._running = running
            self.running_changed.emit(running)

    @property
    def running(self):
        return self._running

    def handle_request(self, payload):
        """Called when another page navigates here with a payload."""

    def cleanup(self):
        """Stop threads and timers before the window closes."""

    def save_text(self, title, default_name, text):
        """Ask where to save text (native dialog where available). Returns the chosen path or None."""
        path = get_save_file_name(self, title, default_name, _("Text Files (*.txt);;All Files (*)"))
        if not path:
            return None
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        except OSError as exc:
            logging.getLogger(__name__).warning("Could not save %s: %s", path, exc)
            QMessageBox.warning(self, title, _("Could not save the file:\n{path}\n\n{reason}").format(
                path=path, reason=exc.strerror or exc))
            return None
        return path
