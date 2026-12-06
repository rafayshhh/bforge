# BForge Python API Reference

BForge's core research, fact-checking, and chat engines can be imported and used directly from Python.

---

## 1. Provider Factory

```python
from app.providers.factory import create_provider, resolve_active_provider

# Explicit instantiation
provider = create_provider("gemini", api_key="AIzaSy...", model="gemini-3.8-flash")

# Automatic resolution from .env / environment
active_provider = resolve_active_provider()
```

---

## 2. Deep Topic Research (`ResearchEngine`)

```python
from app.providers.factory import resolve_active_provider
from app.research.engine import ResearchEngine
from app.research.providers.multi_search import MultiSourceSearchProvider

ai = resolve_active_provider()
search = MultiSourceSearchProvider(scope="all")
engine = ResearchEngine(ai_provider=ai, search_provider=search)

run = engine.run_research("Impact of QUIC on mobile latency", depth="Deep")
print(f"Verified sources: {len(run.verified_sources)}")
```

---

## 3. Claim Fact-Checking (`FactCheckService`)

```python
from app.providers.factory import resolve_active_provider
from app.research.fact_check import FactCheckService

service = FactCheckService(ai_provider=resolve_active_provider(), search_scope="all")
report = service.verify_text("HTTP/3 was standardized as RFC 9114 in June 2022.")

for v in report.verdicts:
    print(f"{v.verdict} ({v.confidence:.0%}): {v.claim}")
```

---

## 4. Grounded Research Chat (`ResearchChatService`)

```python
from app.generation.research_chat import ResearchChatService
from app.providers.factory import resolve_active_provider

chat = ResearchChatService(ai_provider=resolve_active_provider(), search_scope="all")
reply, sources = chat.ask("Compare TCP Reno and BBR congestion control.", study_mode="General Research")
print(reply)
```
