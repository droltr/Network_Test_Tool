"""Layouts that adapt to narrow windows (portrait monitors, high display scaling).

FlowLayout   a row of controls that wraps onto more lines when the width runs out (the Qt "flow
             layout" example). Use it for toolbars and filter rows.
ReflowRow    side-by-side blocks (cards, panels) that stack top to bottom when they no longer fit
             next to each other.
ElidedLabel  a one-line label that shortens its text with "…" instead of widening the page; the full
             text is in the tooltip.

Every page body sits in a scroll area (gui/pages/base.py), so these only decide how a page uses the
width it gets; nothing is ever clipped.
"""
from PySide6.QtCore import Qt, QRect, QSize, QPoint, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLayout, QWidget, QBoxLayout, QSizePolicy

from gui.widgets.common import Label

QWIDGETSIZE_MAX = 16777215


class FlowLayout(QLayout):
    """Lays out items left to right and starts a new line when the next item does not fit."""

    def __init__(self, parent=None, spacing=8, line_spacing=None, margins=(0, 0, 0, 0)):
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self._line_spacing = spacing if line_spacing is None else line_spacing
        self.setContentsMargins(*margins)

    # -- QLayout interface
    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, apply=True)

    def sizeHint(self):
        # Preferred: everything on one line
        left, top, right, bottom = self.getContentsMargins()
        width, height = 0, 0
        for item in self._visible_items():
            hint = item.sizeHint()
            width += hint.width() + (self._spacing if width else 0)
            height = max(height, hint.height())
        return QSize(width + left + right, height + top + bottom)

    def minimumSize(self):
        # Narrowest: the widest single item
        left, top, right, bottom = self.getContentsMargins()
        size = QSize()
        for item in self._visible_items():
            size = size.expandedTo(item.minimumSize())
        return size + QSize(left + right, top + bottom)

    # -- helpers
    def addSpacing(self, _size):
        """Accepted for drop-in use where an hbox had a spacer; a flow line has its own spacing."""

    def addStretch(self, _factor=0):
        """Accepted for drop-in use where an hbox ended with a stretch; flow lines are left-aligned."""

    def _visible_items(self):
        return [item for item in self._items if not (item.widget() and item.widget().isHidden())]

    def _do_layout(self, rect, apply):
        left, top, right, bottom = self.getContentsMargins()
        area = rect.adjusted(left, top, -right, -bottom)
        x, y, line_height = area.x(), area.y(), 0
        line = []

        def place_line():
            # Centre each item vertically on its line, like an hbox does
            for item, px in line:
                hint = item.sizeHint()
                py = y + (line_height - hint.height()) // 2
                item.setGeometry(QRect(QPoint(px, py), hint))

        for item in self._visible_items():
            hint = item.sizeHint()
            if line and x + hint.width() > area.right() + 1:
                if apply:
                    place_line()
                y += line_height + self._line_spacing
                x, line_height, line = area.x(), 0, []
            line.append((item, x))
            x += hint.width() + self._spacing
            line_height = max(line_height, hint.height())
        if apply and line:
            place_line()
        return y + line_height - rect.y() + bottom


class ReflowRow(QWidget):
    """Widgets side by side while they fit at their minimum widths, otherwise one under the other.

    add(widget, stretch, width=None, stacked_height=0):
      stretch         share of the width side by side
      width           fixed width side by side (a side panel); stacked the widget takes the full width
      stacked_height  minimum height when stacked, for charts and lists that would otherwise collapse

    The minimum width is the widest single child, so a scroll area or parent layout can give the row less
    than the side-by-side width and the row stacks instead of forcing the page wider."""

    stacked_changed = Signal(bool)

    def __init__(self, spacing=12, parent=None):
        super().__init__(parent)
        self._box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(spacing)
        # The side-by-side minimum must not become this widget's minimum (it does for a top-level widget)
        self._box.setSizeConstraint(QLayout.SetNoConstraint)
        self._entries = []   # (widget, stretch, fixed width, stacked min height)
        self._stacked = False

    def add(self, widget, stretch=0, width=None, stacked_height=0):
        self._box.addWidget(widget, stretch)
        self._entries.append((widget, stretch, width, stacked_height))
        if width:
            widget.setFixedWidth(width)
        return widget

    @property
    def stacked(self):
        return self._stacked

    def _visible(self):
        return [entry for entry in self._entries if not entry[0].isHidden()]

    @staticmethod
    def _min_width(widget):
        return max(widget.minimumSizeHint().width(), widget.minimumWidth())

    def side_by_side_width(self):
        entries = self._visible()
        if not entries:
            return 0
        widths = [width or self._min_width(widget) for widget, _stretch, width, _h in entries]
        return sum(widths) + self._box.spacing() * (len(entries) - 1)

    def minimumSizeHint(self):
        width = 0
        for widget, _stretch, fixed, _h in self._visible():
            # A fixed-width panel can shrink to its content's minimum once stacked
            width = max(width, widget.minimumSizeHint().width() if fixed else self._min_width(widget))
        return QSize(width, super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply(event.size().width())

    def _apply(self, width):
        stacked = width < self.side_by_side_width()
        if stacked == self._stacked:
            return
        self._stacked = stacked
        self._box.setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
        for index, (widget, stretch, fixed, stacked_height) in enumerate(self._entries):
            # Stacked blocks take their own height; side by side they share the width
            self._box.setStretch(index, 0 if stacked else stretch)
            if fixed:
                widget.setMinimumWidth(0 if stacked else fixed)
                widget.setMaximumWidth(QWIDGETSIZE_MAX if stacked else fixed)
            if stacked_height:
                widget.setMinimumHeight(stacked_height if stacked else 0)
        self.updateGeometry()
        self.stacked_changed.emit(stacked)


class ElidedLabel(Label):
    """One line of text that is shortened with '…' when the space is too small; the full text is then in
    the tooltip. Its minimum width is small, so a long value never widens the page. Same arguments as Label."""

    def __init__(self, text="", px=12.5, weight=400, color=None, mono=False, min_chars=6, parent=None):
        self._full = ""
        self._min_chars = min_chars
        super().__init__("", px, weight, color, mono, parent)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text):
        self._full = str(text)
        self._elide()
        self.updateGeometry()

    def full_text(self):
        return self._full

    def sizeHint(self):
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance(self._full) + 4, super().sizeHint().height())

    def minimumSizeHint(self):
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance("M" * self._min_chars), super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def _elide(self):
        metrics = QFontMetrics(self.font())
        shown = metrics.elidedText(self._full, Qt.ElideRight, max(self.width(), 1))
        if shown != super().text():
            super().setText(shown)
        # The full text only needs a tooltip when it is cut
        self.setToolTip(self._full if shown != self._full else "")
