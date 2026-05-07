"""
User configuration for Clipster.
Edit this file or (future) use a settings UI.
"""

import os
import platform

# Maximum number of clipboard entries to keep
MAX_HISTORY = 200

# Polling interval in seconds to check clipboard changes
POLL_INTERVAL = 0.5

# Global hotkey to open the clipboard history window
# Format used by pynput: combination of Key names and characters
HOTKEY = "<ctrl>+<alt>+v" if platform.system() == "Windows" else "<cmd>+v"

# Database file location (cross-platform)


if platform.system() == "Windows":
    _base = os.environ.get("APPDATA", os.path.expanduser("~"))
else:
    _base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))

DB_PATH = os.path.join(_base, "clipster", "history.db")

# Maximum characters to display per item in the history list
PREVIEW_LENGTH = 120
