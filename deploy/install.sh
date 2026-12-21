#!/usr/bin/env sh
set -eu

linger="$(loginctl show-user "$USER" -p Linger 2>/dev/null || true)"
if [ "$linger" != "Linger=yes" ]; then
    echo "Error: user lingering is disabled; ask an administrator to enable it before installing user timers." >&2
    exit 1
fi

cd /home/gapscan/gap-scanner
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
mkdir -p "$HOME/.config/systemd/user"
cp deploy/gapscan-open.service deploy/gapscan-open.timer \
   deploy/gapscan-close.service deploy/gapscan-close.timer \
   deploy/gapscan-premarket-0900.service deploy/gapscan-premarket-0900.timer \
   deploy/gapscan-premarket-0925.service deploy/gapscan-premarket-0925.timer \
   "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now gapscan-premarket-0900.timer gapscan-premarket-0925.timer \
    gapscan-open.timer gapscan-close.timer
