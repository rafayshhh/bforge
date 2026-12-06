"""AI Provider configuration, model selection, reasoning budget, Voice TTS, and API key management view."""

import os
import platform
from typing import Optional, List, Tuple
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QMessageBox,
    QScrollArea, QFrame, QDialog, QTextEdit
)
from PySide6.QtCore import QThread, Signal, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from app.core.constants import APP_NAME, APP_VERSION
from app.core.config import (
    save_config_value,
    get_thinking_level,
    get_safety_threshold,
    get_active_provider_name,
    get_active_model,
    get_active_api_key,
    get_groq_api_key,
    get_groq_tts_model,
    get_groq_tts_voice,
    get_theme_mode,
)
from app.providers.gemini import GeminiProvider
from app.providers.nvidia import NvidiaProvider
from app.providers.groq_tts import GroqTTSProvider
from app.ui.theme import (
    BORDER_SUBTLE,
    ERROR,
    INFO,
    SUCCESS,
    TEXT_MUTED,
    TEXT_SECONDARY,
    get_palette,
)


class TestConnectionThread(QThread):
    """Asynchronously runs diagnostics against the selected AI provider."""
    __test__ = False
    result = Signal(bool, str)

    def __init__(self, api_key: str = "", model: str = "gemini-3.8-flash", provider_name: str = "gemini"):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.provider_name = provider_name

    def run(self):
        try:
            cls = NvidiaProvider if self.provider_name == "nvidia" else GeminiProvider
            success, msg, _ = cls.diagnose_connection(
                api_key=self.api_key, model=self.model
            )
            self.result.emit(success, msg)
        except Exception as e:
            self.result.emit(False, f"Connection failed ({self.provider_name}): {str(e)}")


class DiscoverModelsThread(QThread):
    """Discovers accessible models for the configured provider account."""
    __test__ = False
    finished_discovery = Signal(bool, list, str)

    def __init__(self, api_key: str, provider_name: str = "gemini"):
        super().__init__()
        self.api_key = api_key
        self.provider_name = provider_name

    def run(self):
        try:
            cls = NvidiaProvider if self.provider_name == "nvidia" else GeminiProvider
            models = cls.list_available_models(self.api_key)
            self.finished_discovery.emit(True, models, f"Discovered {len(models)} accessible models.")
        except Exception as e:
            self.finished_discovery.emit(False, [], str(e))


class TestGroqTTSThread(QThread):
    """Asynchronously verifies Groq TTS API key, model, and voice."""
    __test__ = False
    result = Signal(bool, str)

    def __init__(self, api_key: str, model: str, voice: str):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.voice = voice

    def run(self):
        try:
            success, msg, _ = GroqTTSProvider.diagnose_connection(
                api_key=self.api_key, model=self.model, voice=self.voice
            )
            self.result.emit(success, msg)
        except Exception as e:
            self.result.emit(False, f"Groq TTS connection failed: {e}")


class SettingsWidget(QWidget):
    """Configuration studio for AI providers (Gemini & NVIDIA NIM), Groq Voice, and theme."""
    settings_updated = Signal()
    theme_change_requested = Signal(str)

    CANDIDATE_MODELS: List[Tuple[str, str]] = [
        ("gemini-3.8-flash", "Recommended Default"),
        ("gemini-3.5-flash-lite", "Fast & Lightweight"),
        ("gemini-4-hydrogen", "High Performance Preview"),
        ("gemini-4-argon", "Balanced Multimodal Preview"),
        ("gemini-4-carbon", "Heavy Reasoning Preview"),
    ]

    NVIDIA_CANDIDATE_MODELS: List[Tuple[str, str]] = [
        ("nvidia/nemotron-3.5-lightning-30b-a3b", "Free Tier Default — Fast & Balanced"),
        ("nvidia/nemotron-3.5-super-vl-120b-a12b", "Free Tier — Multimodal & Deep Reasoning"),
        ("nvidia/nemotron-3.5-bolt-e4b", "Free Tier — Ultra-Fast Lightweight"),
        ("minimaxai/minimax-m3.1-flash", "Free Tier — Fast Academic Synthesis"),
    ]

    def __init__(self):
        super().__init__()
        self.discovery_thread: Optional[DiscoverModelsThread] = None
        self.tester: Optional[TestConnectionThread] = None
        self.groq_tester: Optional[TestGroqTTSThread] = None

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        # Responsive scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(18)

        # Header
        lbl_head = QLabel("Settings")
        lbl_head.setObjectName("h1")
        layout.addWidget(lbl_head)

        lbl_sub = QLabel(
            "Configure Gemini & NVIDIA NIM credentials, Groq Voice, and theme."
        )
        lbl_sub.setObjectName("subtitle")
        layout.addWidget(lbl_sub)

        # ---------------------------------------------------------------------
        # Card 1: AI Provider & Credentials
        # ---------------------------------------------------------------------
        card_api, api_layout = self._create_card_with_layout(
            "AI PROVIDER & CREDENTIALS",
            "Switch between Google Gemini and NVIDIA NIM, save keys, and test connection"
        )
        api_layout.setSpacing(12)

        row_prov = QHBoxLayout()
        lbl_prov = QLabel("Active AI Provider:")
        lbl_prov.setObjectName("caption")
        lbl_prov.setFixedWidth(180)
        row_prov.addWidget(lbl_prov)

        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Google Gemini", "gemini")
        self.provider_combo.addItem("NVIDIA NIM (Free Developer Tier)", "nvidia")
        self.provider_combo.setFixedHeight(32)
        active_prov = get_active_provider_name()
        idx_prov = self.provider_combo.findData(active_prov)
        if idx_prov >= 0:
            self.provider_combo.setCurrentIndex(idx_prov)
        self.provider_combo.currentIndexChanged.connect(self.on_provider_changed)
        row_prov.addWidget(self.provider_combo, 1)
        api_layout.addLayout(row_prov)

        # API Key Row
        self.row_api = QHBoxLayout()
        self.lbl_key = QLabel("NVIDIA API Key:" if active_prov == "nvidia" else "Gemini API Key:")
        self.lbl_key.setObjectName("caption")
        self.lbl_key.setFixedWidth(180)
        self.row_api.addWidget(self.lbl_key)

        self.api_input = QLineEdit()
        self.api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_input.setPlaceholderText(
            "Enter NVIDIA NIM API Key (nvapi-...)"
            if active_prov == "nvidia"
            else "Enter Google Gemini API Key (starts with AIza...)"
        )
        self.api_input.setFixedHeight(34)
        self.api_input.setText(get_active_api_key(active_prov))
        self.row_api.addWidget(self.api_input, 1)

        self.btn_toggle_api = QPushButton("Show")
        self.btn_toggle_api.setObjectName("ghostBtn")
        self.btn_toggle_api.setFixedHeight(34)
        self.btn_toggle_api.setFixedWidth(64)
        self.btn_toggle_api.clicked.connect(self.toggle_api_visibility)
        self.row_api.addWidget(self.btn_toggle_api)

        self.btn_save_key = QPushButton("Save Key")
        self.btn_save_key.setObjectName("primaryBtn")
        self.btn_save_key.setFixedHeight(34)
        self.btn_save_key.clicked.connect(self.save_provider_settings)
        self.row_api.addWidget(self.btn_save_key)

        self.btn_test = QPushButton("Test Connection")
        self.btn_test.setFixedHeight(34)
        self.btn_test.clicked.connect(self.test_connection)
        self.row_api.addWidget(self.btn_test)

        api_layout.addLayout(self.row_api)

        self.lbl_status = QLabel("AI engine initialized.")
        self.lbl_status.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        api_layout.addWidget(self.lbl_status)

        layout.addWidget(card_api)

        # ---------------------------------------------------------------------
        # Card 2: Model Selection & Reasoning Configuration
        # ---------------------------------------------------------------------
        card_model, model_layout = self._create_card_with_layout(
            "MODEL SELECTION & REASONING CONFIGURATION",
            "Select active model, reasoning depth, and discover account models"
        )
        model_layout.setSpacing(10)

        lbl_m = QLabel("Active AI Model")
        lbl_m.setObjectName("caption")
        model_layout.addWidget(lbl_m)

        row_model = QHBoxLayout()
        row_model.setSpacing(8)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setFixedHeight(34)
        self._populate_models_for_provider(active_prov)
        saved_model = get_active_model(active_prov)
        found = False
        for i in range(self.model_combo.count()):
            if self.model_combo.itemData(i) == saved_model:
                self.model_combo.setCurrentIndex(i)
                found = True
                break
        if not found and saved_model:
            self.model_combo.addItem(f"{saved_model} (Custom)", saved_model)
            self.model_combo.setCurrentIndex(self.model_combo.count() - 1)

        row_model.addWidget(self.model_combo, 1)

        self.btn_discover = QPushButton("Discover Models")
        self.btn_discover.setFixedHeight(34)
        self.btn_discover.clicked.connect(self.discover_models)
        row_model.addWidget(self.btn_discover)

        model_layout.addLayout(row_model)

        row_meta = QHBoxLayout()
        self.lbl_active_model = QLabel(f"Active Model ID: {saved_model}")
        self.lbl_active_model.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 500;")
        row_meta.addWidget(self.lbl_active_model)

        row_meta.addStretch()

        self.lbl_th = QLabel("Gemini Thinking Budget:")
        self.lbl_th.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        row_meta.addWidget(self.lbl_th)

        self.combo_thinking = QComboBox()
        self.combo_thinking.addItems(["medium", "low", "high"])
        self.combo_thinking.setFixedHeight(28)
        current_thinking = get_thinking_level()
        idx_th = self.combo_thinking.findText(current_thinking)
        if idx_th >= 0:
            self.combo_thinking.setCurrentIndex(idx_th)
        self.combo_thinking.currentTextChanged.connect(self.on_thinking_changed)
        row_meta.addWidget(self.combo_thinking)

        model_layout.addLayout(row_meta)

        row_safety = QHBoxLayout()
        lbl_sf = QLabel("Research Safety Filter (Sensitive Topics):")
        lbl_sf.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        row_safety.addWidget(lbl_sf)
        row_safety.addStretch()

        self.combo_safety = QComboBox()
        self.combo_safety.addItem("BLOCK_ONLY_HIGH (Recommended for Research)", "BLOCK_ONLY_HIGH")
        self.combo_safety.addItem("BLOCK_NONE (Unrestricted Academic Research)", "BLOCK_NONE")
        self.combo_safety.addItem("BLOCK_MEDIUM_AND_ABOVE (Strict)", "BLOCK_MEDIUM_AND_ABOVE")
        self.combo_safety.setFixedHeight(28)
        cur_safety = get_safety_threshold()
        idx_sf = self.combo_safety.findData(cur_safety)
        if idx_sf >= 0:
            self.combo_safety.setCurrentIndex(idx_sf)
        self.combo_safety.currentIndexChanged.connect(self.on_safety_changed)
        row_safety.addWidget(self.combo_safety)
        model_layout.addLayout(row_safety)

        layout.addWidget(card_model)

        # ---------------------------------------------------------------------
        # Card 2b: Groq Voice (STT + TTS)
        # ---------------------------------------------------------------------
        card_voice, voice_layout = self._create_card_with_layout(
            "GROQ VOICE (DICTATION & READ ALOUD)",
            "Enable hands-free Voice prompts (Whisper STT) and audio playback (Orpheus TTS)"
        )
        voice_layout.setSpacing(10)

        row_groq_key = QHBoxLayout()
        lbl_gk = QLabel("Groq API Key:")
        lbl_gk.setObjectName("caption")
        lbl_gk.setFixedWidth(180)
        row_groq_key.addWidget(lbl_gk)

        self.groq_api_input = QLineEdit()
        self.groq_api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.groq_api_input.setPlaceholderText("Enter Groq API Key (starts with gsk_...)")
        self.groq_api_input.setFixedHeight(34)
        self.groq_api_input.setText(get_groq_api_key())
        row_groq_key.addWidget(self.groq_api_input, 1)

        self.btn_toggle_groq = QPushButton("Show")
        self.btn_toggle_groq.setObjectName("ghostBtn")
        self.btn_toggle_groq.setFixedHeight(34)
        self.btn_toggle_groq.setFixedWidth(64)
        self.btn_toggle_groq.clicked.connect(self.toggle_groq_visibility)
        row_groq_key.addWidget(self.btn_toggle_groq)

        self.btn_save_groq = QPushButton("Save Voice")
        self.btn_save_groq.setObjectName("primaryBtn")
        self.btn_save_groq.setFixedHeight(34)
        self.btn_save_groq.clicked.connect(self.save_groq_settings)
        row_groq_key.addWidget(self.btn_save_groq)

        self.btn_test_groq = QPushButton("Test Voice")
        self.btn_test_groq.setFixedHeight(34)
        self.btn_test_groq.clicked.connect(self.test_groq_connection)
        row_groq_key.addWidget(self.btn_test_groq)
        voice_layout.addLayout(row_groq_key)

        row_groq_opts = QHBoxLayout()
        row_groq_opts.setSpacing(12)

        lbl_gm = QLabel("Groq TTS Model:")
        lbl_gm.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        row_groq_opts.addWidget(lbl_gm)

        self.groq_model_combo = QComboBox()
        self.groq_model_combo.setFixedHeight(30)
        for gm in GroqTTSProvider.SUPPORTED_MODELS:
            self.groq_model_combo.addItem(gm, gm)
        saved_gm = get_groq_tts_model()
        idx_gm = self.groq_model_combo.findData(saved_gm)
        if idx_gm >= 0:
            self.groq_model_combo.setCurrentIndex(idx_gm)
        self.groq_model_combo.currentIndexChanged.connect(self._on_groq_model_changed)
        row_groq_opts.addWidget(self.groq_model_combo, 1)

        lbl_gv = QLabel("Voice:")
        lbl_gv.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        row_groq_opts.addWidget(lbl_gv)

        self.groq_voice_combo = QComboBox()
        self.groq_voice_combo.setFixedHeight(30)
        self._populate_groq_voices(saved_gm)
        row_groq_opts.addWidget(self.groq_voice_combo)
        voice_layout.addLayout(row_groq_opts)

        self.lbl_groq_status = QLabel(
            "Groq TTS configured." if get_groq_api_key() else "Groq API key not configured (optional)."
        )
        self.lbl_groq_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        voice_layout.addWidget(self.lbl_groq_status)

        layout.addWidget(card_voice)

        # ---------------------------------------------------------------------
        # Card 3: Appearance & Local Research Storage
        # ---------------------------------------------------------------------
        card_storage, store_layout = self._create_card_with_layout(
            "APPEARANCE & LOCAL STORAGE",
            "Theme preference and local-first research folders"
        )
        store_layout.setSpacing(8)

        row_theme = QHBoxLayout()
        lbl_theme = QLabel("Color Theme:")
        lbl_theme.setMinimumWidth(185)
        lbl_theme.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 500;")
        row_theme.addWidget(lbl_theme)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark Obsidian (Logo Default)", "dark")
        self.theme_combo.addItem("Light Lavender Paper", "light")
        self.theme_combo.setFixedHeight(30)
        idx_th_mode = self.theme_combo.findData(get_theme_mode())
        if idx_th_mode >= 0:
            self.theme_combo.setCurrentIndex(idx_th_mode)
        self.theme_combo.currentIndexChanged.connect(
            lambda: self.theme_change_requested.emit(str(self.theme_combo.currentData() or "dark"))
        )
        row_theme.addWidget(self.theme_combo, 1)
        store_layout.addLayout(row_theme)

        store_info = [
            ("Research Dossiers:", os.path.abspath("data/research")),
            ("Fact-Check Reports:", os.path.abspath("data/fact_checks")),
        ]
        for title, path in store_info:
            row_s = QHBoxLayout()
            row_s.setSpacing(12)
            lbl_t = QLabel(title)
            lbl_t.setMinimumWidth(185)
            lbl_t.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 500;")
            lbl_p = QLabel(path)
            lbl_p.setWordWrap(True)
            lbl_p.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-family: monospace;")
            row_s.addWidget(lbl_t)
            row_s.addWidget(lbl_p, 1)
            store_layout.addLayout(row_s)

        layout.addWidget(card_storage)

        # Compact About Strip
        self._lbl_about = QLabel(
            f"{APP_NAME} v{APP_VERSION} • 100% Local-First • Zero Telemetry • "
            f"Python {platform.python_version()}"
        )
        self._lbl_about.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self._lbl_about)

        layout.addStretch()

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

        self.model_combo.currentIndexChanged.connect(self.on_model_changed)
        self.model_combo.editTextChanged.connect(self._on_model_edit_text)
        self._refresh_key_status()

    def _create_card(self, title: str, subtitle: str) -> QFrame:
        card, _ = self._create_card_with_layout(title, subtitle)
        return card

    def _create_card_with_layout(self, title: str, subtitle: str) -> Tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("settingsCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(8)

        lbl_head = QLabel(title)
        lbl_head.setStyleSheet(
            f"color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 700; letter-spacing: 0.7px;"
        )
        card_layout.addWidget(lbl_head)

        if subtitle:
            lbl_sub = QLabel(subtitle)
            lbl_sub.setWordWrap(True)
            lbl_sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
            card_layout.addWidget(lbl_sub)

        div_head = QFrame()
        div_head.setFrameShape(QFrame.Shape.HLine)
        div_head.setStyleSheet(f"color: {BORDER_SUBTLE};")
        card_layout.addWidget(div_head)

        return card, card_layout

    def get_selected_provider(self) -> str:
        return self._current_provider()

    def _refresh_key_status(self):
        prov = self._current_provider()
        label = "NVIDIA NIM" if prov == "nvidia" else "Google Gemini"
        key_len = len(self.api_input.text().strip())
        if key_len:
            self.lbl_status.setText(f"{label} configured ({key_len} char API key present).")
        else:
            self.lbl_status.setText(f"{label} API key is not configured.")
        self.lbl_status.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")

    def toggle_api_visibility(self):
        if self.api_input.echoMode() == QLineEdit.EchoMode.Password:
            self.api_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_toggle_api.setText("Hide")
        else:
            self.api_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_toggle_api.setText("Show")

    def _current_provider(self) -> str:
        val = self.provider_combo.currentData() if hasattr(self, "provider_combo") else None
        return str(val or "gemini").lower().strip()

    def _populate_models_for_provider(self, prov: str) -> None:
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        models = self.NVIDIA_CANDIDATE_MODELS if prov == "nvidia" else self.CANDIDATE_MODELS
        for m_id, m_label in models:
            self.model_combo.addItem(f"{m_id} — {m_label}", m_id)
        saved_model = get_active_model(prov)
        found = False
        for i in range(self.model_combo.count()):
            if self.model_combo.itemData(i) == saved_model:
                self.model_combo.setCurrentIndex(i)
                found = True
                break
        if not found and saved_model:
            self.model_combo.addItem(f"{saved_model} (Custom)", saved_model)
            self.model_combo.setCurrentIndex(self.model_combo.count() - 1)
        self.model_combo.blockSignals(False)

    def on_provider_changed(self, _index: int) -> None:
        prov = self._current_provider()
        save_config_value("AI_PROVIDER", prov)
        if prov == "nvidia":
            self.lbl_key.setText("NVIDIA API Key:")
            self.api_input.setPlaceholderText("Enter NVIDIA NIM API Key (nvapi-...)")
        else:
            self.lbl_key.setText("Gemini API Key:")
            self.api_input.setPlaceholderText("Enter Google Gemini API Key (starts with AIza...)")
        self.api_input.setText(get_active_api_key(prov))
        self._populate_models_for_provider(prov)
        active_m = self.get_selected_model()
        self.lbl_active_model.setText(f"Active Model ID: {active_m}")
        label = "NVIDIA NIM" if prov == "nvidia" else "Google Gemini"
        self.lbl_status.setText(f"Switched active AI provider to {label}.")
        self.settings_updated.emit()

    def save_provider_settings(self):
        prov = self._current_provider()
        key = self.api_input.text().strip()
        if not key:
            label = "NVIDIA" if prov == "nvidia" else "Gemini"
            QMessageBox.warning(self, "Invalid Key", f"{label} API key cannot be empty.")
            return

        model = self.get_selected_model()
        save_config_value("AI_PROVIDER", prov)
        if prov == "nvidia":
            save_config_value("NVIDIA_API_KEY", key)
            save_config_value("NVIDIA_MODEL", model)
            label = "NVIDIA NIM"
        else:
            save_config_value("GEMINI_API_KEY", key)
            save_config_value("GEMINI_MODEL", model)
            label = "Google Gemini"

        self.lbl_status.setText(f"✓ Settings for {label} ({model}) saved successfully.")
        self.lbl_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")
        self.settings_updated.emit()

    def save_api_key(self):
        """Backwards-compatible alias for saving provider credentials."""
        self.save_provider_settings()

    def get_selected_model(self) -> str:
        raw_text = self.model_combo.currentText().strip()
        idx = self.model_combo.currentIndex()
        if idx >= 0 and raw_text == self.model_combo.itemText(idx).strip():
            current_data = self.model_combo.itemData(idx)
            if current_data:
                return str(current_data)
        if " — " in raw_text:
            return raw_text.split(" — ")[0].strip()
        return raw_text

    def _on_model_edit_text(self, text: str) -> None:
        cleaned = text.split(" — ")[0].strip() if " — " in text else text.strip()
        if cleaned:
            self.lbl_active_model.setText(f"Active Model ID: {cleaned}")
            env_key = "NVIDIA_MODEL" if self._current_provider() == "nvidia" else "GEMINI_MODEL"
            save_config_value(env_key, cleaned)
            self.settings_updated.emit()

    def on_model_changed(self):
        model_id = self.get_selected_model()
        if model_id:
            self.lbl_active_model.setText(f"Active Model ID: {model_id}")
            env_key = "NVIDIA_MODEL" if self._current_provider() == "nvidia" else "GEMINI_MODEL"
            save_config_value(env_key, model_id)
            self.settings_updated.emit()

    def cleanup_threads(self) -> None:
        """Waits briefly for active background threads before window shutdown."""
        if self.tester and self.tester.isRunning():
            self.tester.wait(1500)
        if self.discovery_thread and self.discovery_thread.isRunning():
            self.discovery_thread.wait(1500)
        if self.groq_tester and self.groq_tester.isRunning():
            self.groq_tester.wait(1500)

    def _populate_groq_voices(self, model_id: str) -> None:
        self.groq_voice_combo.blockSignals(True)
        self.groq_voice_combo.clear()
        voices = GroqTTSProvider.MODEL_VOICES.get(model_id, GroqTTSProvider.ALL_VOICES)
        for v in voices:
            self.groq_voice_combo.addItem(v, v)
        saved_v = get_groq_tts_voice()
        idx = self.groq_voice_combo.findData(saved_v)
        if idx >= 0:
            self.groq_voice_combo.setCurrentIndex(idx)
        self.groq_voice_combo.blockSignals(False)

    def _on_groq_model_changed(self) -> None:
        model_id = str(self.groq_model_combo.currentData() or GroqTTSProvider.DEFAULT_MODEL)
        self._populate_groq_voices(model_id)

    def toggle_groq_visibility(self) -> None:
        if self.groq_api_input.echoMode() == QLineEdit.EchoMode.Password:
            self.groq_api_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_toggle_groq.setText("Hide")
        else:
            self.groq_api_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_toggle_groq.setText("Show")

    def save_groq_settings(self) -> None:
        key = self.groq_api_input.text().strip()
        if not key:
            QMessageBox.warning(self, "Invalid Key", "Groq API key cannot be empty.")
            return
        model_id = str(self.groq_model_combo.currentData() or GroqTTSProvider.DEFAULT_MODEL)
        voice_id = str(self.groq_voice_combo.currentData() or GroqTTSProvider.DEFAULT_VOICE)
        save_config_value("GROQ_API_KEY", key)
        save_config_value("GROQ_TTS_MODEL", model_id)
        save_config_value("GROQ_TTS_VOICE", voice_id)
        self.lbl_groq_status.setText(f"✓ Groq TTS saved ({model_id}, voice '{voice_id}').")
        self.lbl_groq_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")
        self.settings_updated.emit()

    def test_groq_connection(self) -> None:
        key = self.groq_api_input.text().strip()
        model_id = str(self.groq_model_combo.currentData() or GroqTTSProvider.DEFAULT_MODEL)
        voice_id = str(self.groq_voice_combo.currentData() or GroqTTSProvider.DEFAULT_VOICE)
        if not key:
            QMessageBox.warning(self, "Key Required", "Enter a Groq API key first to test Voice Speaking.")
            return
        self.btn_test_groq.setEnabled(False)
        self.lbl_groq_status.setText(f"Testing Groq TTS ({model_id}, voice '{voice_id}')...")
        self.lbl_groq_status.setStyleSheet(f"color: {INFO}; font-size: 12px;")
        self.groq_tester = TestGroqTTSThread(api_key=key, model=model_id, voice=voice_id)
        self.groq_tester.result.connect(self._on_groq_test_result)
        self.groq_tester.start()

    def _on_groq_test_result(self, success: bool, message: str) -> None:
        self.btn_test_groq.setEnabled(True)
        if success:
            self.lbl_groq_status.setText(f"✓ {message}")
            self.lbl_groq_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")
        else:
            self.lbl_groq_status.setText(f"✕ {message}")
            self.lbl_groq_status.setStyleSheet(f"color: {ERROR}; font-size: 12px;")

    def on_thinking_changed(self, text: str):
        save_config_value("GEMINI_THINKING_LEVEL", text)
        self.settings_updated.emit()

    def on_safety_changed(self, _index: int):
        val = self.combo_safety.currentData()
        if val:
            save_config_value("GEMINI_SAFETY_THRESHOLD", str(val))
            self.lbl_status.setText(f"Research safety filter updated to '{val}'.")
            self.settings_updated.emit()

    def discover_models(self):
        prov = self._current_provider()
        key = self.api_input.text().strip()
        if not key:
            label = "NVIDIA" if prov == "nvidia" else "Gemini"
            QMessageBox.warning(self, "Key Required", f"Enter a {label} API key first to discover models.")
            return

        self.btn_discover.setEnabled(False)
        label = "NVIDIA NIM" if prov == "nvidia" else "Google Gemini"
        self.lbl_status.setText(f"Discovering accessible models from {label} API...")
        self.lbl_status.setStyleSheet(f"color: {INFO}; font-size: 12px;")

        self.discovery_thread = DiscoverModelsThread(api_key=key, provider_name=prov)
        self.discovery_thread.finished_discovery.connect(self.on_models_discovered)
        self.discovery_thread.start()

    def on_models_discovered(self, success: bool, models: list, message: str):
        self.btn_discover.setEnabled(True)
        if success and models:
            self.lbl_status.setText(f"Verified {len(models)} accessible models from your account.")
            self.lbl_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")

            existing_models = [self.model_combo.itemData(i) for i in range(self.model_combo.count())]
            for m in models:
                if m not in existing_models:
                    self.model_combo.addItem(f"{m} (Verified)", m)
        else:
            self.lbl_status.setText(f"✕ {message}")
            self.lbl_status.setStyleSheet(f"color: {ERROR}; font-size: 12px;")

    def test_connection(self):
        prov = self._current_provider()
        key = self.api_input.text().strip()
        selected_model = self.get_selected_model()

        self.btn_test.setEnabled(False)
        label = "NVIDIA NIM" if prov == "nvidia" else "Google Gemini"
        self.lbl_status.setText(f"Testing connection to {label} with model '{selected_model}'...")
        self.lbl_status.setStyleSheet(f"color: {INFO}; font-size: 12px;")

        self.tester = TestConnectionThread(api_key=key, model=selected_model, provider_name=prov)
        self.tester.result.connect(self.on_test_result)
        self.tester.start()

    def on_test_result(self, success: bool, message: str):
        self.btn_test.setEnabled(True)
        if success:
            self.lbl_status.setText(f"✓ {message}")
            self.lbl_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")
        else:
            self.lbl_status.setText(f"✕ {message}")
            self.lbl_status.setStyleSheet(f"color: {ERROR}; font-size: 12px;")

    def open_website(self):
        """Opens the official BForge repository in user default browser."""
        QDesktopServices.openUrl(QUrl("https://github.com/rafayshhh/bforge"))

    def show_privacy_policy(self):
        """Displays the local-first transparency policy."""
        msg = (
            "<h3>BForge Privacy & Local-First Architecture</h3>"
            "<p><b>Zero Telemetry & Local-First:</b> BForge operates completely on your local machine. "
            "Zero user data, telemetry, analytics, drafts, or article contents are transmitted to any external server "
            "except the configured AI/TTS APIs when generating, researching, or speaking content.</p>"
            "<p><b>API Key Security:</b> Your API keys are stored locally in your "
            "workspace <code>.env</code> file and memory only. They are never transmitted to any third party.</p>"
            "<p><b>Developer:</b> Muhammad Abdul Rafay</p>"
        )
        dlg = QMessageBox(self)
        dlg.setWindowTitle("BForge — Privacy Policy")
        dlg.setText(msg)
        dlg.setTextFormat(Qt.TextFormat.RichText)
        dlg.exec()

    def show_terms_of_service(self):
        """Displays open source licensing and usage terms."""
        msg = (
            "<h3>BForge Terms of Service</h3>"
            "<p>BForge is released as open-source software under the <b>MIT License</b>.</p>"
            "<p>Permission is hereby granted, free of charge, to any person obtaining a copy "
            "of this software and associated documentation files, to deal in the Software without restriction, "
            "including without limitation the rights to use, copy, modify, merge, publish, distribute, "
            "sublicense, and/or sell copies of the Software.</p>"
            "<p>THE SOFTWARE IS PROVIDED 'AS IS', WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.</p>"
            "<p><b>Developer:</b> Muhammad Abdul Rafay</p>"
        )
        dlg = QMessageBox(self)
        dlg.setWindowTitle("BForge — Terms of Service")
        dlg.setText(msg)
        dlg.setTextFormat(Qt.TextFormat.RichText)
        dlg.exec()

    def show_licenses_dialog(self):
        """Opens interactive viewer for open source components and licenses."""
        dlg = QDialog(self)
        dlg.setWindowTitle("BForge — Open Source Licenses")
        dlg.setFixedSize(580, 420)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        p = get_palette()
        lbl = QLabel("Open Source Components & Licenses")
        lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {p['TEXT_PRIMARY']};")
        lay.addWidget(lbl)

        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setStyleSheet(
            f"background-color: {p['BG_APP']}; border: 1px solid {p['BORDER_DEFAULT']}; "
            f"color: {p['TEXT_PRIMARY']}; font-family: monospace; font-size: 11px;"
        )
        licenses_text = (
            "BForge is powered by open source software:\n\n"
            "• BForge (c) 2026 Muhammad Abdul Rafay — MIT License\n"
            "• PySide6 / Qt6 — LGPLv3 License\n"
            "• google-genai — Apache 2.0 License\n"
            "• Pydantic v2 — MIT License\n"
            "• Requests — Apache 2.0 License\n"
            "• Pygments — BSD License\n"
            "• Tenacity — Apache 2.0 License\n"
        )
        txt.setText(licenses_text)
        lay.addWidget(txt, 1)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("primaryBtn")
        btn_close.setFixedHeight(32)
        btn_close.clicked.connect(dlg.accept)
        lay.addWidget(btn_close)

        dlg.exec()

    def refresh_theme(self) -> None:
        """Updates inline status and label colors to match the active Light/Dark palette."""
        p = get_palette()
        self.lbl_active_model.setStyleSheet(
            f"color: {p['TEXT_SECONDARY']}; font-size: 12px; font-weight: 500;"
        )
        self.lbl_th.setStyleSheet(f"color: {p['TEXT_SECONDARY']}; font-size: 12px;")
        self.lbl_groq_status.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 12px;")
        if hasattr(self, "_lbl_about"):
            self._lbl_about.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 11px;")
        self._refresh_key_status()
