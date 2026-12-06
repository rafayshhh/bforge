"""Tests for Groq Voice STT, Dark/Light logo theme toggle, in-chat model switching, BibTeX & academic safety."""

from unittest.mock import MagicMock, patch
import pytest
from PySide6.QtWidgets import QApplication

from app.core.exceptions import ProviderAuthenticationError, ProviderResponseError
from app.generation.research_chat import ResearchChatService, STUDY_MODES
from app.models.provider import ProviderResponse
from app.providers.base import AIProvider
from app.providers.groq_stt import GroqSTTProvider
from app.research.citations import format_citation
from app.research.engine import QueryList, ResearchEngine
from app.research.models import ContentStrategy, VerifiedSource
from app.research.providers.mock import MockSearchProvider
from app.research.providers.multi_search import MultiSourceSearchProvider
from app.ui.chat import ChatWidget
from app.ui.components.voice_input import build_wav_bytes
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme, get_current_theme, get_palette, get_preview_html_styles


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


def test_build_wav_bytes_header():
    pcm = b"\x00\x01" * 100
    wav = build_wav_bytes(pcm, sample_rate=16000, channels=1, bits_per_sample=16)
    assert wav.startswith(b"RIFF")
    assert b"WAVEfmt " in wav
    assert wav.endswith(pcm)


def test_groq_stt_requires_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ProviderAuthenticationError):
        GroqSTTProvider(api_key="")


def test_groq_stt_transcribe_success():
    prov = GroqSTTProvider(api_key="gsk_test_123", model="whisper-large-v3-turbo")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"text": "Explain quantum error correction."}

    with patch("app.providers.groq_stt.requests.post", return_value=mock_resp) as post_mock:
        text = prov.transcribe_audio(b"RIFF....WAVE", filename="prompt.wav")
        assert text == "Explain quantum error correction."
        assert post_mock.called


def test_groq_stt_empty_audio_raises():
    prov = GroqSTTProvider(api_key="gsk_test_123")
    with pytest.raises(ProviderResponseError):
        prov.transcribe_audio(b"")


def test_theme_dark_and_light_palettes(qapp):
    apply_theme(qapp, mode="light")
    assert get_current_theme() == "light"
    light_p = get_palette()
    assert light_p["BG_APP"] == "#F6F2FF"
    assert light_p["ACCENT"] == "#6828F8"
    assert "#FFFFFF" in get_preview_html_styles(mode="light")

    apply_theme(qapp, mode="dark")
    assert get_current_theme() == "dark"
    dark_p = get_palette()
    assert dark_p["BG_APP"] == "#080010"
    assert dark_p["ACCENT"] == "#6828F8"


def test_bibtex_citation_formatting():
    src = VerifiedSource(
        url="https://arxiv.org/abs/2501.00001",
        canonical_url="https://arxiv.org/abs/2501.00001",
        title="Scaling Laws in Academic Retrieval",
        domain="arxiv.org",
        snippet="Empirical study.",
        published_date="2025-01-10",
    )
    bib = format_citation(src, style="BibTeX", index=1)
    assert bib.startswith("@misc{arxiv2025_1,")
    assert "Scaling Laws in Academic Retrieval" in bib
    assert "https://arxiv.org/abs/2501.00001" in bib


def test_crossref_search_channel():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {
            "items": [
                {
                    "title": ["Neural Retrieval Benchmarks"],
                    "DOI": "10.1000/xyz123",
                    "author": [{"family": "Smith"}],
                    "published-print": {"date-parts": [[2025]]},
                    "abstract": "<jats:p>Benchmarking dense retrieval.</jats:p>",
                }
            ]
        }
    }
    prov = MultiSourceSearchProvider(scope="academic")
    with patch("app.research.providers.multi_search.requests.get", return_value=mock_resp):
        results = prov._search_crossref("neural retrieval")
    assert len(results) == 1
    assert results[0].url == "https://doi.org/10.1000/xyz123"
    assert "Smith (2025)" in results[0].snippet


def test_research_chat_study_modes_and_academic_framing():
    assert "Literature Review" in STUDY_MODES
    framed = ResearchChatService.frame_academic_query(
        "Cyberattack attribution in geopolitical conflict",
        study_mode="Literature Review",
    )
    assert "Academic Research Context" in framed
    assert "Literature Review" in framed


def test_research_engine_reframing_on_safety_error():
    class FlakySafetyAI(AIProvider):
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, **kwargs):
            return ProviderResponse(text="ok")

        def generate_structured(self, prompt, response_model, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise ProviderResponseError("Blocked by safety filter")
            if response_model is QueryList:
                return QueryList(queries=["historical policy analysis"])
            return ContentStrategy(
                primary_intent="Informational",
                audience="University Researchers",
                primary_topic="Policy Analysis",
                recommended_angle="Objective scholarly synthesis",
            )

    engine = ResearchEngine(ai_provider=FlakySafetyAI(), search_provider=MockSearchProvider())
    queries = engine.generate_queries("sensitive political conflict")
    assert queries == ["historical policy analysis"]


def test_chat_widget_provider_and_model_switching(qapp, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test_key")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi_test_key")
    widget = ChatWidget()

    idx_nvidia = widget.provider_combo.findData("nvidia")
    assert idx_nvidia >= 0
    widget.provider_combo.setCurrentIndex(idx_nvidia)
    models = [widget.model_combo.itemData(i) for i in range(widget.model_combo.count())]
    assert "nvidia/nemotron-3.5-lightning-30b-a3b" in models

    idx_gemini = widget.provider_combo.findData("gemini")
    assert idx_gemini >= 0
    widget.provider_combo.setCurrentIndex(idx_gemini)
    g_models = [widget.model_combo.itemData(i) for i in range(widget.model_combo.count())]
    assert "gemini-3.8-flash" in g_models
    widget.cleanup_threads()


def test_main_window_theme_toggle(qapp, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_theme(qapp, mode="dark")
    win = MainWindow()
    assert get_current_theme() == "dark"
    win.toggle_theme()
    assert get_current_theme() == "light"
    win.toggle_theme()
    assert get_current_theme() == "dark"
    win.close()


def test_multi_search_ttl_cache():
    MultiSourceSearchProvider.clear_cache()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {
            "items": [
                {
                    "title": ["Cached Paper"],
                    "DOI": "10.1000/cache1",
                    "author": [{"family": "Doe"}],
                    "published-print": {"date-parts": [[2026]]},
                }
            ]
        }
    }
    prov = MultiSourceSearchProvider(scope="academic")
    with patch("app.research.providers.multi_search.requests.get", return_value=mock_resp) as get_mock:
        first = prov.search("cached query", num_results=5)
        calls_after_first = get_mock.call_count
        second = prov.search("cached query", num_results=5)
        assert get_mock.call_count == calls_after_first
    assert len(first.results) == len(second.results)
    MultiSourceSearchProvider.clear_cache()


def test_settings_theme_sync_with_main_window(qapp, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_theme(qapp, mode="dark")
    win = MainWindow()
    idx_light = win.settings_view.theme_combo.findData("light")
    assert idx_light >= 0
    win.settings_view.theme_combo.setCurrentIndex(idx_light)
    assert get_current_theme() == "light"
    assert win.btn_theme_toggle.text() == "Dark"
    win.close()
