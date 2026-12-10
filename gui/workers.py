"""Shared worker thread: run one function off the GUI thread and emit its result."""
import logging

from PySide6.QtCore import QThread, Signal


class FuncThread(QThread):
    """Runs `func()` in a QThread. Emits `done(result)`, or `failed(message)` if it raised.

    The exception itself stays available as `self.error` for callers that need the object.
    """
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self.func = func
        self.error = None

    def run(self):
        try:
            result = self.func()
        except Exception as exc:
            self.error = exc
            logging.getLogger(__name__).exception("Worker function failed")
            self.failed.emit(str(exc) or exc.__class__.__name__)
            return
        self.done.emit(result)
