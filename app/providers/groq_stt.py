"""Groq Speech-to-Text (STT) provider using Groq's OpenAI-compatible audio/transcriptions endpoint."""

import logging
import os
import time
from typing import ClassVar, Dict, Optional, Tuple

import requests

from app.core.config import get_groq_api_key, get_groq_stt_model
from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderServiceUnavailableError,
    ProviderTimeoutError,
)

logger = logging.getLogger(__name__)
_REAL_REQUESTS_POST = requests.post


class GroqSTTProvider:
    """Transcribes spoken microphone audio into clean prompt text via Groq Whisper API."""

    BASE_URL: ClassVar[str] = "https://api.groq.com/openai/v1"
    DEFAULT_MODEL: ClassVar[str] = "whisper-large-v3-turbo"
    SUPPORTED_MODELS: ClassVar[Tuple[str, ...]] = (
        "whisper-large-v3-turbo",
        "whisper-large-v3",
    )

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 60,
    ):
        self.api_key = (api_key if api_key is not None else get_groq_api_key()).strip()
        if not self.api_key:
            raise ProviderAuthenticationError(
                "Groq API key is not configured. Add GROQ_API_KEY in Settings to enable Voice Input."
            )
        self.model = (model or get_groq_stt_model() or self.DEFAULT_MODEL).strip()
        self.base_url = (base_url or os.getenv("GROQ_BASE_URL") or self.BASE_URL).rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    @staticmethod
    def _map_http_error(status_code: int, body_text: str) -> ProviderError:
        if status_code in (401, 403):
            return ProviderAuthenticationError("Groq authentication failed. Please verify your GROQ_API_KEY.")
        if status_code == 429:
            return ProviderRateLimitError("Groq STT rate limit reached. Please wait a moment and try again.")
        if status_code in (500, 502, 503, 504):
            return ProviderServiceUnavailableError(
                f"Groq STT service temporarily unavailable (HTTP {status_code})."
            )
        return ProviderResponseError(f"Groq STT error (HTTP {status_code}): {body_text[:300]}")

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str = "prompt.wav",
        model: Optional[str] = None,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> str:
        """Transcribes audio bytes (WAV/MP3/M4A/WEBM) into text."""
        if not audio_bytes:
            raise ProviderResponseError("Recorded audio is empty.")

        target_model = (model or self.model or self.DEFAULT_MODEL).strip()
        url = f"{self.base_url}/audio/transcriptions"

        data: Dict[str, str] = {
            "model": target_model,
            "response_format": "json",
        }
        if language:
            data["language"] = language.strip()
        if prompt:
            data["prompt"] = prompt.strip()

        max_attempts = 2
        delay = 1.5
        for attempt in range(1, max_attempts + 1):
            try:
                files = {"file": (filename, audio_bytes, "audio/wav")}
                post_fn = self._session.post if requests.post is _REAL_REQUESTS_POST else requests.post
                resp = post_fn(
                    url,
                    headers=self._headers(),
                    data=data,
                    files=files,
                    timeout=self.timeout,
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    text = (payload.get("text") or "").strip()
                    if not text:
                        raise ProviderResponseError("Groq STT returned an empty transcription.")
                    return text

                mapped = self._map_http_error(resp.status_code, resp.text)
                transient = (ProviderRateLimitError, ProviderServiceUnavailableError)
                if isinstance(mapped, transient) and attempt < max_attempts:
                    time.sleep(delay)
                    continue
                raise mapped
            except requests.Timeout as e:
                if attempt < max_attempts:
                    time.sleep(delay)
                    continue
                raise ProviderTimeoutError(f"Groq STT request timed out: {e}")
            except requests.RequestException as e:
                raise ProviderError(f"Groq STT network error: {e}")

        raise ProviderError("Groq STT transcription failed.")
