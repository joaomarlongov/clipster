"""
Clipster — Clipboard Manager
Entry point: wires together store, watcher, hotkey, and UI.
"""

import sys
import logging

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QMetaObject, Qt

from clipster.store import Store
from clipster.watcher import ClipboardWatcher
from clipster.hotkey import HotkeyListener
from clipster.ui.window import HistoryWindow
from clipster.ui.tray import TrayIcon

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    store = Store()
    window = HistoryWindow(store)
    tray = TrayIcon(window, store)

    # Watcher runs on main thread via Qt clipboard signal — direct call is safe
    def on_clip_change():
        window.refresh()

    watcher = ClipboardWatcher(store, on_change=on_clip_change)
    window.watcher = watcher
    watcher.start()

    # Hotkey runs in pynput thread — must use invokeMethod to cross to main thread
    def on_hotkey():
        QMetaObject.invokeMethod(window, "show_and_focus", Qt.ConnectionType.QueuedConnection)

    hotkey = HotkeyListener(on_trigger=on_hotkey)
    hotkey.start()

    from clipster import config
    logger.info(f"Clipster is running. Hotkey: {config.HOTKEY}")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()