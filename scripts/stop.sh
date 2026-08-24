#!/usr/bin/env bash
# =============================================================
# stop.sh — Gracefully shut down the Docling NLP Demo
# =============================================================
# Usage: ./scripts/stop.sh
# =============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_ROOT/.streamlit_pid"

if [ ! -f "$PID_FILE" ]; then
    echo "ℹ️  No running instance found (PID file missing)."
    echo "   If the app is still running, use: pkill -f 'streamlit run app.py'"
    exit 0
fi

APP_PID=$(cat "$PID_FILE")

if kill -0 "$APP_PID" 2>/dev/null; then
    echo "🛑 Stopping Docling NLP Demo (PID $APP_PID)..."
    # Graceful SIGTERM first
    kill -TERM "$APP_PID"
    sleep 2
    # Force kill if still alive
    if kill -0 "$APP_PID" 2>/dev/null; then
        echo "   Force killing (SIGKILL)..."
        kill -9 "$APP_PID"
    fi
    rm -f "$PID_FILE"
    echo "✅ Docling NLP Demo stopped."
else
    echo "ℹ️  Process $APP_PID is not running. Cleaning up PID file."
    rm -f "$PID_FILE"
fi
