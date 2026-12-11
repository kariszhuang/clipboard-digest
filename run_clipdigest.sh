#!/bin/bash
# Usage:
#   ./run_clipdigest.sh             start the clipboard monitor + summary worker
#   ./run_clipdigest.sh insights    generate the daily report (extra args are passed through)

set -euo pipefail

# Always run from the project root (needed when started by launchd)
cd "$(dirname "$0")"

cleanup() {
  if [[ -n "${WORKER_PID:-}" ]]; then
    kill "$WORKER_PID" 2>/dev/null || true
  fi
}

# Load .env variables if exists
if [ -f ".env" ]; then
  set -a
  source .env
  set +a
else
  echo "⚠️  Warning: .env file not found. Skipping."
fi

# Activate virtual environment if exists
if [ -d "venv" ]; then
  source venv/bin/activate
else
  echo "⚠️  Warning: venv not found. Skipping virtualenv activation."
fi

# Add project root to PYTHONPATH
export PYTHONPATH="${PYTHONPATH:-}:$(pwd)"

if [[ "${1:-}" == "insights" ]]; then
  shift
  exec python3 -m src.insights_worker "$@"
fi

# Ensure cleanup on exit
trap cleanup SIGINT SIGTERM EXIT

# Start summary worker
echo "🧠 Starting Summary Worker..."
python3 -m src.summary_worker &
WORKER_PID=$!

# Start clipboard monitor
echo "📋 Starting ClipboardDigest Monitor..."
python3 -m src.monitor_clipboard
