# BForge

**A local-first desktop studio for university students & researchers: deep academic/archive search, live claim fact-checking, Groq Voice (STT & TTS), and a Claude/ChatGPT-style AI study chat.**

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/GUI-PySide6%20%2F%20Qt6-41CD52?logo=qt&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini%20%26%20NVIDIA%20NIM-4285F4?logo=google&logoColor=white)
![Voice](https://img.shields.io/badge/Voice-Groq%20Whisper%20%26%20Orpheus-F55036)
![License](https://img.shields.io/badge/License-MIT-blue.svg)

---

## Key Features

- **One-Click Launch (`start.bat` / `start.sh`):** Automatically creates `.venv`, installs dependencies, initializes `.env` and local folders, and launches BForge.
- **First-Launch Onboarding Wizard:** Guided 3-step setup on first run to pick Dark/Light theme and configure your Gemini, NVIDIA NIM, or Groq API keys.
- **Claude / ChatGPT-Style AI Chat:**
  - Centered Markdown conversation stream with starter prompt chips and clickable inline citations.
  - Unified multi-line composer (`Enter` sends, `Shift+Enter` inserts a new line) with PDF, DOCX, and image attachments.
  - Live provider/model switching (Google Gemini & NVIDIA NIM), Study Modes (*General Research*, *Literature Review*, *Thesis & Argumentation*, *Methodology*, *Exam Breakdown*), and automatic scholarly framing.
- **Deep Multi-Source & Archive Search:** Concurrently queries **OpenAlex**, **Semantic Scholar**, **arXiv**, **Crossref (DOIs)**, **Internet Archive**, **Wayback Machine CDX**, **Wikipedia**, **DuckDuckGo** (with live page excerpt extraction), and **Gemini Search Grounding**.
- **Verified Sources:** Every source URL is checked via concurrent HTTP reachability verification (`verify_url_reachable`), ranked by credibility tier (`Primary`, `Institutional`, `Archive`, `Industry`, `Secondary`), and exportable in **APA, MLA, IEEE, or BibTeX**.
- **Fact-Check & Evidence Studio:** Extracts atomic claims from text or attachments, verifies them against live sources, assigns clear verdicts (*Supported*, *Partially Supported*, *Disputed*, *Refuted*, *Unverified*), and exports Markdown/JSON dossiers.
- **Groq Voice (STT & TTS):** Dictate queries via Whisper (`whisper-large-v3-turbo`) and listen to answers via Orpheus TTS.
- **100% Local-First:** All research runs (`data/research/`), fact-check reports (`data/fact_checks/`), logs (`logs/`), and `.env` API keys stay on your machine.

---

## Quick Start (One Click)

### Windows
Double-click **`start.bat`** (or run `.\start.bat` in PowerShell).

### macOS / Linux
```bash
chmod +x start.sh
./start.sh
```

On first launch, BForge opens the **Onboarding Wizard** so you can paste your API key(s) and choose your theme.

### Manual Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.main
```

---

## Configuration (`.env`)

| Variable | Description | Default |
|---|---|---|
| `AI_PROVIDER` | Active provider (`gemini` or `nvidia`) | `gemini` |
| `GEMINI_API_KEY` | Google AI Studio key (`AIza...`) | — |
| `GEMINI_MODEL` | Active Gemini model | `gemini-3.8-flash` |
| `GEMINI_THINKING_LEVEL` | Reasoning budget (`low`, `medium`, `high`) | `medium` |
| `NVIDIA_API_KEY` | NVIDIA NIM free developer key (`nvapi-...`) | — |
| `NVIDIA_MODEL` | Active NVIDIA NIM model | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| `GROQ_API_KEY` | Groq key for Voice STT/TTS (`gsk_...`) | — |
| `APP_THEME` | UI theme (`dark` or `light`) | `dark` |

---

## Project Structure

```text
app/
├── core/               # Config (.env), constants, exceptions, logging
├── generation/         # ResearchChatService (grounded chat & academic framing)
├── providers/          # GeminiProvider, NvidiaProvider, GroqSTT, GroqTTS, Factory
├── research/           # ResearchEngine, FactCheckService, URL verification, citations
│   └── providers/      # MultiSourceSearchProvider, GeminiSearchProvider, MockSearchProvider
└── ui/                 # PySide6 MainWindow, Dashboard, Research, FactCheck, Chat, Settings
    └── components/     # Animations, OnboardingDialog, TutorialDialog, Voice & Model widgets
tests/                  # Pytest unit & offscreen GUI tests
docs/                   # Architecture, API, Development & Deployment guides
```

---

## Running Tests & Linting

```bash
# Windows
test.bat

# Cross-platform
python -m flake8 app tests
python -m pytest -q
```

---

## License

MIT License — see [LICENSE](LICENSE). Developed by **Muhammad Abdul Rafay**.
