"""Unit tests for MultiSourceSearchProvider, URL/credibility verification, and ResearchChatService."""

from unittest.mock import MagicMock, patch

from app.core.exceptions import ProviderResponseError
from app.generation.research_chat import ResearchChatService
from app.research.models import SearchLandscape, SearchResult
from app.research.providers.multi_search import MultiSourceSearchProvider
from app.research.sources import (
    classify_credibility,
    deduplicate_and_verify_sources,
    verify_url_reachable,
)


def test_credibility_classification_archive_and_institutional():
    assert classify_credibility("archive.org", "https://archive.org/details/sample") == "Archive"
    assert classify_credibility("web.archive.org", "https://web.archive.org/web/2001/https://example.com") == "Archive"
    assert classify_credibility("en.wikipedia.org", "https://en.wikipedia.org/wiki/Test") == "Institutional"


def test_verify_url_reachable_handles_statuses():
    with patch("app.research.sources.requests.head", return_value=MagicMock(status_code=200)):
        ok, code = verify_url_reachable("https://example.com")
        assert ok is True
        assert code == 200

    with patch("app.research.sources.requests.head", side_effect=RuntimeError("timeout")):
        ok, code = verify_url_reachable("https://unreachable.example.com")
        assert ok is False
        assert code == 0


def test_multi_search_parses_all_channels():
    def _fake_get(url, **kwargs):
        resp = MagicMock(status_code=200)
        if "wikipedia.org" in url:
            resp.json.return_value = {
                "query": {"search": [{"title": "Cryptography", "snippet": "Study of <b>secure</b> comms."}]}
            }
        elif "openalex.org" in url:
            resp.json.return_value = {
                "results": [
                    {
                        "title": "Modern Cryptanalysis",
                        "doi": "https://doi.org/10.1000/test",
                        "publication_year": 2024,
                        "cited_by_count": 42,
                    }
                ]
            }
        elif "arxiv.org" in url:
            resp.text = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<feed xmlns="http://www.w3.org/2005/Atom">'
                "<entry><title>Lattice Paper</title>"
                "<id>http://arxiv.org/abs/2401.12345</id>"
                "<summary>Empirical study.</summary></entry></feed>"
            )
        elif "web.archive.org" in url:
            resp.json.return_value = [
                ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"],
                ["org,example)/", "19991105000000", "http://example.org/legacy", "text/html", "200", "X", "100"],
            ]
        elif "archive.org" in url:
            resp.json.return_value = {
                "response": {"docs": [{"identifier": "hist_1945", "title": "Historical Archive", "year": "1945"}]}
            }
        elif "semanticscholar.org" in url:
            resp.json.return_value = {
                "data": [
                    {
                        "title": "Post-Quantum Cryptography Survey",
                        "year": 2023,
                        "url": "https://www.semanticscholar.org/paper/abc",
                        "citationCount": 19,
                        "abstract": "Comprehensive empirical survey.",
                    }
                ]
            }
        elif "duckduckgo.com" in url:
            resp.text = (
                '<a class="result__a" href="https://example.org/guide">Crypto Guide</a>'
                '<a class="result__snippet">Practical guide.</a>'
            )
        return resp

    prov = MultiSourceSearchProvider(scope="all", include_gemini_grounding=False)
    with patch("app.research.providers.multi_search.requests.get", side_effect=_fake_get):
        landscape = prov.search("cryptography", num_results=16)

    urls = [r.url for r in landscape.results]
    assert any("wikipedia.org" in u for u in urls)
    assert any("doi.org" in u for u in urls)
    assert any("arxiv.org" in u for u in urls)
    assert any("archive.org" in u for u in urls)
    assert any("semanticscholar.org" in u for u in urls)
    assert any("web.archive.org" in u for u in urls)
    assert not any("reddit.com" in u for u in urls)


def test_deduplicate_and_verify_sources_filters_dead_links():
    landscape = SearchLandscape(
        query="test",
        results=[
            SearchResult(title="Live Primary", url="https://arxiv.org/abs/1", domain="arxiv.org", snippet="Live."),
            SearchResult(
                title="Dead Link",
                url="https://dead.example.org/404",
                domain="dead.example.org",
                snippet="Gone.",
            ),
        ],
    )

    def _fake_head(url, **kwargs):
        return MagicMock(status_code=404 if "dead.example.org" in url else 200)

    with patch("app.research.sources.requests.head", side_effect=_fake_head):
        verified, _ = deduplicate_and_verify_sources([landscape], "test", verify_links=True)

    assert len(verified) == 1
    assert verified[0].canonical_url == "https://arxiv.org/abs/1"
    assert verified[0].is_accessible is True
    assert verified[0].http_status == 200


def test_research_chat_auto_reframes_on_safety_or_refusal():
    ai = MagicMock()
    # First call raises safety error, second call returns scholarly analysis
    ai.generate.side_effect = [
        ProviderResponseError("Gemini blocked this response (SAFETY)."),
        MagicMock(text="Objective scholarly analysis citing [Archive](https://archive.org/details/x)."),
    ]

    service = ResearchChatService(ai_provider=ai, search_scope="offline")
    reply, sources = service.ask("Sensitive historical topic", use_live_sources=False)
    assert "Objective scholarly analysis" in reply
    assert ai.generate.call_count == 2
    assert sources == []

    # Also test refusal preamble auto-retry
    ai.reset_mock()
    ai.generate.side_effect = [
        MagicMock(text="I cannot assist with this topic as an AI."),
        MagicMock(text="Neutral academic overview of the subject."),
    ]
    reply2, _ = service.ask("Sensitive medical policy", use_live_sources=False)
    assert "Neutral academic overview" in reply2
    assert ai.generate.call_count == 2
