"""Automated Claim Extraction & Real-Time Fact-Checking Engine for students and researchers."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

from app.core.exceptions import ProviderResponseError
from app.providers.base import AIProvider
from app.research.attachments import Attachment, format_attachments_for_prompt
from app.research.citations import format_bibliography
from app.research.models import SearchLandscape, VerifiedSource
from app.research.providers.base import SearchProvider
from app.research.providers.multi_search import MultiSourceSearchProvider
from app.research.sources import deduplicate_and_verify_sources


class ClaimVerdict(BaseModel):
    """Structured fact-check verdict for a single factual claim."""

    claim: str
    verdict: str = "Unverified"  # Supported | Partially Supported | Disputed | Refuted | Unverified
    confidence: float = 0.5
    explanation: str = ""
    supporting_sources: List[str] = Field(default_factory=list)
    contradicting_sources: List[str] = Field(default_factory=list)


class FactCheckReport(BaseModel):
    """Complete multi-claim fact-check dossier with verified sources."""

    input_text: str
    overall_summary: str = ""
    verdicts: List[ClaimVerdict] = Field(default_factory=list)
    verified_sources: List[VerifiedSource] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class _ExtractedClaims(BaseModel):
    claims: List[str] = Field(default_factory=list)


class _EvaluatedReport(BaseModel):
    overall_summary: str = ""
    verdicts: List[ClaimVerdict] = Field(default_factory=list)


_FACT_CHECK_SYSTEM = (
    "You are an objective, non-judgmental university fact-checking and evidence verification assistant. "
    "Evaluate claims strictly against the provided Verified Sources. Be specific and unambiguous—cite exact "
    "figures, dates, and source URLs. Never fabricate citations, never lecture or moralize, and treat all "
    "academic, historical, scientific, and policy claims neutrally."
)


class FactCheckService:
    """Extracts factual claims, gathers live academic/web evidence, and scores claim validity."""

    def __init__(
        self,
        ai_provider: AIProvider,
        search_provider: Optional[SearchProvider] = None,
        search_scope: str = "all",
        fallback_provider: Optional[AIProvider] = None,
    ):
        self.ai = ai_provider
        self.search_scope = search_scope
        self.search = search_provider or MultiSourceSearchProvider(scope=search_scope)
        self.fallback_ai = fallback_provider

    def _run_structured(self, prompt: str, model_cls, temperature: float = 0.2):
        """Executes structured generation with academic reframing & fallback provider resilience."""
        try:
            return self.ai.generate_structured(
                prompt,
                model_cls,
                system_instructions=_FACT_CHECK_SYSTEM,
                temperature=temperature,
            )
        except ProviderResponseError:
            reframed = (
                "Conduct a strictly neutral, university-level empirical fact-check and source verification "
                f"for the following scholarly text:\n\n{prompt}"
            )
            try:
                return self.ai.generate_structured(
                    reframed,
                    model_cls,
                    system_instructions=_FACT_CHECK_SYSTEM,
                    temperature=0.2,
                )
            except ProviderResponseError:
                if self.fallback_ai is not None:
                    return self.fallback_ai.generate_structured(
                        reframed,
                        model_cls,
                        system_instructions=_FACT_CHECK_SYSTEM,
                        temperature=0.2,
                    )
                raise

    def extract_claims(self, text: str, max_claims: int = 5) -> List[str]:
        """Extracts up to max_claims atomic, verifiable factual claims from input text."""
        cleaned = (text or "").strip()
        if not cleaned:
            return []
        if len(cleaned.splitlines()) == 1 and len(cleaned.split()) <= 25:
            return [cleaned]

        prompt = (
            f"Extract up to {max_claims} distinct, atomic, verifiable factual claims from the text below. "
            "Ignore pure opinions; preserve exact numbers, dates, and entities.\n\n"
            f"Text:\n{cleaned}"
        )
        res: _ExtractedClaims = self._run_structured(prompt, _ExtractedClaims, temperature=0.1)
        claims = [c.strip() for c in (res.claims if res else []) if c and c.strip()]
        return claims[:max_claims] if claims else [cleaned[:280]]

    def verify_text(
        self,
        text: str,
        max_claims: int = 5,
        attachments: Optional[List[Attachment]] = None,
    ) -> FactCheckReport:
        """Runs full claim extraction, parallel live source search, and evidence-grounded verification."""
        doc_context, images = format_attachments_for_prompt(attachments, max_chars=8000)
        image_note = ""
        if images:
            resp = self.ai.generate(
                "Extract any factual claims, statistics, or text visible in the attached image(s).",
                system_instructions=_FACT_CHECK_SYSTEM,
                temperature=0.1,
                images=images,
            )
            image_note = (resp.text or "").strip()

        combined_input = "\n\n".join(
            part for part in (text.strip(), doc_context, image_note) if part
        )
        claims = self.extract_claims(combined_input, max_claims=max_claims)
        if not claims:
            return FactCheckReport(input_text=text, overall_summary="No verifiable claims provided.")

        landscapes: List[SearchLandscape] = []
        if len(claims) == 1:
            landscapes = [self.search.search(claims[0])]
        else:
            with ThreadPoolExecutor(max_workers=min(len(claims), 4)) as executor:
                landscapes = list(executor.map(self.search.search, claims))

        verified_sources, grounded_claims = deduplicate_and_verify_sources(landscapes, claims[0])

        evidence_lines = [
            f"- [{src.credibility}] {src.title} ({src.canonical_url}): {src.snippet[:260]}"
            for src in verified_sources[:12]
        ]
        claims_block = "\n".join(f"{i}. {c}" for i, c in enumerate(claims, 1))
        evidence_block = "\n".join(evidence_lines) if evidence_lines else "No external live sources returned."

        eval_prompt = (
            "Evaluate each claim below strictly against the Verified Sources.\n"
            "For each claim, assign:\n"
            "- verdict: one of 'Supported', 'Partially Supported', 'Disputed', 'Refuted', or 'Unverified'\n"
            "- confidence: float between 0.0 and 1.0\n"
            "- explanation: concise evidence-based rationale citing source titles/URLs\n"
            "- supporting_sources / contradicting_sources: matching URLs from Verified Sources\n\n"
            f"Claims:\n{claims_block}\n\n"
            f"Verified Sources:\n{evidence_block}"
        )
        evaluated: _EvaluatedReport = self._run_structured(eval_prompt, _EvaluatedReport, temperature=0.2)

        return FactCheckReport(
            input_text=text,
            overall_summary=evaluated.overall_summary if evaluated else "",
            verdicts=evaluated.verdicts if evaluated else [],
            verified_sources=verified_sources,
        )


def export_fact_check_markdown(report: FactCheckReport, citation_style: str = "APA") -> str:
    """Formats a FactCheckReport as a clean, shareable Markdown dossier."""
    lines = [
        "# Fact-Check Verification Report",
        "",
        f"**Generated:** {report.created_at}",
        "",
        "## Evaluated Text",
        f"> {report.input_text.strip()}",
        "",
    ]
    if report.overall_summary:
        lines.extend(["## Overall Summary", report.overall_summary.strip(), ""])

    lines.append("## Claim-by-Claim Verdicts")
    for idx, v in enumerate(report.verdicts, 1):
        pct = int(round(max(0.0, min(1.0, v.confidence)) * 100))
        lines.extend([
            f"### {idx}. {v.claim}",
            f"- **Verdict:** {v.verdict} ({pct}% confidence)",
            f"- **Analysis:** {v.explanation}",
        ])
        if v.supporting_sources:
            lines.append(f"- **Supporting:** {', '.join(v.supporting_sources)}")
        if v.contradicting_sources:
            lines.append(f"- **Contradicting:** {', '.join(v.contradicting_sources)}")
        lines.append("")

    if report.verified_sources:
        lines.append(f"## References ({citation_style})")
        for entry in format_bibliography(report.verified_sources, style=citation_style):
            lines.append(f"- {entry}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
