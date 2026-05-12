#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$SCRIPT_DIR/.venv"
AUTOSTART_DIR="$HOME/.config/autostart"
DESKTOP_FILE="$AUTOSTART_DIR/clipster.desktop"

echo "==> Installing system dependencies..."
sudo apt install -y python3.12-venv libxcb-cursor0

echo "==> Creating virtual environment..."
python3 -m venv "$VENV"

echo "==> Installing Clipster..."
"$VENV/bin/pip" install -e "$SCRIPT_DIR"

echo "==> Setting up autostart on login..."
mkdir -p "$AUTOSTART_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Clipster
Comment=Clipboard Manager
Exec=$VENV/bin/clipster
Icon=edit-paste
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
EOF

echo ""
echo "Done! Clipster will start automatically on next login."
echo "To run now: $VENV/bin/clipster"
