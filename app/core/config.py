"""Configuration loader, persistence helper, and environment validator for BForge."""

import os
import logging
from typing import Dict, Optional, Tuple
from dotenv import load_dotenv, find_dotenv

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS: Tuple[str, ...] = ("gemini", "nvidia")
DEFAULT_PROVIDER = "gemini"

VALID_THINKING_LEVELS = ("low", "medium", "high")
DEFAULT_THINKING_LEVEL = "medium"

VALID_SAFETY_THRESHOLDS = ("BLOCK_ONLY_HIGH", "BLOCK_NONE", "BLOCK_MEDIUM_AND_ABOVE")
DEFAULT_SAFETY_THRESHOLD = "BLOCK_ONLY_HIGH"

PROVIDER_DEFAULT_MODELS: Dict[str, str] = {
    "gemini": "gemini-3.8-flash",
    "nvidia": "nvidia/nemotron-3.5-lightning-30b-a3b",
}
DEFAULT_MODEL = PROVIDER_DEFAULT_MODELS["gemini"]


def load_config() -> None:
    """Loads environment variables from local .env."""
    env_path = find_dotenv(usecwd=True)
    if env_path:
        load_dotenv(dotenv_path=env_path, override=True)
    else:
        load_dotenv()


def save_config_value(key: str, value: str, env_path: str = ".env") -> None:
    """Updates or appends a configuration variable in .env and os.environ."""
    os.environ[key] = value
    lines = []
    key_found = False

    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            new_lines = []
            for line in lines:
                if line.strip().startswith(f"{key}=") or line.strip().startswith(f"{key} ="):
                    new_lines.append(f"{key}={value}\n")
                    key_found = True
                else:
                    new_lines.append(line)
            if not key_found:
                if new_lines and not new_lines[-1].endswith("\n"):
                    new_lines.append("\n")
                new_lines.append(f"{key}={value}\n")
            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
        except OSError as e:
            logger.warning(f"Could not persist {key} to {env_path}: {e}")
    else:
        try:
            with open(env_path, "w", encoding="utf-8") as f:
                f.write(f"{key}={value}\n")
        except OSError as e:
            logger.warning(f"Could not create {env_path}: {e}")


def get_active_provider_name() -> str:
    """Returns the active AI provider name ('gemini' or 'nvidia')."""
    raw = os.getenv("AI_PROVIDER", DEFAULT_PROVIDER).lower().strip()
    if raw in SUPPORTED_PROVIDERS:
        return raw
    return DEFAULT_PROVIDER


def get_active_model(provider: Optional[str] = None) -> str:
    """Retrieves active model identifier for the specified or active provider."""
    prov = (provider or get_active_provider_name()).lower().strip()
    if prov == "nvidia":
        return os.getenv("NVIDIA_MODEL", PROVIDER_DEFAULT_MODELS["nvidia"]).strip()
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()


def get_active_api_key(provider: Optional[str] = None) -> str:
    """Retrieves the API key for the specified or active provider."""
    prov = (provider or get_active_provider_name()).lower().strip()
    if prov == "nvidia":
        return os.getenv("NVIDIA_API_KEY", "").strip()
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_thinking_level() -> str:
    """Retrieves and validates GEMINI_THINKING_LEVEL.

    Valid values: low, medium, high.
    Note: 'minimal' is unsupported by Gemini 3.8 Flash and will fall back to 'medium'.
    """
    raw_level = os.getenv("GEMINI_THINKING_LEVEL", DEFAULT_THINKING_LEVEL).lower().strip()
    if raw_level in VALID_THINKING_LEVELS:
        return raw_level

    if raw_level == "minimal":
        logger.warning(
            "Thinking level 'minimal' is unsupported by Gemini 3.8 Flash. Falling back to 'medium'."
        )
    else:
        logger.warning(
            f"Invalid GEMINI_THINKING_LEVEL '{raw_level}'. Falling back to default '{DEFAULT_THINKING_LEVEL}'."
        )
    return DEFAULT_THINKING_LEVEL


def get_model() -> str:
    """Retrieves GEMINI_MODEL with default fallback to gemini-3.8-flash."""
    return get_active_model()


def get_safety_threshold() -> str:
    """Retrieves and validates GEMINI_SAFETY_THRESHOLD for research & drafting."""
    raw = os.getenv("GEMINI_SAFETY_THRESHOLD", DEFAULT_SAFETY_THRESHOLD).upper().strip()
    if raw in VALID_SAFETY_THRESHOLDS:
        return raw
    return DEFAULT_SAFETY_THRESHOLD


DEFAULT_GROQ_TTS_MODEL = "canopylabs/orpheus-v1-english"
DEFAULT_GROQ_TTS_VOICE = "troy"
DEFAULT_GROQ_STT_MODEL = "whisper-large-v3-turbo"

VALID_THEMES = ("dark", "light")
DEFAULT_THEME = "dark"


def get_groq_api_key() -> str:
    """Retrieves the Groq API key used for Text-to-Speech and Speech-to-Text."""
    return os.getenv("GROQ_API_KEY", "").strip()


def get_groq_tts_model() -> str:
    """Retrieves the configured Groq TTS model identifier."""
    return os.getenv("GROQ_TTS_MODEL", DEFAULT_GROQ_TTS_MODEL).strip() or DEFAULT_GROQ_TTS_MODEL


def get_groq_tts_voice() -> str:
    """Retrieves the configured Groq TTS voice profile."""
    return os.getenv("GROQ_TTS_VOICE", DEFAULT_GROQ_TTS_VOICE).strip() or DEFAULT_GROQ_TTS_VOICE


def get_groq_stt_model() -> str:
    """Retrieves the configured Groq Whisper STT model identifier."""
    return os.getenv("GROQ_STT_MODEL", DEFAULT_GROQ_STT_MODEL).strip() or DEFAULT_GROQ_STT_MODEL


def get_theme_mode() -> str:
    """Retrieves the active UI theme mode ('dark' or 'light')."""
    raw = os.getenv("APP_THEME", DEFAULT_THEME).lower().strip()
    return raw if raw in VALID_THEMES else DEFAULT_THEME


def is_onboarding_needed() -> bool:
    """Returns True on first launch when onboarding hasn't been completed and no AI key is set."""
    completed = os.getenv("ONBOARDING_COMPLETED", "").lower().strip() == "true"
    if completed:
        return False
    has_any_key = bool(get_active_api_key("gemini") or get_active_api_key("nvidia"))
    return not has_any_key


def mark_onboarding_completed(env_path: str = ".env") -> None:
    """Persists ONBOARDING_COMPLETED=true so onboarding is not shown on every launch."""
    save_config_value("ONBOARDING_COMPLETED", "true", env_path=env_path)
