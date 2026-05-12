"""
System tray icon with context menu.
"""

import logging
from pathlib import Path

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QPixmap, QColor, QPainter
from PyQt6.QtCore import QSize, Qt

logger = logging.getLogger(__name__)

# To use a custom icon, replace this file (PNG or SVG, ideally 64x64):
_ICON_PATH = Path(__file__).parent.parent / "assets" / "icon.png"


def _make_icon() -> QIcon:
    if _ICON_PATH.exists():
        return QIcon(str(_ICON_PATH))
    # Fallback: draw icon programmatically if file is missing
    pixmap = QPixmap(QSize(32, 32))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#3a6edb"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 24, 26, 3, 3)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(10, 0, 12, 8, 2, 2)
    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    def __init__(self, window, store, parent=None):
        super().__init__(parent)
        self.window = window
        self.store = store
        self.setIcon(_make_icon())
        self.setToolTip("Clipster — Clipboard Manager")
        self._build_menu()
        self.activated.connect(self._on_activated)
        self.show()

    def _build_menu(self):
        menu = QMenu()
        open_action = menu.addAction("📋 Open History")
        open_action.triggered.connect(self.window.show_and_focus)
        menu.addSeparator()
        clear_action = menu.addAction("🗑 Clear History")
        clear_action.triggered.connect(self._clear)
        menu.addSeparator()
        quit_action = menu.addAction("✕ Quit")
        quit_action.triggered.connect(self._quit)
        self.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.window.show_and_focus()

    def _clear(self):
        self.store.clear()

    def _quit(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.quit()
