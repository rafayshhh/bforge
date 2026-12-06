"""Groq Text-to-Speech (TTS) provider using Groq's OpenAI-compatible audio/speech endpoint."""

import io
import logging
import os
import re
import time
import wave
from typing import ClassVar, Dict, List, Optional, Tuple

import requests

from app.core.config import get_groq_api_key, get_groq_tts_model, get_groq_tts_voice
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


class GroqTTSProvider:
    """Synthesizes natural spoken audio from text/markdown via Groq TTS API."""

    BASE_URL: ClassVar[str] = "https://api.groq.com/openai/v1"
    DEFAULT_MODEL: ClassVar[str] = "canopylabs/orpheus-v1-english"
    DEFAULT_VOICE: ClassVar[str] = "troy"

    SUPPORTED_MODELS: ClassVar[Tuple[str, ...]] = (
        "canopylabs/orpheus-v1-english",
        "canopylabs/orpheus-arabic-saudi",
    )

    MODEL_VOICES: ClassVar[Dict[str, Tuple[str, ...]]] = {
        "canopylabs/orpheus-v1-english": ("troy", "hannah", "autumn", "diana", "austin", "daniel"),
        "canopylabs/orpheus-arabic-saudi": ("fahad", "sultan", "noura", "lulwa", "aisha"),
    }

    ALL_VOICES: ClassVar[Tuple[str, ...]] = (
        "troy", "hannah", "autumn", "diana", "austin", "daniel",
        "fahad", "sultan", "noura", "lulwa", "aisha",
    )

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        voice: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 60,
    ):
        self.api_key = (api_key if api_key is not None else get_groq_api_key()).strip()
        if not self.api_key:
            raise ProviderAuthenticationError(
                "Groq API key is not configured. Add GROQ_API_KEY in Settings to enable Voice Speaking."
            )
        self.model = (model or get_groq_tts_model() or self.DEFAULT_MODEL).strip()
        self.voice = (voice or get_groq_tts_voice() or self.DEFAULT_VOICE).strip()
        self.base_url = (base_url or os.getenv("GROQ_BASE_URL") or self.BASE_URL).rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def sanitize_for_speech(text: str) -> str:
        """Converts Markdown/HTML prose into clean, natural-sounding text for TTS."""
        if not text:
            return ""
        cleaned = text
        # Replace fenced code blocks with a brief spoken cue
        cleaned = re.sub(r"```[\s\S]*?```", " Code snippet omitted. ", cleaned)
        # Replace inline code ticks with the inner text
        cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
        # Convert markdown links [label](url) -> label
        cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
        # Remove raw URLs
        cleaned = re.sub(r"https?://\S+", "", cleaned)
        # Strip HTML tags if any
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        # Strip markdown heading markers, blockquotes, list bullets, bold/italic
        cleaned = re.sub(r"^\s{0,3}#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"^\s*>\s?", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"^\s*[-*+]\s+", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"(\*\*|__|\*|_)", "", cleaned)
        # Collapse excessive newlines/spaces
        cleaned = re.sub(r"\n{2,}", ". ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned.strip()

    @staticmethod
    def chunk_text(text: str, max_chars: int = 3600) -> List[str]:
        """Splits long text along sentence boundaries so each TTS request stays within limits."""
        clean = text.strip()
        if not clean:
            return []
        if len(clean) <= max_chars:
            return [clean]

        sentences = re.split(r"(?<=[.!?])\s+", clean)
        chunks: List[str] = []
        current = ""
        for sent in sentences:
            if len(sent) > max_chars:
                # Hard split oversized single sentence
                if current:
                    chunks.append(current.strip())
                    current = ""
                for i in range(0, len(sent), max_chars):
                    chunks.append(sent[i:i + max_chars].strip())
                continue
            if len(current) + len(sent) + 1 <= max_chars:
                current = f"{current} {sent}".strip() if current else sent
            else:
                if current:
                    chunks.append(current.strip())
                current = sent
        if current:
            chunks.append(current.strip())
        return chunks

    @staticmethod
    def _map_http_error(status_code: int, body_text: str) -> ProviderError:
        if status_code in (401, 403):
            return ProviderAuthenticationError("Groq authentication failed. Please verify your GROQ_API_KEY.")
        if status_code == 429:
            return ProviderRateLimitError("Groq TTS rate limit reached. Please wait a moment and try again.")
        if status_code in (500, 502, 503, 504):
            return ProviderServiceUnavailableError(
                f"Groq TTS service temporarily unavailable (HTTP {status_code})."
            )
        if status_code == 400 and "model_terms_required" in body_text:
            return ProviderResponseError(
                "Groq Orpheus TTS requires one-time terms acceptance at "
                "https://console.groq.com/playground?model=canopylabs%2Forpheus-v1-english "
                "(Whisper Voice Dictation already works)."
            )
        return ProviderResponseError(f"Groq TTS error (HTTP {status_code}): {body_text[:300]}")

    def _synthesize_chunk(
        self,
        chunk: str,
        model: str,
        voice: str,
        response_format: str = "wav",
    ) -> bytes:
        url = f"{self.base_url}/audio/speech"
        payload = {
            "model": model,
            "input": chunk,
            "voice": voice,
            "response_format": response_format,
        }
        max_attempts = 3
        delay = 1.5
        for attempt in range(1, max_attempts + 1):
            try:
                post_fn = self._session.post if requests.post is _REAL_REQUESTS_POST else requests.post
                resp = post_fn(
                    url,
                    headers=self._headers(),
                    json=payload,
                    timeout=self.timeout,
                )
                if resp.status_code == 200:
                    return resp.content
                err = self._map_http_error(resp.status_code, resp.text)
                transient = (ProviderRateLimitError, ProviderServiceUnavailableError)
                if isinstance(err, transient) and attempt < max_attempts:
                    time.sleep(delay)
                    delay = min(delay * 2, 6.0)
                    continue
                raise err
            except requests.Timeout as e:
                if attempt < max_attempts:
                    time.sleep(delay)
                    delay = min(delay * 2, 6.0)
                    continue
                raise ProviderTimeoutError(f"Groq TTS request timed out: {e}")
            except requests.RequestException as e:
                raise ProviderError(f"Groq TTS network error: {e}")
        raise ProviderError("Groq TTS synthesis failed.")

    @staticmethod
    def _concat_wav_chunks(wav_chunks: List[bytes]) -> bytes:
        if len(wav_chunks) == 1:
            return wav_chunks[0]
        out_buf = io.BytesIO()
        params = None
        frames_list: List[bytes] = []
        for chunk_bytes in wav_chunks:
            with wave.open(io.BytesIO(chunk_bytes), "rb") as w_in:
                if params is None:
                    params = w_in.getparams()
                frames_list.append(w_in.readframes(w_in.getnframes()))
        if params is None:
            return b""
        with wave.open(out_buf, "wb") as w_out:
            w_out.setparams(params)
            for fr in frames_list:
                w_out.writeframes(fr)
        return out_buf.getvalue()

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        model: Optional[str] = None,
        response_format: str = "wav",
        clean_markdown: bool = True,
    ) -> bytes:
        """Synthesizes speech bytes for the given text or markdown."""
        prepared = self.sanitize_for_speech(text) if clean_markdown else (text or "").strip()
        if not prepared:
            raise ProviderResponseError("Nothing to speak — the provided text is empty.")

        target_model = (model or self.model or self.DEFAULT_MODEL).strip()
        target_voice = (voice or self.voice or self.DEFAULT_VOICE).strip()
        chunks = self.chunk_text(prepared)
        audio_parts = [
            self._synthesize_chunk(c, model=target_model, voice=target_voice, response_format=response_format)
            for c in chunks
        ]
        if response_format.lower() == "wav" and len(audio_parts) > 1:
            return self._concat_wav_chunks(audio_parts)
        return b"".join(audio_parts)

    @classmethod
    def diagnose_connection(
        cls,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        voice: Optional[str] = None,
    ) -> Tuple[bool, str, Dict[str, object]]:
        """Verifies Groq Voice connectivity (Whisper STT key check + Orpheus TTS synthesis)."""
        try:
            tts = cls(api_key=api_key, model=model, voice=voice, timeout=30)
            audio = tts.synthesize("BForge voice ready.", clean_markdown=False)
            return (
                True,
                f"Groq Voice (STT + TTS) connected ({tts.model}, voice '{tts.voice}', {len(audio):,} bytes).",
                {"status": "SUCCESS", "bytes": len(audio), "model": tts.model, "voice": tts.voice},
            )
        except ProviderResponseError as e:
            if "terms acceptance" in str(e).lower():
                key = (api_key if api_key is not None else get_groq_api_key()).strip()
                try:
                    r = requests.get(
                        f"{cls.BASE_URL}/models",
                        headers={"Authorization": f"Bearer {key}"},
                        timeout=10,
                    )
                    if r.status_code == 200:
                        return (
                            True,
                            "Groq Key Valid (Whisper Voice Input ready). "
                            "Accept Orpheus TTS terms once in Groq Console for Read Aloud.",
                            {"status": "PARTIAL_TERMS_REQUIRED"},
                        )
                except Exception:
                    pass
            return (False, str(e), {"status": "ERROR", "error": str(e)})
        except Exception as e:
            return (False, str(e), {"status": "ERROR", "error": str(e)})
