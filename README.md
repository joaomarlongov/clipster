# Clipster

A cross-platform clipboard manager — like Windows+V, but open source. Supports text and images.

## Features

- Clipboard history (stores last 200 items)
- Text **and image** support with thumbnails
- Global hotkey to open history: `Ctrl+Alt+V` (all platforms)
- System tray icon
- Search/filter through history
- Click or press Enter to paste any previous item
- Persistent history across reboots (SQLite)
- Lightweight — pure Python + PyQt6

## Requirements

- Python 3.10+
- Works on **Windows**, **Linux**, and **macOS**

## Installation

### Linux (Debian/Ubuntu) — recommended

Clone the repo and run the install script. It sets up the virtual environment, installs dependencies, and configures autostart on login:

```bash
git clone https://github.com/joaomarlongov/clipster.git
cd clipster
chmod +x install.sh
./install.sh
```

To run immediately after installing:

```bash
.venv/bin/clipster
```

Clipster will start automatically on every login from now on.

### Manual setup (Linux)

```bash
sudo apt install python3.12-venv libxcb-cursor0
git clone https://github.com/joaomarlongov/clipster.git
cd clipster
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Windows / macOS

```bash
git clone https://github.com/joaomarlongov/clipster.git
cd clipster
pip install -e .
```

## Usage

```bash
.venv/bin/clipster          # Linux (no need to activate venv)
source .venv/bin/activate   # or activate first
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