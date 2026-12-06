# BForge Development Guide

## 1. Prerequisites

- **Python:** 3.11, 3.12, or 3.13
- **AI Key (at least one):**
  - Google Gemini: [Google AI Studio](https://aistudio.google.com/apikey)
  - NVIDIA NIM (free developer tier): [NVIDIA Build](https://build.nvidia.com/)
- **Optional Voice Key:** [Groq Console](https://console.groq.com/keys)

---

## 2. Quick Setup

Run the one-click launcher (`start.bat` on Windows, `./start.sh` on macOS/Linux), or set up manually:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
cp .env.example .env
```

---

## 3. Running Tests & Linting

```bash
python -m flake8 app tests
python -m pytest -q
```

GUI tests run headlessly via `QT_QPA_PLATFORM=offscreen` (or `get_qapp()` in `tests/test_gui.py`).
