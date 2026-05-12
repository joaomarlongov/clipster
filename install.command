#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$SCRIPT_DIR/.venv"
PLIST_DIR="$HOME/Library/LaunchAgents"
PLIST_FILE="$PLIST_DIR/com.clipster.plist"

echo "==> Creating virtual environment..."
python3 -m venv "$VENV"

echo "==> Installing Clipster..."
"$VENV/bin/pip" install -e "$SCRIPT_DIR"

echo "==> Setting up autostart on login..."
mkdir -p "$PLIST_DIR"
cat > "$PLIST_FILE" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.clipster</string>
    <key>ProgramArguments</key>
    <array>
        <string>$VENV/bin/clipster</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
</dict>
</plist>
EOF

launchctl load "$PLIST_FILE"

echo ""
echo "Done! Clipster will start automatically on next login."
echo "To run now: $VENV/bin/clipster"
