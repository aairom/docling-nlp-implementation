#!/usr/bin/env bash
# =============================================================
# setup.sh — Set up the Python virtual environment and install deps
# =============================================================
# Usage: ./scripts/setup.sh
# =============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "📦 Setting up Docling NLP Demo..."
cd "$PROJECT_ROOT"

# --- Create virtual environment ---
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment in ./venv ..."
    python3 -m venv venv
else
    echo "Virtual environment already exists at ./venv"
fi

# --- Activate ---
# shellcheck disable=SC1091
source venv/bin/activate

# --- Upgrade pip ---
pip install --upgrade pip --quiet

# --- Install dependencies ---
echo "Installing dependencies from requirements.txt ..."
pip install -r requirements.txt

# --- Create .env if missing ---
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✅ Created .env from .env.example — review it before running."
fi

# --- Create output folder ---
mkdir -p output
touch output/.gitkeep

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║        Setup Complete!                                  ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  Start the app:  ./scripts/start.sh                     ║"
echo "║  Run tests:      source venv/bin/activate               ║"
echo "║                  pytest tests/ -v                       ║"
echo "╚══════════════════════════════════════════════════════════╝"
