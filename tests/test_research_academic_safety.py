"""Tests for sensitive-topic research safety settings, academic citations, and fact-check exports."""

from app.providers.gemini import GeminiProvider
from app.research.citations import format_citation, format_bibliography
from app.research.fact_check import ClaimVerdict, FactCheckReport, export_fact_check_markdown
from app.research.models import SearchLandscape, SearchResult, VerifiedSource
from app.research.sources import deduplicate_and_verify_sources


def test_gemini_safety_settings_default_and_override(monkeypatch):
    monkeypatch.delenv("GEMINI_SAFETY_THRESHOLD", raising=False)
    provider = GeminiProvider(api_key="TEST_KEY")
    cfg = provider._prepare_config(model="gemini-3.8-flash")
    assert cfg.safety_settings is not None
    assert len(cfg.safety_settings) == 5
    assert all(s.threshold.name == "BLOCK_ONLY_HIGH" for s in cfg.safety_settings)

    monkeypatch.setenv("GEMINI_SAFETY_THRESHOLD", "BLOCK_NONE")
    cfg_none = provider._prepare_config(model="gemini-3.8-flash")
    assert all(s.threshold.name == "BLOCK_NONE" for s in cfg_none.safety_settings)


def test_scholarly_domains_rank_above_secondary():
    landscapes = [
        SearchLandscape(
            query="neuropharmacology effects",
            results=[
                SearchResult(
                    title="Random Blog Post",
                    url="https://randomblog.example.com/neuro",
                    domain="randomblog.example.com",
                    snippet="Neuropharmacology effects overview and general commentary.",
                ),
                SearchResult(
                    title="PubMed Study on Receptor Binding",
                    url="https://pubmed.ncbi.nlm.nih.gov/123456/",
                    domain="pubmed.ncbi.nlm.nih.gov",
                    snippet="Clinical neuropharmacology effects reduced latency by 22%.",
                ),
            ],
        )
    ]
    verified, _ = deduplicate_and_verify_sources(landscapes, "neuropharmacology effects")
    assert len(verified) == 2
    assert verified[0].domain == "pubmed.ncbi.nlm.nih.gov"
    assert verified[0].credibility == "Primary"


def test_citation_formatter_styles_and_fact_check_markdown():
    src = VerifiedSource(
        url="https://arxiv.org/abs/2401.00001",
        canonical_url="https://arxiv.org/abs/2401.00001",
        title="Scaling Laws in Practice",
        domain="arxiv.org",
        snippet="Empirical study.",
        published_date="2024-02-10",
    )
    apa = format_citation(src, style="APA")
    mla = format_citation(src, style="MLA")
    ieee = format_citation(src, style="IEEE", index=1)
    assert "arxiv.org. (2024). *Scaling Laws in Practice*." in apa
    assert '"Scaling Laws in Practice." *arxiv.org*, 2024' in mla
    assert '[1] arxiv.org, "Scaling Laws in Practice," 2024.' in ieee

    bib = format_bibliography([src], style="IEEE")
    assert len(bib) == 1

    report = FactCheckReport(
        input_text="Scaling laws hold across compute regimes.",
        overall_summary="Supported by empirical arXiv benchmarks.",
        verdicts=[
            ClaimVerdict(
                claim="Scaling laws hold across compute regimes.",
                verdict="Supported",
                confidence=0.92,
                explanation="Confirmed in arXiv 2401.00001.",
                supporting_sources=["https://arxiv.org/abs/2401.00001"],
            )
        ],
        verified_sources=[src],
    )
    md = export_fact_check_markdown(report, citation_style="IEEE")
    assert "Supported (92% confidence)" in md
    assert "[1] arxiv.org" in md
