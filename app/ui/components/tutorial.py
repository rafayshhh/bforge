"""Interactive multi-step GUI guided tutorial for BForge."""

from typing import Any, Dict, List, Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.config import get_active_api_key, get_groq_api_key, get_theme_mode
from app.ui.components.animations import fade_in_widget
from app.ui.theme import get_palette


class TutorialDialog(QDialog):
    """Interactive visual walkthrough with live readiness status and one-click sample tryouts."""

    STEPS: List[Dict[str, Any]] = [
        {
            "step_num": 1,
            "badge": "STEP 1 • SETUP",
            "title": "API Keys & Theme",
            "subtitle": "Connect Gemini, NVIDIA NIM, and optional Groq Voice.",
            "content": (
                "• Open <b>Settings</b> to add your Gemini (<code>AIza...</code>) or NVIDIA NIM "
                "(<code>nvapi-...</code>) key.<br>"
                "• Add a <b>Groq API Key</b> (<code>gsk_...</code>) for Whisper voice dictation "
                "and Orpheus read-aloud.<br>"
                "• Switch between <b>Dark Obsidian</b> and <b>Light Lavender</b> anytime from the top bar."
            ),
            "tip": "Configuring both Gemini and NVIDIA enables automatic fallback if one provider is rate-limited.",
            "target_tab": 4,
            "action_text": "Open Settings →",
            "sample_text": "",
        },
        {
            "step_num": 2,
            "badge": "STEP 2 • DEEP RESEARCH",
            "title": "Academic, Web & Archive Search",
            "subtitle": "Search OpenAlex, Semantic Scholar, arXiv, Crossref, Wayback Machine, and Web.",
            "content": (
                "• Enter a topic or attach a PDF, DOCX, or image in <b>Research</b>.<br>"
                "• Every URL is checked for live reachability and ranked by credibility tier.<br>"
                "• Copy formatted bibliographies in <b>APA, MLA, IEEE, or BibTeX</b> in one click."
            ),
            "tip": "Try clicking 'Try Sample Research' below to pre-fill a topic and jump straight in.",
            "target_tab": 1,
            "action_text": "Try Sample Research →",
            "sample_text": "Impact of transformer architectures on low-resource machine translation",
        },
        {
            "step_num": 3,
            "badge": "STEP 3 • FACT-CHECKING",
            "title": "Verify Claims Against Live Evidence",
            "subtitle": "Extract atomic claims and score them against verified sources.",
            "content": (
                "• Paste any paragraph, statistic, or AI reply into <b>Fact-Check</b>.<br>"
                "• BForge extracts verifiable claims, checks live sources, and assigns clear "
                "verdicts (<i>Supported</i>, <i>Partially Supported</i>, <i>Disputed</i>, "
                "<i>Refuted</i>, <i>Unverified</i>).<br>"
                "• Export complete <b>Markdown or JSON</b> reports."
            ),
            "tip": "Use 'Fact-Check Reply' inside AI Chat to verify any assistant answer immediately.",
            "target_tab": 2,
            "action_text": "Try Sample Fact-Check →",
            "sample_text": "HTTP/3 was standardized as RFC 9114 in June 2022 and runs over QUIC instead of TCP.",
        },
        {
            "step_num": 4,
            "badge": "STEP 4 • AI CHAT",
            "title": "Claude-Style Research Chat",
            "subtitle": "Natural multi-line chat with live sources, study modes, and voice.",
            "content": (
                "• Press <b>Enter</b> to send, <b>Shift+Enter</b> for a new line.<br>"
                "• Switch between <b>Gemini</b> and <b>NVIDIA NIM</b> models mid-conversation.<br>"
                "• Attach PDFs/images, pick a <b>Study Mode</b>, or dictate with <b>Voice</b>."
            ),
            "tip": "Click any starter prompt on the empty chat screen to begin immediately.",
            "target_tab": 3,
            "action_text": "Try Sample Chat →",
            "sample_text": (
                "Compare the historical evolution of TCP congestion control from Tahoe to BBR with citations."
            ),
        },
        {
            "step_num": 5,
            "badge": "STEP 5 • CITATIONS",
            "title": "Export Citations & Reports",
            "subtitle": "All research runs and reports stay local on your machine.",
            "content": (
                "• Copy <b>APA, MLA, IEEE, or BibTeX</b> citations from Research, Fact-Check, or AI Chat.<br>"
                "• Saved runs are stored locally in <code>data/research/</code> and <code>data/fact_checks/</code>."
            ),
            "tip": "You can reopen this guide anytime from the Tutorial button in the top bar.",
            "target_tab": 0,
            "action_text": "Go to Home →",
            "sample_text": "",
        },
    ]

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.main_window = parent
        self.current_step = 0

        self.setWindowTitle("BForge — Interactive Guide")
        self.setFixedSize(740, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 18)
        layout.setSpacing(12)

        # Top Bar: Brand + Live Readiness + Counter
        top_bar = QHBoxLayout()
        self.lbl_brand = QLabel("BFORGE • INTERACTIVE GUIDE")
        self.lbl_brand.setObjectName("badgeLabel")
        top_bar.addWidget(self.lbl_brand)
        top_bar.addStretch()

        self.lbl_readiness = QLabel(self._readiness_text())
        self.lbl_readiness.setObjectName("readinessLabel")
        top_bar.addWidget(self.lbl_readiness)

        top_bar.addSpacing(12)
        self.lbl_counter = QLabel("1 / 5")
        self.lbl_counter.setObjectName("counterLabel")
        top_bar.addWidget(self.lbl_counter)
        layout.addLayout(top_bar)

        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setRange(0, len(self.STEPS))
        self.progress.setValue(1)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        layout.addWidget(self.progress)

        # Stacked Step Cards
        self.stack = QStackedWidget()
        for step in self.STEPS:
            self.stack.addWidget(self._build_step_card(step))
        layout.addWidget(self.stack, 1)

        # Bottom Navigation
        bottom_bar = QHBoxLayout()
        self.indicator_layout = QHBoxLayout()
        self.indicator_layout.setSpacing(6)
        self.dots: List[QLabel] = []
        for _ in self.STEPS:
            dot = QLabel("○")
            self.indicator_layout.addWidget(dot)
            self.dots.append(dot)
        bottom_bar.addLayout(self.indicator_layout)
        bottom_bar.addStretch()

        self.btn_action = QPushButton("Open Settings →")
        self.btn_action.setObjectName("ghostBtn")
        self.btn_action.setFixedHeight(34)
        self.btn_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_action.clicked.connect(self._handle_action_shortcut)
        bottom_bar.addWidget(self.btn_action)

        bottom_bar.addSpacing(10)

        self.btn_prev = QPushButton("Back")
        self.btn_prev.setFixedHeight(34)
        self.btn_prev.setFixedWidth(76)
        self.btn_prev.clicked.connect(self._prev_step)
        bottom_bar.addWidget(self.btn_prev)

        self.btn_next = QPushButton("Next →")
        self.btn_next.setObjectName("primaryBtn")
        self.btn_next.setFixedHeight(34)
        self.btn_next.setFixedWidth(92)
        self.btn_next.clicked.connect(self._next_step)
        bottom_bar.addWidget(self.btn_next)

        layout.addLayout(bottom_bar)
        self._apply_styles()
        self._update_ui_state(animate=False)

    @staticmethod
    def _readiness_text() -> str:
        has_ai = bool(get_active_api_key("gemini") or get_active_api_key("nvidia"))
        has_voice = bool(get_groq_api_key())
        theme = get_theme_mode().title()
        return (
            f"{'✓' if has_ai else '○'} AI Key   "
            f"{'✓' if has_voice else '○'} Voice   "
            f"Theme: {theme}"
        )

    def _apply_styles(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"""
            QDialog {{ background-color: {p['BG_APP']}; color: {p['TEXT_PRIMARY']}; }}
            QDialog QLabel {{ background-color: transparent; border: none; }}
            #stepCard {{
                background-color: {p['BG_SURFACE']};
                border: 1px solid {p['BORDER_DEFAULT']};
                border-radius: 10px;
            }}
            #badgeLabel {{ color: {p['ACCENT']}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
            #readinessLabel {{ color: {p['TEXT_MUTED']}; font-size: 11px; }}
            #titleLabel {{ color: {p['TEXT_PRIMARY']}; font-size: 20px; font-weight: 700; }}
            #subtitleLabel {{ color: {p['TEXT_SECONDARY']}; font-size: 13px; }}
            #contentLabel {{ color: {p['TEXT_PRIMARY']}; font-size: 13px; line-height: 1.55; }}
            #tipCard {{
                background-color: {p['INFO_BG']};
                border: 1px solid {p['INFO_BORDER']};
                border-radius: 8px;
                padding: 8px 10px;
            }}
            #tipLabel {{ color: {p['TEXT_SECONDARY']}; font-size: 12px; }}
            #counterLabel {{ color: {p['TEXT_MUTED']}; font-size: 12px; font-weight: 600; }}
            QProgressBar {{ background-color: {p['BG_PANEL']}; border-radius: 2px; border: none; }}
            QProgressBar::chunk {{ background-color: {p['ACCENT']}; border-radius: 2px; }}
        """)

    def _build_step_card(self, step: Dict[str, Any]) -> QWidget:
        container = QFrame()
        container.setObjectName("stepCard")
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(24, 20, 24, 20)
        c_layout.setSpacing(10)

        lbl_b = QLabel(step["badge"])
        lbl_b.setObjectName("badgeLabel")
        c_layout.addWidget(lbl_b)

        lbl_t = QLabel(step["title"])
        lbl_t.setObjectName("titleLabel")
        c_layout.addWidget(lbl_t)

        lbl_sub = QLabel(step["subtitle"])
        lbl_sub.setObjectName("subtitleLabel")
        lbl_sub.setWordWrap(True)
        c_layout.addWidget(lbl_sub)

        lbl_c = QLabel(step["content"])
        lbl_c.setObjectName("contentLabel")
        lbl_c.setWordWrap(True)
        lbl_c.setTextFormat(Qt.TextFormat.RichText)
        c_layout.addWidget(lbl_c, 1)

        tip_frame = QFrame()
        tip_frame.setObjectName("tipCard")
        tip_lay = QVBoxLayout(tip_frame)
        tip_lay.setContentsMargins(8, 6, 8, 6)
        lbl_tip = QLabel(f"💡 {step['tip']}")
        lbl_tip.setObjectName("tipLabel")
        lbl_tip.setWordWrap(True)
        tip_lay.addWidget(lbl_tip)
        c_layout.addWidget(tip_frame)

        return container

    def _update_ui_state(self, animate: bool = True) -> None:
        p = get_palette()
        step = self.STEPS[self.current_step]
        self.stack.setCurrentIndex(self.current_step)
        self.progress.setValue(self.current_step + 1)
        self.lbl_counter.setText(f"{self.current_step + 1} / {len(self.STEPS)}")
        self.btn_prev.setEnabled(self.current_step > 0)
        self.btn_next.setText("Finish ✓" if self.current_step == len(self.STEPS) - 1 else "Next →")
        self.btn_action.setText(step["action_text"])

        for i, dot in enumerate(self.dots):
            if i == self.current_step:
                dot.setText("●")
                dot.setStyleSheet(f"color: {p['ACCENT']}; font-size: 13px;")
            else:
                dot.setText("○")
                dot.setStyleSheet(f"color: {p['BORDER_DEFAULT']}; font-size: 13px;")

        if animate:
            fade_in_widget(self.stack.currentWidget(), duration=150)

    def _next_step(self) -> None:
        if self.current_step < len(self.STEPS) - 1:
            self.current_step += 1
            self._update_ui_state()
        else:
            self.accept()

    def _prev_step(self) -> None:
        if self.current_step > 0:
            self.current_step -= 1
            self._update_ui_state()

    def _handle_action_shortcut(self) -> None:
        step = self.STEPS[self.current_step]
        target_tab = step["target_tab"]
        sample = step.get("sample_text", "")
        self.accept()
        if not self.main_window:
            return
        if target_tab >= 0 and hasattr(self.main_window, "switch_tab"):
            self.main_window.switch_tab(target_tab)
        if not sample:
            return
        if target_tab == 1 and hasattr(self.main_window, "research_view"):
            self.main_window.research_view.topic_input.setText(sample)
            self.main_window.research_view.topic_input.setFocus()
        elif target_tab == 2 and hasattr(self.main_window, "fact_check_view"):
            self.main_window.fact_check_view.set_input_text(sample)
        elif target_tab == 3 and hasattr(self.main_window, "chat_view"):
            self.main_window.chat_view.chat_input.setPlainText(sample)
            self.main_window.chat_view.chat_input.setFocus()
