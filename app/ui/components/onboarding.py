"""First-launch onboarding wizard for configuring API keys and theme."""

from typing import Optional
from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.config import (
    get_active_api_key,
    get_active_provider_name,
    get_groq_api_key,
    get_theme_mode,
    mark_onboarding_completed,
    save_config_value,
)
from app.providers.gemini import GeminiProvider
from app.providers.nvidia import NvidiaProvider
from app.ui.components.animations import fade_in_widget
from app.ui.theme import get_palette


class _QuickKeyTestThread(QThread):
    finished_test = Signal(bool, str)

    def __init__(self, provider: str, api_key: str):
        super().__init__()
        self.provider = provider
        self.api_key = api_key

    def run(self) -> None:
        try:
            cls = NvidiaProvider if self.provider == "nvidia" else GeminiProvider
            ok, msg, _ = cls.diagnose_connection(api_key=self.api_key)
            self.finished_test.emit(ok, msg)
        except Exception as e:
            self.finished_test.emit(False, str(e))


class OnboardingDialog(QDialog):
    """3-step first-launch setup wizard for theme, API keys, and optional tutorial."""

    theme_selected = Signal(str)
    keys_saved = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.launch_tutorial = False
        self._test_thread: Optional[_QuickKeyTestThread] = None

        self.setWindowTitle("Welcome to BForge")
        self.setFixedSize(640, 480)
        self._init_ui()
        self._apply_styles()

    def _init_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 3)
        self.progress.setValue(1)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        root.addWidget(self.progress)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_step_welcome())
        self.stack.addWidget(self._build_step_keys())
        self.stack.addWidget(self._build_step_ready())
        root.addWidget(self.stack, 1)

        # Footer navigation
        nav = QHBoxLayout()
        self.btn_skip = QPushButton("Skip for now")
        self.btn_skip.setObjectName("ghostBtn")
        self.btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_skip.clicked.connect(self._on_skip)
        nav.addWidget(self.btn_skip)

        nav.addStretch()

        self.btn_back = QPushButton("← Back")
        self.btn_back.setObjectName("ghostBtn")
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.clicked.connect(self._prev_step)
        self.btn_back.hide()
        nav.addWidget(self.btn_back)

        self.btn_next = QPushButton("Next →")
        self.btn_next.setObjectName("primaryBtn")
        self.btn_next.setFixedHeight(34)
        self.btn_next.setMinimumWidth(120)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.clicked.connect(self._next_step)
        nav.addWidget(self.btn_next)

        root.addLayout(nav)

    def _build_step_welcome(self) -> QWidget:
        card = QFrame()
        card.setObjectName("onboardCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(14)

        badge = QLabel("STEP 1 OF 3 • WELCOME")
        badge.setObjectName("onboardBadge")
        lay.addWidget(badge)

        title = QLabel("Set up BForge in 30 seconds")
        title.setObjectName("onboardTitle")
        lay.addWidget(title)

        desc = QLabel(
            "Local-first academic research, live claim verification, and AI study chat. "
            "All data and API keys stay strictly on your machine."
        )
        desc.setWordWrap(True)
        desc.setObjectName("onboardSub")
        lay.addWidget(desc)

        lay.addSpacing(8)
        lbl_theme = QLabel("Choose your workspace theme:")
        lbl_theme.setObjectName("onboardLabel")
        lay.addWidget(lbl_theme)

        theme_row = QHBoxLayout()
        theme_row.setSpacing(12)
        self.btn_dark = QPushButton("Dark Obsidian")
        self.btn_dark.setCheckable(True)
        self.btn_dark.setFixedHeight(42)
        self.btn_dark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dark.clicked.connect(lambda: self._pick_theme("dark"))

        self.btn_light = QPushButton("Light Lavender")
        self.btn_light.setCheckable(True)
        self.btn_light.setFixedHeight(42)
        self.btn_light.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_light.clicked.connect(lambda: self._pick_theme("light"))

        cur = get_theme_mode()
        self.btn_dark.setChecked(cur == "dark")
        self.btn_light.setChecked(cur == "light")
        theme_row.addWidget(self.btn_dark)
        theme_row.addWidget(self.btn_light)
        lay.addLayout(theme_row)
        lay.addStretch()
        return card

    def _build_step_keys(self) -> QWidget:
        card = QFrame()
        card.setObjectName("onboardCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)

        badge = QLabel("STEP 2 OF 3 • API KEYS")
        badge.setObjectName("onboardBadge")
        lay.addWidget(badge)

        title = QLabel("Connect your AI & Voice keys")
        title.setObjectName("onboardTitle")
        lay.addWidget(title)

        desc = QLabel("Add at least one AI provider key (Gemini or NVIDIA NIM). Groq Voice is optional.")
        desc.setWordWrap(True)
        desc.setObjectName("onboardSub")
        lay.addWidget(desc)

        # Gemini
        gem_row = QHBoxLayout()
        gem_lbl = QLabel("Google Gemini API Key (Recommended)")
        gem_lbl.setObjectName("onboardLabel")
        gem_row.addWidget(gem_lbl)
        gem_row.addStretch()
        btn_gem_link = QPushButton("Get Free Key ↗")
        btn_gem_link.setObjectName("ghostBtn")
        btn_gem_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://aistudio.google.com/apikey")))
        gem_row.addWidget(btn_gem_link)
        lay.addLayout(gem_row)

        self.inp_gemini = QLineEdit(get_active_api_key("gemini"))
        self.inp_gemini.setPlaceholderText("AIza...")
        self.inp_gemini.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_gemini.setFixedHeight(34)
        lay.addWidget(self.inp_gemini)

        # NVIDIA
        nv_row = QHBoxLayout()
        nv_lbl = QLabel("NVIDIA NIM API Key (Optional Free Tier)")
        nv_lbl.setObjectName("onboardLabel")
        nv_row.addWidget(nv_lbl)
        nv_row.addStretch()
        btn_nv_link = QPushButton("Get Free Key ↗")
        btn_nv_link.setObjectName("ghostBtn")
        btn_nv_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://build.nvidia.com/")))
        nv_row.addWidget(btn_nv_link)
        lay.addLayout(nv_row)

        self.inp_nvidia = QLineEdit(get_active_api_key("nvidia"))
        self.inp_nvidia.setPlaceholderText("nvapi-...")
        self.inp_nvidia.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_nvidia.setFixedHeight(34)
        lay.addWidget(self.inp_nvidia)

        # Groq
        gq_row = QHBoxLayout()
        gq_lbl = QLabel("Groq API Key (Optional Voice STT/TTS)")
        gq_lbl.setObjectName("onboardLabel")
        gq_row.addWidget(gq_lbl)
        gq_row.addStretch()
        btn_gq_link = QPushButton("Get Free Key ↗")
        btn_gq_link.setObjectName("ghostBtn")
        btn_gq_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://console.groq.com/keys")))
        gq_row.addWidget(btn_gq_link)
        lay.addLayout(gq_row)

        self.inp_groq = QLineEdit(get_groq_api_key())
        self.inp_groq.setPlaceholderText("gsk_...")
        self.inp_groq.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_groq.setFixedHeight(34)
        lay.addWidget(self.inp_groq)

        # Actions row
        act_row = QHBoxLayout()
        self.chk_show = QCheckBox("Show keys")
        self.chk_show.toggled.connect(self._toggle_echo)
        act_row.addWidget(self.chk_show)
        act_row.addStretch()
        self.btn_test_save = QPushButton("Test & Save Keys")
        self.btn_test_save.setObjectName("ghostBtn")
        self.btn_test_save.clicked.connect(self._test_and_save_keys)
        act_row.addWidget(self.btn_test_save)
        lay.addLayout(act_row)

        self.lbl_key_status = QLabel("")
        self.lbl_key_status.setWordWrap(True)
        self.lbl_key_status.setObjectName("onboardSub")
        lay.addWidget(self.lbl_key_status)
        lay.addStretch()
        return card

    def _build_step_ready(self) -> QWidget:
        card = QFrame()
        card.setObjectName("onboardCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(14)

        badge = QLabel("STEP 3 OF 3 • READY")
        badge.setObjectName("onboardBadge")
        lay.addWidget(badge)

        title = QLabel("You're ready to start researching")
        title.setObjectName("onboardTitle")
        lay.addWidget(title)

        self.lbl_summary = QLabel("")
        self.lbl_summary.setWordWrap(True)
        self.lbl_summary.setObjectName("onboardSub")
        lay.addWidget(self.lbl_summary)

        self.chk_tutorial = QCheckBox("Launch the interactive walkthrough after closing")
        self.chk_tutorial.setChecked(True)
        lay.addWidget(self.chk_tutorial)
        lay.addStretch()
        return card

    def _pick_theme(self, mode: str) -> None:
        self.btn_dark.setChecked(mode == "dark")
        self.btn_light.setChecked(mode == "light")
        self.theme_selected.emit(mode)
        self._apply_styles()

    def _toggle_echo(self, show: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if show else QLineEdit.EchoMode.Password
        self.inp_gemini.setEchoMode(mode)
        self.inp_nvidia.setEchoMode(mode)
        self.inp_groq.setEchoMode(mode)

    def _save_keys_to_env(self) -> None:
        gem = self.inp_gemini.text().strip()
        nv = self.inp_nvidia.text().strip()
        gq = self.inp_groq.text().strip()
        if gem:
            save_config_value("GEMINI_API_KEY", gem)
        if nv:
            save_config_value("NVIDIA_API_KEY", nv)
        if gq:
            save_config_value("GROQ_API_KEY", gq)
        if gem and get_active_provider_name() not in ("gemini", "nvidia"):
            save_config_value("AI_PROVIDER", "gemini")
        elif not gem and nv:
            save_config_value("AI_PROVIDER", "nvidia")
        self.keys_saved.emit()

    def _test_and_save_keys(self) -> None:
        self._save_keys_to_env()
        gem = self.inp_gemini.text().strip()
        nv = self.inp_nvidia.text().strip()
        prov = "gemini" if gem else ("nvidia" if nv else "")
        key = gem or nv
        if not key:
            self.lbl_key_status.setText("Enter a Gemini or NVIDIA key first.")
            return
        self.btn_test_save.setEnabled(False)
        self.lbl_key_status.setText(f"Testing {prov.upper()} connection...")
        self._test_thread = _QuickKeyTestThread(prov, key)
        self._test_thread.finished_test.connect(self._on_test_done)
        self._test_thread.start()

    def _on_test_done(self, ok: bool, msg: str) -> None:
        self.btn_test_save.setEnabled(True)
        prefix = "✓ Saved & verified:" if ok else "Saved, but check key:"
        self.lbl_key_status.setText(f"{prefix} {msg}")

    def _update_summary(self) -> None:
        gem = bool(self.inp_gemini.text().strip() or get_active_api_key("gemini"))
        nv = bool(self.inp_nvidia.text().strip() or get_active_api_key("nvidia"))
        gq = bool(self.inp_groq.text().strip() or get_groq_api_key())
        lines = [
            f"• Google Gemini: {'Configured ✓' if gem else 'Not set (can add later in Settings)'}",
            f"• NVIDIA NIM: {'Configured ✓' if nv else 'Not set'}",
            f"• Groq Voice (STT/TTS): {'Configured ✓' if gq else 'Not set'}",
        ]
        self.lbl_summary.setText("\n".join(lines))

    def _next_step(self) -> None:
        idx = self.stack.currentIndex()
        if idx == 1:
            self._save_keys_to_env()
            self._update_summary()
        if idx < 2:
            self.stack.setCurrentIndex(idx + 1)
            self.progress.setValue(idx + 2)
            self.btn_back.setVisible(True)
            self.btn_next.setText("Start BForge" if idx + 1 == 2 else "Next →")
            fade_in_widget(self.stack.currentWidget(), duration=160)
        else:
            self.launch_tutorial = self.chk_tutorial.isChecked()
            mark_onboarding_completed()
            self.accept()

    def _prev_step(self) -> None:
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self.progress.setValue(idx)
            self.btn_back.setVisible(idx - 1 > 0)
            self.btn_next.setText("Next →")
            fade_in_widget(self.stack.currentWidget(), duration=160)

    def _on_skip(self) -> None:
        mark_onboarding_completed()
        self.launch_tutorial = False
        self.reject()

    def _apply_styles(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"""
            QDialog {{ background-color: {p['BG_APP']}; color: {p['TEXT_PRIMARY']}; }}
            #onboardCard {{
                background-color: {p['BG_SURFACE']};
                border: 1px solid {p['BORDER_DEFAULT']};
                border-radius: 10px;
            }}
            #onboardBadge {{
                color: {p['ACCENT']}; font-size: 11px; font-weight: 700;
                letter-spacing: 1px; border: none; background: transparent;
            }}
            #onboardTitle {{
                color: {p['TEXT_PRIMARY']}; font-size: 20px; font-weight: 700;
                border: none; background: transparent;
            }}
            #onboardSub {{ color: {p['TEXT_SECONDARY']}; font-size: 13px; border: none; background: transparent; }}
            #onboardLabel {{
                color: {p['TEXT_PRIMARY']}; font-size: 12px; font-weight: 600;
                border: none; background: transparent;
            }}
            QProgressBar {{ background-color: {p['BG_PANEL']}; border-radius: 2px; border: none; }}
            QProgressBar::chunk {{ background-color: {p['ACCENT']}; border-radius: 2px; }}
        """)

    def closeEvent(self, event) -> None:
        if self._test_thread and self._test_thread.isRunning():
            self._test_thread.wait(1000)
        super().closeEvent(event)
