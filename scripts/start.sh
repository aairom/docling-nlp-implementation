#!/usr/bin/env bash
# =============================================================
# start.sh — Launch the Docling NLP Demo in detached mode
# =============================================================
# Usage:
#   ./scripts/start.sh [PORT]
#
# Arguments:
#   PORT  (optional) Server port. Default: 8501
#         Do NOT use 5000 — reserved for AirDrop on macOS.
# =============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_ROOT/.streamlit_pid"
LOG_FILE="$PROJECT_ROOT/.streamlit.log"

# --- Read port from argument, .env, or use default ---
PORT="${1:-}"
if [ -z "$PORT" ] && [ -f "$PROJECT_ROOT/.env" ]; then
    PORT=$(grep -E '^APP_PORT=' "$PROJECT_ROOT/.env" | cut -d'=' -f2 | tr -d ' ')
fi
PORT="${PORT:-8501}"

# --- Check if already running ---
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "⚠️  Docling NLP Demo is already running (PID $OLD_PID)"
        echo "   URL: http://localhost:$PORT"
        echo "   To stop it: ./scripts/stop.sh"
        exit 0
    else
        rm -f "$PID_FILE"
    fi
fi

# --- Activate virtual environment if present ---
VENV_PATH="$PROJECT_ROOT/venv"
if [ -d "$VENV_PATH" ]; then
    # shellcheck disable=SC1090
    source "$VENV_PATH/bin/activate"
    echo "✅ Virtual environment activated: $VENV_PATH"
else
    echo "⚠️  No virtual environment found at $VENV_PATH"
    echo "   Consider running: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
fi

# --- Create output dir if missing ---
mkdir -p "$PROJECT_ROOT/output"

echo "🚀 Starting Docling NLP Demo..."

# --- Launch Streamlit in detached mode ---
cd "$PROJECT_ROOT"
nohup streamlit run app.py \
    --server.port "$PORT" \
    --server.headless true \
    --server.fileWatcherType none \
    --browser.gatherUsageStats false \
    > "$LOG_FILE" 2>&1 &

APP_PID=$!
echo "$APP_PID" > "$PID_FILE"

# --- Wait a moment and verify startup ---
sleep 3
if kill -0 "$APP_PID" 2>/dev/null; then
    echo ""
    echo "╔══════════════════════════════════════════════════════════╗"
    echo "║         Docling NLP Demo — Running                      ║"
    echo "╠══════════════════════════════════════════════════════════╣"
    echo "║  URL:  http://localhost:$PORT                           ║"
    echo "║  PID:  $APP_PID                                         ║"
    echo "║  Log:  .streamlit.log                                    ║"
    echo "╠══════════════════════════════════════════════════════════╣"
    echo "║  To stop: ./scripts/stop.sh                              ║"
    echo "╚══════════════════════════════════════════════════════════╝"
    echo ""
else
    echo "❌ Failed to start. Check logs: $LOG_FILE"
    cat "$LOG_FILE" | tail -20
    rm -f "$PID_FILE"
    exit 1
fi
