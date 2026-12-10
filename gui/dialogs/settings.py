"""Settings dialog (File > Settings): test targets, local history and the notification area."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QCheckBox, QComboBox, QMessageBox,
                               QScrollArea, QWidget, QFrame, QSystemTrayIcon)

from gui import user_settings
from gui.recent import history_store
from gui.styles.modern_theme import Colors
from gui.widgets.common import Card, Label, LineInput, section_label, button
from utils.i18n import _, N_

LANGUAGE_TITLES = [("system", N_("System default")), ("en", "English"), ("tr", "T\u00fcrk\u00e7e")]

# key -> (caption, help text naming the pages that use the target)
TARGET_FIELDS = [
    ("internet_ping_host", N_("Internet ping host"),
     N_("Pinged to check the internet connection. Used by Speed test (latency), the Dashboard, Network health, "
        "the Troubleshooter and the \"Try ... instead\" suggestion in Diagnose host.")),
    ("secondary_ping_host", N_("Secondary ping host"),
     N_("A second host for comparison. Used by the Troubleshooter for the route check.")),
    ("dns_test_name", N_("DNS test name"),
     N_("Resolved to check that DNS works. Used by the Dashboard connection path, Diagnose host and the "
        "Troubleshooter.")),
    ("http_test_url", N_("Web test address"),
     N_("Opened to check that web pages load (http:// or https://). Used by the Dashboard and the "
        "Troubleshooter.")),
]


class SettingsDialog(QDialog):
    applied = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Settings"))
        self.resize(640, 560)
        self.setMinimumSize(520, 420)
        self.setStyleSheet(f"QDialog {{ background: {Colors.BG}; }}")
        self.stored = user_settings.read()
        self.fields = {}
        self.error_labels = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 4, 0)
        body.setSpacing(12)

        # ---------------------------------------------------------------- language
        language_card = Card(margins=(14, 12, 14, 12), spacing=6)
        language_card.body.addWidget(section_label(_("Language")))
        self.language_combo = QComboBox()
        self.language_combo.setAccessibleName(_("Language"))
        for key, title in LANGUAGE_TITLES:
            self.language_combo.addItem(_(title), key)
        language_card.body.addWidget(self.language_combo)
        language_note = Label(_("The window is rebuilt when the language changes."), 11.5, color=Colors.TEXT_MUTED)
        language_note.setWordWrap(True)
        language_card.body.addWidget(language_note)
        body.addWidget(language_card)

        # ---------------------------------------------------------------- test targets
        targets_card = Card(margins=(14, 12, 14, 12), spacing=6)
        targets_card.body.addWidget(section_label(_("Test targets")))
        for key, caption, help_text in TARGET_FIELDS:
            targets_card.body.addWidget(Label(_(caption), 12.5, 600))
            field = LineInput(height=32)
            field.setAccessibleName(_(caption))
            self.fields[key] = field
            targets_card.body.addWidget(field)
            error = Label("", 11.5, color=Colors.RED)
            error.setWordWrap(True)
            error.setVisible(False)
            self.error_labels[key] = error
            targets_card.body.addWidget(error)
            note = Label(_(help_text), 11.5, color=Colors.TEXT_MUTED)
            note.setWordWrap(True)
            targets_card.body.addWidget(note)
        body.addWidget(targets_card)

        # ---------------------------------------------------------------- history
        history_card = Card(margins=(14, 12, 14, 12), spacing=6)
        history_card.body.addWidget(section_label(_("History")))
        self.history_check = QCheckBox(_("Keep test results in the local history"))
        history_card.body.addWidget(self.history_check)
        self.history_count_label = Label("", 12, color=Colors.TEXT_MUTED)
        self.history_count_label.setWordWrap(True)
        history_card.body.addWidget(self.history_count_label)
        self.delete_history_button = button(_("Delete all history..."), "secondary", 30)
        row = QHBoxLayout()
        row.addWidget(self.delete_history_button)
        row.addStretch(1)
        history_card.body.addLayout(row)
        self.delete_history_button.clicked.connect(self.delete_history)
        body.addWidget(history_card)

        # ---------------------------------------------------------------- notification area
        tray_card = Card(margins=(14, 12, 14, 12), spacing=6)
        tray_card.body.addWidget(section_label(_("Notification area")))
        self.tray_check = QCheckBox(_("Keep running in the notification area when the window is closed"))
        self.notify_check = QCheckBox(_("Notify when the connection goes offline"))
        tray_card.body.addWidget(self.tray_check)
        tray_card.body.addWidget(self.notify_check)
        self.tray_note = Label("", 11.5, color=Colors.TEXT_MUTED)
        self.tray_note.setWordWrap(True)
        tray_card.body.addWidget(self.tray_note)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_check.setEnabled(False)
            self.notify_check.setEnabled(False)
            self.tray_note.setText(_("Not available on this system"))
        else:
            self.tray_note.setVisible(False)
        body.addWidget(tray_card)
        body.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        # ---------------------------------------------------------------- buttons
        self.defaults_button = button(_("Restore defaults"), "ghost", 32)
        self.cancel_button = button(_("Cancel"), "secondary", 32)
        self.save_button = button(_("Save"), "primary", 32)
        self.save_button.setDefault(True)
        buttons = QHBoxLayout()
        buttons.addWidget(self.defaults_button)
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        root.addLayout(buttons)
        self.defaults_button.clicked.connect(self.restore_defaults)
        self.cancel_button.clicked.connect(self.reject)
        self.save_button.clicked.connect(self.save)

        self.fill(self.stored)
        self.refresh_history()

    # ------------------------------------------------------------------ form
    def fill(self, values):
        for key, field in self.fields.items():
            field.setText(str(values.get(key, user_settings.DEFAULTS[key])))
        self.history_check.setChecked(bool(values.get("history_enabled", True)))
        self.tray_check.setChecked(bool(values.get("close_to_tray", False)))
        self.notify_check.setChecked(bool(values.get("notify_offline", True)))
        index = self.language_combo.findData(values.get("language", user_settings.DEFAULTS["language"]))
        self.language_combo.setCurrentIndex(max(index, 0))
        self.clear_errors()

    def clear_errors(self):
        for key, label in self.error_labels.items():
            label.setText("")
            label.setVisible(False)
            self.fields[key].set_error(False)

    def values(self):
        values = {key: field.text().strip() for key, field in self.fields.items()}
        values["history_enabled"] = self.history_check.isChecked()
        values["close_to_tray"] = self.tray_check.isChecked()
        values["notify_offline"] = self.notify_check.isChecked()
        values["sidebar_visible"] = self.stored.get("sidebar_visible", True)
        values["language"] = self.language_combo.currentData()
        return values

    def restore_defaults(self):
        """Fill the form with the defaults; nothing is stored until Save."""
        self.fill(dict(user_settings.DEFAULTS))

    def save(self):
        values = self.values()
        errors = user_settings.validate(values)
        self.clear_errors()
        if errors:
            for key, message in errors.items():
                self.error_labels[key].setText(message)
                self.error_labels[key].setVisible(True)
                self.fields[key].set_error(True)
            return
        try:
            user_settings.write(values)
        except ValueError as e:   # validate() passed, so this is unexpected; keep the dialog open
            first = next(iter(self.error_labels.values()))
            first.setText(str(e))
            first.setVisible(True)
            return
        user_settings.apply(values)
        self.applied.emit(values)
        self.accept()

    # ------------------------------------------------------------------ history
    def refresh_history(self):
        store = history_store()
        if store is None:
            self.history_count_label.setText(_("History is turned off or not available."))
            self.delete_history_button.setEnabled(False)
            return
        count = store.count()
        self.history_count_label.setText(_("{count} stored entry").format(count=count) if count == 1
                                            else _("{count} stored entries").format(count=count))
        self.delete_history_button.setEnabled(True)

    def delete_history(self):
        store = history_store()
        if store is None:
            return
        answer = QMessageBox.question(
            self, _("Delete all history"),
            _("Delete every saved test result from the local history? This cannot be undone."),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            store.delete_all()
            self.refresh_history()
