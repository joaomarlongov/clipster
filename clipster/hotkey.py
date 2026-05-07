"""
Global hotkey registration via pynput.
Runs in its own daemon thread.
"""

import threading
import logging

from pynput import keyboard

from clipster import config

logger = logging.getLogger(__name__)


class HotkeyListener(threading.Thread):
    def __init__(self, on_trigger):
        super().__init__(daemon=True, name="HotkeyListener")
        self.on_trigger = on_trigger
        self._listener = None

    def run(self):
        logger.info(f"Hotkey listener started: {config.HOTKEY}")
        with keyboard.GlobalHotKeys({config.HOTKEY: self._handle}) as listener:
            self._listener = listener
            listener.join()

    def _handle(self):
        logger.debug("Hotkey triggered.")
        self.on_trigger()

    def stop(self):
        if self._listener:
            self._listener.stop()
