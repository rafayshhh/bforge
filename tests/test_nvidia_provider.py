"""Unit tests for NVIDIA NIM AI provider with mocked requests."""

from unittest.mock import MagicMock, patch
import pytest
import requests
from pydantic import BaseModel

from app.providers.nvidia import NvidiaProvider
from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderServiceUnavailableError,
    ProviderTimeoutError,
)


class SampleOutline(BaseModel):
    title: str
    sections: int


def test_nvidia_missing_key(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ProviderAuthenticationError, match="NVIDIA API key is not configured"):
        NvidiaProvider(api_key=None)


def test_nvidia_generate_strips_think_and_extracts_usage():
    prov = NvidiaProvider(api_key="nvapi-test-key", default_model="deepseek-ai/deepseek-r1")
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {
        "choices": [
            {"message": {"content": "<think>internal reasoning</think>\nFinal clean prose."}}
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
    }

    with patch("app.providers.nvidia.requests.post", return_value=mock_resp):
        res = prov.generate("Write a paragraph.")
        assert res.text == "Final clean prose."
        assert res.provider == "nvidia"
        assert res.usage is not None
        assert res.usage.total_tokens == 20


def test_nvidia_generate_structured_parses_json_and_fences():
    prov = NvidiaProvider(api_key="nvapi-test-key")
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": '```json\n{"title": "NIM Guide", "sections": 4}\n```'}}],
        "usage": {},
    }

    with patch("app.providers.nvidia.requests.post", return_value=mock_resp):
        out = prov.generate_structured("Outline please", SampleOutline)
        assert isinstance(out, SampleOutline)
        assert out.title == "NIM Guide"
        assert out.sections == 4


def test_nvidia_error_mapping():
    prov = NvidiaProvider(api_key="nvapi-test-key")

    with patch("app.providers.nvidia.requests.post", return_value=MagicMock(status_code=401, text="Unauthorized")):
        with pytest.raises(ProviderAuthenticationError):
            prov.generate("Hi")

    with patch("app.providers.nvidia.time.sleep"):
        with patch("app.providers.nvidia.requests.post", return_value=MagicMock(status_code=429, text="Rate limit")):
            with pytest.raises(ProviderRateLimitError):
                prov.generate("Hi")

        with patch("app.providers.nvidia.requests.post", return_value=MagicMock(status_code=503, text="Down")):
            with pytest.raises(ProviderServiceUnavailableError):
                prov.generate("Hi")

        with patch("app.providers.nvidia.requests.post", side_effect=requests.Timeout("timed out")):
            with pytest.raises(ProviderTimeoutError):
                prov.generate("Hi")


def test_nvidia_list_models_and_diagnose():
    list_resp = MagicMock(status_code=200)
    list_resp.json.return_value = {
        "data": [
            {"id": "nvidia/nemotron-3.5-lightning-30b-a3b"},
            {"id": "nvidia/nemotron-3.5-super-vl-120b-a12b"},
            {"id": "nvidia/nv-embedqa-e5-v5"},
            {"id": "nvidia/nv-rerankqa-mistral-4b-v3"},
            {"id": "nvidia/nvclip"},
        ]
    }
    with patch("app.providers.nvidia.requests.get", return_value=list_resp):
        models = NvidiaProvider.list_available_models(api_key="nvapi-test-key")
        assert "nvidia/nemotron-3.5-lightning-30b-a3b" in models
        assert "nvidia/nv-embedqa-e5-v5" not in models
        assert "nvidia/nv-rerankqa-mistral-4b-v3" not in models
        assert "nvidia/nvclip" not in models

    # Verify HTTP 410 EOL fallback to DEFAULT_MODEL
    prov = NvidiaProvider(api_key="nvapi-test-key", default_model="meta/llama-3.3-70b-instruct")
    gone_resp = MagicMock(status_code=410, text="Gone")
    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {"choices": [{"message": {"content": "Recovered"}}], "usage": {}}
    with patch("app.providers.nvidia.requests.post", side_effect=[gone_resp, ok_resp]) as post_mock:
        res = prov.generate("Hi")
        assert res.text == "Recovered"
        assert post_mock.call_count == 2

    ping_resp = MagicMock(status_code=200)
    ping_resp.json.return_value = {"choices": [{"message": {"content": "Pong"}}], "usage": {}}
    with patch("app.providers.nvidia.requests.post", return_value=ping_resp):
        ok, msg, meta = NvidiaProvider.diagnose_connection(api_key="nvapi-test-key")
        assert ok is True
        assert meta["status"] == "SUCCESS"
        assert "NVIDIA NIM" in msg
