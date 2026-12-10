"""Application logging and last-resort exception hooks (no PySide6 or psutil imports)."""
import logging
import logging.handlers
import os
import sys
import threading
import traceback

LOG_NAME = "network-test-tool.log"
_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_MARK = "_ntt_app_log_handler"


def log_path():
    from utils import paths
    return os.path.join(paths.state_dir(), LOG_NAME)


def setup_logging():
    """Configure the root logger once: rotating file in the state dir (1 MB x 3 backups).
    INFO by default, DEBUG with NTT_DEBUG=1. Falls back to a NullHandler. Never raises."""
    try:
        root = logging.getLogger()
        level = logging.DEBUG if os.environ.get("NTT_DEBUG") == "1" else logging.INFO
        root.setLevel(level)
        for h in root.handlers:
            if getattr(h, _MARK, False):
                return
        try:
            handler = logging.handlers.RotatingFileHandler(
                log_path(), maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
            handler.setFormatter(logging.Formatter(_FORMAT))
        except Exception:
            handler = logging.NullHandler()
        setattr(handler, _MARK, True)
        root.addHandler(handler)
    except Exception:
        pass


def _report(exc_type, exc_value, exc_tb, notify, source):
    try:
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logging.getLogger("crash").error("Unhandled exception in %s:\n%s", source, text)
        if notify is not None:
            try:
                notify("%s: %s" % (getattr(exc_type, "__name__", "Error"), exc_value), text)
            except Exception:
                pass
    except Exception:
        pass


def install_exception_hooks(notify=None):
    """Log unhandled exceptions from any thread and optionally call notify(summary, traceback)."""
    original_sys = sys.excepthook
    original_thread = getattr(threading, "excepthook", None)

    def sys_hook(exc_type, exc_value, exc_tb):
        try:
            if exc_type is not None and issubclass(exc_type, KeyboardInterrupt):
                original_sys(exc_type, exc_value, exc_tb)
                return
        except Exception:
            return
        _report(exc_type, exc_value, exc_tb, notify, "main thread")

    def thread_hook(args):
        try:
            if args.exc_type is not None and issubclass(args.exc_type, SystemExit):
                return
            name = args.thread.name if args.thread is not None else "unknown thread"
            _report(args.exc_type, args.exc_value, args.exc_traceback, notify, "thread " + name)
        except Exception:
            pass

    sys.excepthook = sys_hook
    if original_thread is not None:
        threading.excepthook = thread_hook
