"""
Clipboard watcher using Qt's QClipboard.dataChanged signal.
Runs on the main thread — no polling thread needed.
Handles both text and image clipboard content.
"""

import hashlib
import logging

from PyQt6.QtCore import QObject, QByteArray, QBuffer, QIODevice, QTimer
from PyQt6.QtWidgets import QApplication

from clipster.store import Store

logger = logging.getLogger(__name__)


class ClipboardWatcher(QObject):
    def __init__(self, store: Store, on_change=None):
        super().__init__()
        self.store = store
        self.on_change = on_change
        self._last_text = ""
        self._last_image_hash = ""
        self._skip = False

    def start(self):
        clipboard = QApplication.clipboard()
        clipboard.dataChanged.connect(self._on_change)
        logger.info("Clipboard watcher started.")

    def _on_change(self):
        if self._skip:
            self._skip = False
            return
        # Delay read so the source app finishes writing to clipboard first
        QTimer.singleShot(150, self._process_clipboard)

    def _process_clipboard(self):
        try:
            clipboard = QApplication.clipboard()
            mime = clipboard.mimeData()
            if mime is None:
                return

            if mime.hasImage():
                image = clipboard.image()
                if image.isNull():
                    return
                ba = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                image.save(buf, "PNG")
                img_bytes = bytes(ba)
                img_hash = hashlib.sha256(img_bytes).hexdigest()
                if img_hash != self._last_image_hash:
                    self._last_image_hash = img_hash
                    self._last_text = ""
                    self.store.add_image(img_bytes, img_hash)
                    logger.debug("New image captured from clipboard.")
                    if self.on_change:
                        self.on_change()
            elif mime.hasText():
                text = clipboard.text()
                if text and text != self._last_text:
                    self._last_text = text
                    self._last_image_hash = ""
                    self.store.add(text)
                    logger.debug(f"New text entry: {text[:60]!r}")
                    if self.on_change:
                        self.on_change()
        except Exception as e:
            logger.warning(f"Clipboard read error: {e}")