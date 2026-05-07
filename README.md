# Clipster

A cross-platform clipboard manager — like Windows+V, but open source. Supports text and images.

## Features

- Clipboard history (stores last 200 items)
- Text **and image** support with thumbnails
- Global hotkey to open history
  - **Windows**: `Ctrl+Alt+V`
  - **Linux/Mac**: `Super+V`
- System tray icon
- Search/filter through history
- Click or press Enter to paste any previous item
- Persistent history across reboots (SQLite)
- Lightweight — pure Python + PyQt6

## Requirements

- Python 3.10+
- Works on **Windows**, **Linux**, and **macOS**

## Installation

```bash
git clone https://github.com/joaomarlongov/clipster.git
cd clipster
pip install -e .
```

## Usage

```bash
clipster
```

- Press the hotkey to open clipboard history
- Type to search/filter
- Use arrow keys to navigate, Enter to paste
- Press Esc to close
- Right-click the tray icon for options (open, clear, quit)

## Architecture

```
clipster/
├── main.py        # Entry point, wires everything together
├── config.py      # User preferences (hotkey, limits, paths)
├── store.py       # SQLite persistence via SQLAlchemy (text + images)
├── watcher.py     # QClipboard signal-based watcher (text + images)
├── hotkey.py      # Global hotkey listener via pynput (daemon thread)
└── ui/
    ├── window.py  # History popup window (PyQt6)
    └── tray.py    # System tray icon + menu (PyQt6)
```

## Contributing

PRs are welcome! Please open an issue first to discuss what you'd like to change.

## License

MIT