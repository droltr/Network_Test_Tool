"""Page shell: a 48px header (title, subtitle, actions) above the page body, which scrolls."""
import atexit
import html
import logging
import os
import sys
import time

from PySide6.QtCore import Qt, QSize, Signal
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


class _ShrinkLabel(Label):
    """Header subtitle: shown in full when there is room, cut at the right edge when the window is narrow,
    so it never makes the page wider."""

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())


class PageHeader(QFrame):
    """Title, optional underline tabs, subtitle and action buttons on one 48px row.

    When the window is too narrow for the tabs next to the title and actions (portrait monitors, high
    display scaling), the tabs move to a second row under the title instead of being cut off."""

    ROW_H = 48
    TAB_ROW_H = 47
    INLINE_TAB_SPACING = 18
    WRAPPED_TAB_SPACING = 8

    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("pageHeader")
        self.setFixedHeight(self.ROW_H)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._row = QWidget()
        self._row.setFixedHeight(self.ROW_H)
        layout = QHBoxLayout(self._row)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(10)
        self._row_layout = layout
        self.title = Label(title, 15, 600, Colors.TEXT_STRONG)
        self.subtitle = _ShrinkLabel(subtitle, 12.5, color=Colors.TEXT_MUTED)
        layout.addWidget(self.title)
        layout.addSpacing(2)
        self._tabs_holder = QWidget()
        self.tabs = QHBoxLayout(self._tabs_holder)
        self.tabs.setContentsMargins(0, 0, 0, 0)
        self.tabs.setSpacing(self.INLINE_TAB_SPACING)
        layout.addWidget(self._tabs_holder)
        layout.addWidget(self.subtitle)
        layout.addStretch(1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        layout.addLayout(self.actions)
        outer.addWidget(self._row)

        # Second row, used only when the tabs do not fit next to the title
        self._tab_row = QWidget()
        self._tab_row.setFixedHeight(self.TAB_ROW_H)
        self._tab_row_layout = QHBoxLayout(self._tab_row)
        self._tab_row_layout.setContentsMargins(20, 0, 20, 0)
        self._tab_row_layout.addStretch(1)
        self._tab_row.hide()
        outer.addWidget(self._tab_row)
        self._tabs_wrapped = False

    @property
    def tabs_wrapped(self):
        return self._tabs_wrapped

    def _has_tabs(self):
        return self.tabs.count() > 0

    def _base_width(self):
        """Width of the first row without tabs and subtitle: margins, title and action buttons."""
        margins = self._row_layout.contentsMargins()
        return (margins.left() + margins.right() + self.title.sizeHint().width() + 12
                + self.actions.sizeHint().width() + 10)

    def _tabs_width(self, spacing):
        tabs = [self.tabs.itemAt(i).widget() for i in range(self.tabs.count())]
        tabs = [tab for tab in tabs if tab is not None and not tab.isHidden()]
        return sum(tab.sizeHint().width() for tab in tabs) + spacing * max(len(tabs) - 1, 0)

    def _inline_width(self):
        if not self._has_tabs():
            return self._base_width()
        return self._base_width() + self._tabs_width(self.INLINE_TAB_SPACING) + 10

    def minimumSizeHint(self):
        width = self._base_width()
        if self._has_tabs():
            width = max(width, self._tabs_width(self.WRAPPED_TAB_SPACING) + 40)
        return QSize(width, self.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_tabs(event.size().width())

    def _fit_tabs(self, width):
        wrap = self._has_tabs() and width < self._inline_width()
        if wrap == self._tabs_wrapped:
            return
        self._tabs_wrapped = wrap
        # Closer tabs on their own row, so six of them fit a portrait window at 125 % scaling
        self.tabs.setSpacing(self.WRAPPED_TAB_SPACING if wrap else self.INLINE_TAB_SPACING)
        if wrap:
            self._row_layout.removeWidget(self._tabs_holder)
            self._tab_row_layout.insertWidget(0, self._tabs_holder)
        else:
            self._tab_row_layout.removeWidget(self._tabs_holder)
            self._row_layout.insertWidget(2, self._tabs_holder)
        self._tab_row.setVisible(wrap)
        self.setFixedHeight(self.ROW_H + (self.TAB_ROW_H if wrap else 0))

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
        if self.width() > 0:
            self._fit_tabs(self.width())   # other buttons may leave more or less room for the tabs
        self.updateGeometry()


class Page(QWidget):
    """Base class for sidebar pages. The body always scrolls; scroll=True is kept for callers and means the
    page is a long document."""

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
        # Every page body sits in a scroll area, so a page never forces its minimum size on the window:
        # the pages share one QStackedWidget, whose minimum is the largest minimum of all pages. On a
        # narrow or portrait screen (1080 px wide, or less with display scaling) the window could not
        # shrink to the screen and the right side was cut off. Pages that reflow (ResponsiveRow) fit the
        # width; anything that still does not fit scrolls instead of being clipped.
        area = QScrollArea()
        area.setObjectName("pageScroll")
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        area.setWidget(self.body_widget)
        outer.addWidget(area, 1)
        self.scroll_area = area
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
