#!/bin/bash
# Install or remove a macOS launchd job that writes the daily report.
#
#   scripts/schedule_report.sh install     run every day at REPORT_TIME (default 23:30)
#   scripts/schedule_report.sh uninstall
#   scripts/schedule_report.sh status

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.clipboarddigest.daily-report"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_DIR="$ROOT/reports/logs"

REPORT_TIME="23:30"
if [ -f "$ROOT/.env" ]; then
  value="$(grep -E '^REPORT_TIME=' "$ROOT/.env" | tail -1 | cut -d= -f2 | tr -d '"' || true)"
  REPORT_TIME="${value:-$REPORT_TIME}"
fi
HOUR=$((10#${REPORT_TIME%%:*}))
MINUTE=$((10#${REPORT_TIME##*:}))

case "${1:-}" in
  install)
    mkdir -p "$(dirname "$PLIST")" "$LOG_DIR"
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$ROOT/run_clipdigest.sh</string>
    <string>insights</string>
    <string>--hours</string>
    <string>24</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>$HOUR</integer>
    <key>Minute</key><integer>$MINUTE</integer>
  </dict>
  <key>StandardOutPath</key><string>$LOG_DIR/daily-report.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/daily-report.log</string>
</dict>
</plist>
EOF
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    printf "✅ Daily report scheduled at %02d:%02d. Logs: %s\n" "$HOUR" "$MINUTE" "$LOG_DIR"
    ;;
  uninstall)
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "🗑️  Daily report schedule removed."
    ;;
  status)
    launchctl print "gui/$(id -u)/$LABEL" 2>/dev/null | grep -E "state|last exit" || echo "Not scheduled."
    ;;
  *)
    echo "Usage: $0 install|uninstall|status" >&2
    exit 1
    ;;
esac
