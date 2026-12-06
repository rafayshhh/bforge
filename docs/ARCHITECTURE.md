# BForge System Architecture

## 1. Architectural Principles

1. **Local-First Privacy:** Research runs (`data/research/`), fact-check reports (`data/fact_checks/`), logs (`logs/`), and `.env` credentials remain strictly on the user's disk.
2. **Real-Time Multi-Source Grounding:** `MultiSourceSearchProvider` queries academic databases (OpenAlex, Semantic Scholar, arXiv, Crossref), historical archives (Internet Archive, Wayback Machine CDX), and live web channels concurrently with a 5-minute TTL cache.
3. **Live Source Verification:** `deduplicate_and_verify_sources()` normalizes URLs, checks live HTTP reachability concurrently via `verify_url_reachable()`, and classifies credibility tiers (`Primary`, `Institutional`, `Archive`, `Industry`, `Secondary`).
4. **Resilient AI Providers:** `AIProvider` abstracts `GeminiProvider` (`google-genai`) and `NvidiaProvider` (NVIDIA NIM) with automatic academic reframing and cross-provider fallback.

---

## 2. High-Level Component Diagram

```text
+-----------------------------------------------------------------------------+
|                               UI LAYER (PySide6)                            |
|                                                                             |
|  MainWindow (Shell, Theme Toggle, Onboarding & Interactive Tutorial)        |
|  +-------------------+  +-------------------+  +-------------------------+  |
|  |  DashboardWidget  |  |  ResearchWidget   |  |    FactCheckWidget      |  |
|  |  (4-Tile Home)    |  | (Deep Topic Runs) |  | (Claim Verification)    |  |
|  +-------------------+  +-------------------+  +-------------------------+  |
|  +-------------------+  +-------------------+                               |
|  |    ChatWidget     |  |  SettingsWidget   |                               |
|  | (Claude-Style UI) |  | (Keys & Models)   |                               |
|  +-------------------+  +-------------------+                               |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                           RESEARCH & CHAT SERVICES                          |
|                                                                             |
|  - ResearchEngine         (Query generation, landscape synthesis, strategy) |
|  - FactCheckService       (Claim extraction, parallel search, verdicts)     |
|  - ResearchChatService    (Grounded study chat, modes, academic reframing)  |
|  - Sources & Citations    (HTTP reachability, credibility, APA/MLA/IEEE/Bib)|
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                              PROVIDER LAYER                                 |
|                                                                             |
|  - GeminiProvider / GeminiSearchProvider (google-genai SDK)                 |
|  - NvidiaProvider (NVIDIA NIM Chat Completions)                             |
|  - GroqSTTProvider / GroqTTSProvider (Whisper STT & Orpheus TTS)            |
|  - MultiSourceSearchProvider (OpenAlex, Semantic Scholar, arXiv, Crossref,  |
|    Internet Archive, Wayback CDX, Wikipedia, DuckDuckGo)                    |
+-----------------------------------------------------------------------------+
```
