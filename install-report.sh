#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

if [[ $EUID -ne 0 ]]; then
    echo "Please run as root."
    exit 1
fi

install -d /root/scripts

install -m 700 scripts/daily-report.py \
    /root/scripts/daily-report.py

install -m 644 systemd/production-daily-report.service \
    /etc/systemd/system/

install -m 644 systemd/production-daily-report.timer \
    /etc/systemd/system/

systemctl daemon-reload

systemctl enable --now production-daily-report.timer

systemctl list-timers production-daily-report.timer

echo "Daily report installed successfully."
