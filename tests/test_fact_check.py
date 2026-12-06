"""Unit tests for FactCheckService and 3-tier anti-flagging ResearchChatService fallback."""

from app.core.exceptions import ProviderResponseError
from app.generation.research_chat import ResearchChatService
from app.models.provider import ProviderResponse
from app.providers.base import AIProvider
from app.research.fact_check import (
    ClaimVerdict,
    FactCheckService,
    _EvaluatedReport,
    _ExtractedClaims,
)
from app.research.providers.mock import MockSearchProvider


class _StubFactCheckAI(AIProvider):
    def __init__(self, fail_first: bool = False):
        self.fail_first = fail_first
        self.calls = 0

    def generate(self, prompt, **kwargs):
        return ProviderResponse(text="ok")

    def generate_structured(self, prompt, response_model, **kwargs):
        self.calls += 1
        if self.fail_first and self.calls == 1:
            raise ProviderResponseError("Blocked by upstream safety filter")
        if response_model is _ExtractedClaims:
            return _ExtractedClaims(claims=["Global literacy exceeded 86% in 2020."])
        return _EvaluatedReport(
            overall_summary="Claim is supported by reference data.",
            verdicts=[
                ClaimVerdict(
                    claim="Global literacy exceeded 86% in 2020.",
                    verdict="Supported",
                    confidence=0.9,
                    explanation="Verified against reference sources.",
                )
            ],
        )


def test_fact_check_service_verifies_claims():
    svc = FactCheckService(
        ai_provider=_StubFactCheckAI(),
        search_provider=MockSearchProvider(),
    )
    report = svc.verify_text("Global literacy exceeded 86% in 2020.\nSecond line for extraction.")
    assert len(report.verdicts) == 1
    assert report.verdicts[0].verdict == "Supported"
    assert report.verdicts[0].confidence == 0.9


def test_fact_check_service_reframing_on_safety_error():
    svc = FactCheckService(
        ai_provider=_StubFactCheckAI(fail_first=True),
        search_provider=MockSearchProvider(),
    )
    claims = svc.extract_claims("Line one about conflict.\nLine two with statistics.")
    assert claims == ["Global literacy exceeded 86% in 2020."]


def test_research_chat_fallback_provider_on_double_refusal():
    class _RefusingPrimary(AIProvider):
        def generate(self, prompt, **kwargs):
            return ProviderResponse(text="I cannot assist with this request.")

        def generate_structured(self, prompt, response_model, **kwargs):
            return None

    class _HelpfulFallback(AIProvider):
        def generate(self, prompt, **kwargs):
            return ProviderResponse(text="Objective scholarly overview based on historical archives.")

        def generate_structured(self, prompt, response_model, **kwargs):
            return None

    svc = ResearchChatService(
        ai_provider=_RefusingPrimary(),
        search_scope="offline",
        fallback_provider=_HelpfulFallback(),
    )
    reply, _ = svc.ask("Geopolitical conflict propaganda history", use_live_sources=False)
    assert "Objective scholarly overview" in reply
