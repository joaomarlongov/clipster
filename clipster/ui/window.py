"""
Clipboard history popup window.
Opens on hotkey, lists history (text + images), pastes on click.
"""

import time
import logging

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
    QListWidgetItem, QLineEdit, QLabel, QPushButton, QApplication,
)
from PyQt6.QtCore import Qt, QTimer, QSize, QPoint, pyqtSlot
from PyQt6.QtGui import QKeyEvent, QPixmap, QIcon, QImage, QMouseEvent
from pynput.keyboard import Key, Controller

from clipster import config
from clipster.store import Store, ClipItem

logger = logging.getLogger(__name__)
_keyboard = Controller()


def _paste():
    """Simulate Ctrl+V to paste into the previously focused window."""
    _keyboard.press(Key.ctrl)
    _keyboard.press("v")
    _keyboard.release("v")
    _keyboard.release(Key.ctrl)


class DraggableHeader(QWidget):
    """Header bar that allows dragging the parent window."""

    def __init__(self, parent_window):
        super().__init__(parent_window)
        self._parent_window = parent_window
        self._drag_pos = None

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._parent_window.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self._parent_window.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None


class HistoryWindow(QWidget):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.watcher = None
        self._pending_entry = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("Clipster")
        self.setWindowFlags(
            Qt.WindowType.Tool |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setMinimumWidth(480)
        self.setMaximumHeight(500)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        header_widget = DraggableHeader(self)
        header_widget.setCursor(Qt.CursorShape.SizeAllCursor)
        header = QHBoxLayout(header_widget)
        header.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Clipster")
        title.setStyleSheet("font-weight: bold; font-size: 14px; color: #ffffff;")
        header.addWidget(title)
        header.addStretch()

        clear_btn = QPushButton("Clear all")
        clear_btn.setStyleSheet(
            "QPushButton { color: #e05252; border: none; font-size: 11px; padding: 4px 8px; }"
            "QPushButton:hover { color: #ff6b6b; }"
        )
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_all)
        header.addWidget(clear_btn)

        close_btn = QPushButton("✕")
        close_btn.setStyleSheet(
            "QPushButton { color: #888; border: none; font-size: 14px; padding: 2px 6px; }"
            "QPushButton:hover { color: #fff; background: #e05252; border-radius: 3px; }"
        )
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        layout.addWidget(header_widget)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search history…")
        self.search.textChanged.connect(self._filter)
        self.search.setStyleSheet(
            "QLineEdit { border: 1px solid #444; border-radius: 4px;"
            " padding: 4px 8px; background: #2b2b2b; color: #eee; }"
        )
        layout.addWidget(self.search)

        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(48, 48))
        self.list_widget.setStyleSheet(
            "QListWidget { background: #1e1e1e; border: none; color: #ddd; }"
            "QListWidget::item { padding: 6px 8px; border-bottom: 1px solid #333; }"
            "QListWidget::item:selected { background: #3a6edb; color: #fff; }"
            "QListWidget::item:hover { background: #2d2d2d; }"
        )
        self.list_widget.itemActivated.connect(self._on_item_activated)
        layout.addWidget(self.list_widget)

        hint = QLabel("↑↓ navigate  •  Enter to paste  •  Esc to close")
        hint.setStyleSheet("color: #666; font-size: 10px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        self.setStyleSheet("QWidget { background: #252526; }")

    @pyqtSlot()
    def show_and_focus(self):
        self._refresh_list()
        self.search.clear()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus()
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        screen = self.screen().availableGeometry()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.center().y() - self.height() // 2,
        )

    @pyqtSlot()
    def refresh(self):
        """Called when a new item is copied."""
        if self.isVisible():
            self._refresh_list()

    def _refresh_list(self, filter_text=""):
        self.list_widget.clear()
        entries = self.store.get_all()
        for entry in entries:
            if entry.entry_type == "image":
                label = "[Image]"
                if filter_text and filter_text.lower() not in label.lower():
                    continue
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, entry)
                if entry.image_data:
                    pixmap = QPixmap()
                    pixmap.loadFromData(entry.image_data)
                    if not pixmap.isNull():
                        thumb = pixmap.scaled(
                            48, 48,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                        item.setIcon(QIcon(thumb))
                        item.setText(f"[Image]  {pixmap.width()}x{pixmap.height()}px")
                    else:
                        item.setText("[Image]")
                else:
                    item.setText("[Image]")
                self.list_widget.addItem(item)
            else:
                preview = (entry.content or "").replace("\n", " ").replace("\r", "")
                if filter_text.lower() not in preview.lower():
                    continue
                if len(preview) > config.PREVIEW_LENGTH:
                    preview = preview[: config.PREVIEW_LENGTH] + "…"
                item = QListWidgetItem(preview)
                item.setData(Qt.ItemDataRole.UserRole, entry)
                self.list_widget.addItem(item)

    def _filter(self, text):
        self._refresh_list(filter_text=text)

    def _on_item_activated(self, item: QListWidgetItem):
        self._pending_entry = item.data(Qt.ItemDataRole.UserRole)
        self.hide()
        QTimer.singleShot(300, self._set_clipboard_and_paste)

    def _set_clipboard_and_paste(self):
        entry = self._pending_entry
        clipboard = QApplication.clipboard()
        if self.watcher:
            self.watcher._skip = True
        if entry.entry_type == "image" and entry.image_data:
            image = QImage()
            image.loadFromData(entry.image_data)
            clipboard.setImage(image)
        else:
            clipboard.setText(entry.content or "")
        QTimer.singleShot(100, _paste)

    def _clear_all(self):
        self.store.clear()
        self.list_widget.clear()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.list_widget.currentItem()
            if item:
                self._on_item_activated(item)
        elif event.key() == Qt.Key.Key_Down:
            row = self.list_widget.currentRow()
            if row < self.list_widget.count() - 1:
                self.list_widget.setCurrentRow(row + 1)
        elif event.key() == Qt.Key.Key_Up:
            row = self.list_widget.currentRow()
            if row > 0:
                self.list_widget.setCurrentRow(row - 1)
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        QTimer.singleShot(100, self._hide_if_not_focused)

    def _hide_if_not_focused(self):
        if not self.isActiveWindow():
            self.hide()