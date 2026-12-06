"""Research orchestration engine synthesizing queries, landscapes, and grounded strategies."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from app.core.exceptions import ProviderResponseError
from app.providers.base import AIProvider
from app.research.attachments import Attachment, format_attachments_for_prompt
from app.research.providers.base import SearchProvider
from app.research.models import ResearchRun, SearchLandscape, ContentStrategy
from app.research.sources import deduplicate_and_verify_sources


class QueryList(BaseModel):
    """Pydantic model for structured list of search queries."""
    queries: List[str] = Field(default_factory=list)


class ResearchEngine:
    """Coordinates search intelligence, source verification, claim grounding, and strategy drafting."""

    def __init__(self, ai_provider: AIProvider, search_provider: SearchProvider):
        self.ai = ai_provider
        self.search = search_provider

    @staticmethod
    def _reframe_topic(topic: str) -> str:
        """Reframes sensitive topics into neutral university-level scholarly terminology."""
        return (
            "Objective academic literature review, historical context, and empirical policy analysis of: "
            f"{topic.strip()}"
        )

    def generate_queries(self, topic: str, count: int = 3) -> List[str]:
        """Generates targeted search queries to explore a topic."""
        prompt = (
            f"Generate a list of {count} strategic search queries to research the topic: '{topic}'.\n"
            "Include intent-based, peer-reviewed academic, and empirical comparison variations."
        )
        try:
            res: QueryList = self.ai.generate_structured(
                prompt, QueryList, temperature=0.2, thinking_level="low"
            )
            return res.queries if res and res.queries else [topic]
        except ProviderResponseError:
            reframed = self._reframe_topic(topic)
            res = self.ai.generate_structured(
                f"Generate {count} neutral scholarly search queries for: '{reframed}'.",
                QueryList,
                temperature=0.2,
                thinking_level="low",
            )
            return res.queries if res and res.queries else [topic]

    def run_research(
        self,
        topic: str,
        depth: str = "Standard",
        metadata: Optional[Dict[str, Any]] = None,
        attachments: Optional[List[Attachment]] = None,
    ) -> ResearchRun:
        """Executes full research cycle: query generation, parallel landscape fetching,
        source verification, and strategy synthesis."""
        meta = metadata or {}
        meta["depth"] = depth

        doc_context, images = format_attachments_for_prompt(attachments, max_chars=8000)
        if images:
            img_resp = self.ai.generate(
                f"Summarize key facts, data, or themes in the attached image(s) related to: {topic}",
                temperature=0.2,
                images=images,
            )
            if img_resp.text:
                doc_context = f"{doc_context}\n\n[Image Analysis]\n{img_resp.text.strip()}".strip()

        queries = self.generate_queries(topic)
        landscapes: List[SearchLandscape] = []
        if len(queries) <= 1:
            for q in queries:
                landscapes.append(self.search.search(q))
        else:
            max_workers = min(len(queries), 4)
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                landscapes = list(executor.map(self.search.search, queries))

        # Deduplicate, verify URLs, classify credibility, and extract claims
        verified_sources, grounded_claims = deduplicate_and_verify_sources(landscapes, topic)

        # Baseline summary retaining format expectations for backwards compatibility
        landscape_summary = "\n".join([
            f"Query: {landscape.query}\nTop Results: {', '.join([r.title for r in landscape.results[:3]])}"
            for landscape in landscapes
        ])

        # Enriched verified evidence sources
        sources_summary = "\n".join([
            f"- [{src.credibility}] {src.title} ({src.canonical_url}): {src.snippet[:200]}"
            for src in verified_sources[:6]
        ])

        claims_summary = "\n".join([
            f"* {c.claim} (Source: {c.source_title})"
            for c in grounded_claims[:8]
        ])

        doc_block = f"\n\nAttached Reference Documents:\n{doc_context}" if doc_context else ""
        full_evidence_summary = (
            f"{landscape_summary}\n\n"
            f"Verified Evidence Sources:\n{sources_summary or 'No external sources'}\n\n"
            f"Extracted Grounded Claims:\n{claims_summary or 'None'}"
            f"{doc_block}"
        )

        strategy_prompt = (
            f"Based on the following verified search landscape for topic '{topic}', "
            f"produce a concrete, unambiguous, evidence-grounded ContentStrategy with specific dates, metrics, "
            f"and named sources:\n\n{full_evidence_summary}"
        )

        try:
            strategy: ContentStrategy = self.ai.generate_structured(strategy_prompt, ContentStrategy)
        except ProviderResponseError:
            reframed_prompt = (
                f"Conduct a strictly neutral, university-level scholarly synthesis and produce a ContentStrategy "
                f"for '{self._reframe_topic(topic)}' using this verified evidence:\n\n{full_evidence_summary}"
            )
            strategy = self.ai.generate_structured(reframed_prompt, ContentStrategy)

        return ResearchRun(
            topic=topic,
            queries=queries,
            search_landscape=landscapes,
            verified_sources=verified_sources,
            grounded_claims=grounded_claims,
            strategy=strategy,
            created_at=datetime.now().isoformat(),
            metadata=meta
        )
