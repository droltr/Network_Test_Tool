"""Opening local files and folders with the system's default application."""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def open_local_file(path):
    """Open a local file or folder with the system's default app (the HTML report in the browser)."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))
