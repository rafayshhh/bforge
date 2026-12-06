"""NVIDIA NIM AI Provider implementing OpenAI-compatible REST API via requests."""

import base64
import json
import logging
import os
import re
import time
from typing import Any, ClassVar, List, Optional, Tuple, Type

import requests
from pydantic import BaseModel

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderServiceUnavailableError,
    ProviderTimeoutError,
)
from app.models.provider import ProviderResponse, ProviderUsage
from app.providers.base import AIProvider

logger = logging.getLogger(__name__)
_REAL_REQUESTS_POST = requests.post


class NvidiaProvider(AIProvider):
    """Integrates with NVIDIA NIM API (https://integrate.api.nvidia.com/v1)."""

    BASE_URL: ClassVar[str] = "https://integrate.api.nvidia.com/v1"
    DEFAULT_MODEL: ClassVar[str] = "nvidia/nemotron-3.5-lightning-30b-a3b"

    CANDIDATE_MODELS: ClassVar[list[str]] = [
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/nemotron-3.5-bolt-e4b",
        "minimaxai/minimax-m3.1-flash",
    ]

    _NON_CHAT_TOKENS: ClassVar[tuple[str, ...]] = (
        "embed", "rerank", "guard", "shield", "ocr", "parse",
        "retriever", "diffusion", "flux", "sdxl", "whisper",
        "tts", "cosmos", "vila", "reward", "safety", "nvclip",
        "synthetic-video", "gliner", "translate", "starcoder",
    )

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 120,
    ):
        self.api_key = (api_key or os.getenv("NVIDIA_API_KEY") or "").strip()
        if not self.api_key:
            logger.error("NVIDIA API key is not configured.")
            raise ProviderAuthenticationError("NVIDIA API key is not configured.")

        self.default_model = (default_model or os.getenv("NVIDIA_MODEL") or self.DEFAULT_MODEL).strip()
        self.base_url = (base_url or os.getenv("NVIDIA_BASE_URL") or self.BASE_URL).rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        logger.info(f"NVIDIA NIM provider initialized (model: {self.default_model})")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    @staticmethod
    def _strip_think_tags(text: str) -> str:
        """Removes <think>...</think> reasoning blocks emitted by DeepSeek-R1/Nemotron."""
        cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text or "", flags=re.IGNORECASE)
        return cleaned.strip()

    @staticmethod
    def _map_http_error(status_code: int, body_text: str) -> ProviderError:
        if status_code in (401, 403):
            return ProviderAuthenticationError("NVIDIA authentication failed. Please verify your API key.")
        if status_code == 429:
            return ProviderRateLimitError("NVIDIA rate limit reached. Please wait and try again.")
        if status_code in (500, 502, 503, 504):
            return ProviderServiceUnavailableError(
                f"NVIDIA NIM service temporarily unavailable (HTTP {status_code})."
            )
        return ProviderResponseError(f"NVIDIA NIM error (HTTP {status_code}): {body_text[:300]}")

    def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Executes chat completions request with exponential backoff on transient errors."""
        url = f"{self.base_url}/chat/completions"
        max_attempts = 3
        delay = 2.0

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
                    return resp.json()

                # Automatic fallback if configured/saved model is EOL (410) or removed (404)
                if resp.status_code in (404, 410) and payload.get("model") != self.DEFAULT_MODEL:
                    logger.warning(
                        f"NVIDIA model '{payload.get('model')}' unavailable (HTTP {resp.status_code}). "
                        f"Falling back to '{self.DEFAULT_MODEL}'."
                    )
                    payload = dict(payload, model=self.DEFAULT_MODEL)
                    continue

                mapped_err = self._map_http_error(resp.status_code, resp.text)
                transient = (ProviderRateLimitError, ProviderServiceUnavailableError)
                if isinstance(mapped_err, transient) and attempt < max_attempts:
                    logger.warning(
                        f"NVIDIA transient error: {mapped_err}. Retrying {attempt + 1}/{max_attempts} after {delay}s."
                    )
                    time.sleep(delay)
                    delay = min(delay * 2, 8.0)
                    continue
                raise mapped_err
            except requests.Timeout as e:
                if attempt < max_attempts:
                    time.sleep(delay)
                    delay = min(delay * 2, 8.0)
                    continue
                raise ProviderTimeoutError(f"NVIDIA NIM request timed out: {e}")
            except requests.RequestException as e:
                raise ProviderError(f"NVIDIA NIM network error: {e}")

        raise ProviderError("NVIDIA NIM request failed.")

    def generate(
        self,
        prompt: str,
        system_instructions: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        thinking_level: Optional[str] = None,
        images: Optional[List[Tuple[bytes, str]]] = None,
    ) -> ProviderResponse:
        """Generates raw text (with optional multimodal image fallback) using NVIDIA NIM."""
        target_model = (model or self.default_model or self.DEFAULT_MODEL).strip()
        messages = []
        if system_instructions:
            messages.append({"role": "system", "content": system_instructions})

        if images:
            user_content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
            for img_bytes, mime_type in images:
                b64 = base64.b64encode(img_bytes).decode("ascii")
                user_content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                })
            messages.append({"role": "user", "content": user_content})
        else:
            messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": 0.6 if temperature is None else temperature,
            "max_tokens": 4096,
            "stream": False,
        }

        try:
            data = self._post_chat(payload)
        except ProviderResponseError:
            if not images:
                raise
            # Fallback to text-only if the selected NIM model does not accept image_url parts
            fallback_msgs = [m for m in messages if m["role"] == "system"]
            fallback_msgs.append({"role": "user", "content": prompt})
            payload["messages"] = fallback_msgs
            data = self._post_chat(payload)
        choices = data.get("choices") or []
        if not choices:
            raise ProviderResponseError("NVIDIA NIM returned no choices.")

        raw_content = choices[0].get("message", {}).get("content") or ""
        text = self._strip_think_tags(raw_content)

        usage_raw = data.get("usage") or {}
        usage = ProviderUsage(
            input_tokens=int(usage_raw.get("prompt_tokens") or 0),
            output_tokens=int(usage_raw.get("completion_tokens") or 0),
            total_tokens=int(usage_raw.get("total_tokens") or 0),
        )

        return ProviderResponse(
            text=text,
            model=target_model,
            provider="nvidia",
            usage=usage,
        )

    def generate_stream(
        self,
        prompt: str,
        system_instructions: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        thinking_level: Optional[str] = None,
    ):
        """Yields text chunks from NVIDIA NIM streaming SSE endpoint."""
        target_model = (model or self.default_model or self.DEFAULT_MODEL).strip()
        messages = []
        if system_instructions:
            messages.append({"role": "system", "content": system_instructions})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": 0.6 if temperature is None else temperature,
            "max_tokens": 4096,
            "stream": True,
        }

        try:
            with requests.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
                stream=True,
            ) as resp:
                if resp.status_code != 200:
                    raise self._map_http_error(resp.status_code, resp.text)
                for raw_line in resp.iter_lines(decode_unicode=True):
                    if not raw_line or not raw_line.startswith("data:"):
                        continue
                    chunk_str = raw_line[5:].strip()
                    if chunk_str == "[DONE]":
                        break
                    chunk = json.loads(chunk_str)
                    delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if delta:
                        yield delta
        except requests.Timeout as e:
            raise ProviderTimeoutError(f"NVIDIA NIM stream timed out: {e}")
        except requests.RequestException as e:
            raise ProviderError(f"NVIDIA NIM stream error: {e}")

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[BaseModel],
        system_instructions: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        thinking_level: Optional[str] = None,
    ) -> Any:
        """Generates structured JSON output validated against a Pydantic model."""
        target_model = (model or self.default_model or self.DEFAULT_MODEL).strip()
        schema_json = json.dumps(response_model.model_json_schema(), indent=2)
        schema_instruction = (
            "Respond ONLY with valid JSON matching this exact JSON Schema "
            "(no markdown fences, no commentary):\n"
            f"{schema_json}"
        )
        full_system = f"{system_instructions}\n\n{schema_instruction}" if system_instructions else schema_instruction

        messages = [
            {"role": "system", "content": full_system},
            {"role": "user", "content": prompt},
        ]
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": 0.2 if temperature is None else temperature,
            "max_tokens": 4096,
            "stream": False,
            "response_format": {"type": "json_object"},
        }

        try:
            data = self._post_chat(payload)
        except ProviderResponseError:
            # Some NIM checkpoints reject response_format; retry without it
            payload.pop("response_format", None)
            data = self._post_chat(payload)

        choices = data.get("choices") or []
        if not choices:
            raise ProviderResponseError("NVIDIA NIM returned no choices for structured request.")

        raw_text = self._strip_think_tags(choices[0].get("message", {}).get("content") or "")
        stripped = raw_text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            stripped = "\n".join(lines).strip()

        if not stripped:
            raise ProviderResponseError("NVIDIA NIM returned an empty structured response.")

        try:
            return response_model.model_validate_json(stripped)
        except Exception:
            first_brace = stripped.find("{")
            last_brace = stripped.rfind("}")
            if first_brace != -1 and last_brace > first_brace:
                return response_model.model_validate_json(stripped[first_brace:last_brace + 1])
            raise ProviderResponseError(f"Failed to parse NVIDIA structured JSON output: {stripped[:200]}")

    @classmethod
    def list_available_models(
        cls,
        api_key: Optional[str] = None,
        chat_only: bool = True,
        **kwargs: Any,
    ) -> list[str]:
        """Queries NVIDIA NIM /v1/models endpoint for accessible chat-capable model IDs."""
        key = (api_key or os.getenv("NVIDIA_API_KEY") or "").strip()
        if not key:
            raise ProviderAuthenticationError("NVIDIA API key is required to list available models.")

        base_url = (kwargs.get("base_url") or os.getenv("NVIDIA_BASE_URL") or cls.BASE_URL).rstrip("/")
        try:
            resp = requests.get(
                f"{base_url}/models",
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                timeout=15,
            )
            if resp.status_code != 200:
                raise cls._map_http_error(resp.status_code, resp.text)
            items = resp.json().get("data") or []
            ids = [m["id"] for m in items if isinstance(m, dict) and m.get("id")]
            if chat_only:
                ids = [
                    mid for mid in ids
                    if not any(tok in mid.lower() for tok in cls._NON_CHAT_TOKENS)
                ]
            return ids
        except ProviderError:
            raise
        except Exception as e:
            raise ProviderError(f"Failed to query NVIDIA models: {e}")

    @classmethod
    def diagnose_connection(
        cls,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> tuple[bool, str, dict[str, Any]]:
        """Performs a live health check against NVIDIA NIM API."""
        key = (api_key if api_key is not None else os.getenv("NVIDIA_API_KEY", "")).strip()
        if not key:
            return (
                False,
                "Authentication failed: NVIDIA API key is missing or not configured.",
                {"status": "MISSING_KEY", "code": 401},
            )

        target_model = (model or os.getenv("NVIDIA_MODEL") or cls.DEFAULT_MODEL).strip()
        try:
            provider = cls(api_key=key, default_model=target_model, timeout=20)
            resp = provider.generate("Ping", temperature=0.0)
            return (
                True,
                f"Connected successfully to NVIDIA NIM. Model '{target_model}' responded ({len(resp.text)} chars).",
                {"status": "SUCCESS", "code": 200, "model": target_model},
            )
        except ProviderAuthenticationError as e:
            return (False, str(e), {"status": "AUTHENTICATION_FAILED", "code": 401})
        except ProviderRateLimitError as e:
            return (False, str(e), {"status": "QUOTA_EXHAUSTED", "code": 429})
        except ProviderTimeoutError as e:
            return (False, str(e), {"status": "NETWORK_ERROR", "code": 0})
        except Exception as e:
            return (False, f"NVIDIA connection error: {e}", {"status": "UNKNOWN_ERROR", "code": 500})
