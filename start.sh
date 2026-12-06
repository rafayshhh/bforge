#!/usr/bin/env bash
# BForge One-Click Setup & Launcher (macOS / Linux)
set -e

PY_BIN="python3"
command -v "$PY_BIN" >/dev/null 2>&1 || { echo "[ERROR] Python 3.11+ is required."; exit 1; }

"$PY_BIN" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" || {
    echo "[ERROR] Python 3.11 or newer is required."
    exit 1
}

if [ ! -d ".venv" ]; then
    echo "[BForge] Creating virtual environment..."
    "$PY_BIN" -m venv .venv
fi

source .venv/bin/activate

if ! python -c "import PySide6, google.genai, pydantic, dotenv, requests, pypdf" >/dev/null 2>&1; then
    echo "[BForge] Installing dependencies..."
    python -m pip install --upgrade pip >/dev/null 2>&1 || true
    pip install -r requirements.txt
fi

mkdir -p data/research data/fact_checks logs
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    cp .env.example .env
fi

echo "[BForge] Launching..."
python -m app.main "$@"
