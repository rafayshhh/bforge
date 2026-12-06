"""Unit and UI tests for Groq TTS voice synthesis and VoiceBar playback controls."""

import io
import wave
from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderServiceUnavailableError,
)
from app.providers.groq_tts import GroqTTSProvider


def _make_wav_bytes(duration_frames: int = 160) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * duration_frames)
    return buf.getvalue()


def test_groq_tts_missing_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ProviderAuthenticationError):
        GroqTTSProvider(api_key="")


def test_groq_tts_sanitize_markdown():
    md = (
        "# Heading One\n\n"
        "This is **bold** and *italic* with a [link](https://example.com).\n"
        "```python\nprint('hello')\n```\n"
        "Visit https://groq.com for more."
    )
    clean = GroqTTSProvider.sanitize_for_speech(md)
    assert "Heading One" in clean
    assert "bold" in clean
    assert "italic" in clean
    assert "link" in clean
    assert "https://" not in clean
    assert "print('hello')" not in clean
    assert "**" not in clean


def test_groq_tts_chunk_text_splits_cleanly():
    sentence = "This is a clear sentence about BForge voice synthesis. "
    long_text = sentence * 120
    chunks = GroqTTSProvider.chunk_text(long_text, max_chars=500)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)


def test_groq_tts_synthesize_and_concat_wav():
    wav_sample = _make_wav_bytes(100)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = wav_sample

    tts = GroqTTSProvider(api_key="gsk_test_key", model="canopylabs/orpheus-v1-english", voice="troy")
    long_text = ("Sentence one for testing. " * 200).strip()
    with patch("app.providers.groq_tts.requests.post", return_value=mock_resp) as mock_post:
        audio = tts.synthesize(long_text)
        assert mock_post.call_count >= 2
        assert audio.startswith(b"RIFF")
        with wave.open(io.BytesIO(audio), "rb") as w:
            assert w.getnframes() == 100 * mock_post.call_count


def test_groq_tts_http_error_mapping():
    assert isinstance(GroqTTSProvider._map_http_error(401, "bad key"), ProviderAuthenticationError)
    assert isinstance(GroqTTSProvider._map_http_error(429, "rate limit"), ProviderRateLimitError)
    assert isinstance(GroqTTSProvider._map_http_error(503, "down"), ProviderServiceUnavailableError)
    terms_err = GroqTTSProvider._map_http_error(400, '{"error":{"code":"model_terms_required"}}')
    assert "terms acceptance" in str(terms_err).lower()
