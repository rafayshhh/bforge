@echo off
setlocal

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.11+ is required. Install from https://www.python.org/ and add to PATH.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo [ERROR] Python 3.11 or newer is required.
    pause
    exit /b 1
)

if not exist .venv (
    echo [BForge] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

python -c "import PySide6, google.genai, pydantic, dotenv, requests, pypdf" >nul 2>&1
if errorlevel 1 (
    echo [BForge] Installing dependencies...
    python -m pip install --upgrade pip >nul 2>&1
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install requirements.
        pause
        exit /b 1
    )
)

if not exist data\research mkdir data\research
if not exist data\fact_checks mkdir data\fact_checks
if not exist logs mkdir logs
if not exist .env (
    if exist .env.example copy .env.example .env >nul
)

echo [BForge] Launching...
python -m app.main %*
if errorlevel 1 (
    echo [ERROR] BForge exited with an error. Check logs\bforge.log for details.
    pause
)
