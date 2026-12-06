"""Claude/ChatGPT-style Research Chat workspace with multi-line composer, Markdown rendering, and verified sources."""

import html
import re
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.config import get_active_api_key, get_active_model, get_active_provider_name
from app.generation.research_chat import ResearchChatService, STUDY_MODES
from app.providers.factory import resolve_active_provider
from app.providers.gemini import GeminiProvider
from app.providers.nvidia import NvidiaProvider
from app.research.attachments import Attachment
from app.research.citations import VALID_CITATION_STYLES, format_bibliography
from app.research.models import VerifiedSource
from app.ui.components.animations import AnimatedThinkingPill, ToastBanner, fade_in_widget
from app.ui.components.model_selector import AttachmentBar
from app.ui.components.voice_input import VoiceMicButton
from app.ui.components.voice_player import VoiceBar
from app.ui.theme import get_palette


def _markdown_to_html(text: str, accent: str, code_bg: str, border: str) -> str:
    """Lightweight Markdown-to-HTML converter for clean assistant message rendering."""
    escaped = html.escape(text or "")

    # Fenced code blocks
    def _code_block(match: re.Match) -> str:
        code = match.group(1).strip("\n")
        return (
            f"<pre style='background:{code_bg}; border:1px solid {border}; "
            f"border-radius:8px; padding:10px 12px; font-family:Consolas, monospace; "
            f"font-size:12px; white-space:pre-wrap; margin:8px 0;'>{code}</pre>"
        )

    escaped = re.sub(r"```(?:\w+)?\n(.*?)```", _code_block, escaped, flags=re.DOTALL)
    # Inline code
    escaped = re.sub(
        r"`([^`\n]+)`",
        rf"<code style='background:{code_bg}; padding:1px 5px; border-radius:4px; "
        rf"font-family:Consolas, monospace; font-size:12.5px;'>\1</code>",
        escaped,
    )
    # Headings
    escaped = re.sub(r"^###\s+(.+)$", r"<h4 style='margin:10px 0 4px 0; font-size:14px;'>\1</h4>", escaped, flags=re.M)
    escaped = re.sub(r"^##\s+(.+)$", r"<h3 style='margin:12px 0 6px 0; font-size:15px;'>\1</h3>", escaped, flags=re.M)
    escaped = re.sub(r"^#\s+(.+)$", r"<h2 style='margin:14px 0 6px 0; font-size:16px;'>\1</h2>", escaped, flags=re.M)
    # Bold & Italic
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^\*\n]+)\*(?!\*)", r"<i>\1</i>", escaped)
    # Markdown links [title](url)
    escaped = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        rf"<a href='\2' style='color:{accent}; text-decoration:underline;'>\1</a>",
        escaped,
    )
    # Bullet points
    escaped = re.sub(r"^(?:[-*])\s+(.+)$", r"<div style='margin:2px 0 2px 14px;'>• \1</div>", escaped, flags=re.M)
    escaped = escaped.replace("\n", "<br>")
    return escaped


class ChatComposer(QTextEdit):
    """Auto-growing multi-line chat input: Enter sends, Shift+Enter inserts newline."""

    submit_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setPlaceholderText("Message BForge... (Enter to send, Shift+Enter for new line)")
        self.setMinimumHeight(44)
        self.setMaximumHeight(160)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.textChanged.connect(self._adjust_height)
        self._adjust_height()

    def _adjust_height(self) -> None:
        doc_height = int(self.document().size().height()) + 14
        self.setFixedHeight(max(44, min(160, doc_height)))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                event.accept()
                self.submit_requested.emit()
            return
        super().keyPressEvent(event)


class ChatWorkerThread(QThread):
    """Background worker executing real-time multi-source search and grounded chat completion."""

    finished_reply = Signal(bool, str, list, str)

    def __init__(
        self,
        query: str,
        history: List[Dict[str, str]],
        scope: str = "all",
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        study_mode: str = "General Research",
        attachments: Optional[List[Attachment]] = None,
    ):
        super().__init__()
        self.query = query
        self.history = list(history)
        self.scope = scope
        self.provider_name = provider_name
        self.model = model
        self.study_mode = study_mode
        self.attachments = list(attachments or [])

    def run(self) -> None:
        try:
            prov_name = self.provider_name or get_active_provider_name()
            api_key = get_active_api_key(prov_name)
            ai_prov = resolve_active_provider(
                provider_name=prov_name,
                api_key=api_key,
                model=self.model or None,
            )
            other_prov = "nvidia" if prov_name == "gemini" else "gemini"
            other_key = get_active_api_key(other_prov)
            fallback_ai = (
                resolve_active_provider(provider_name=other_prov, api_key=other_key)
                if other_key
                else None
            )
            service = ResearchChatService(
                ai_provider=ai_prov,
                search_scope=self.scope,
                fallback_provider=fallback_ai,
            )
            use_live = self.scope != "offline"
            reply, sources = service.ask(
                self.query,
                history=self.history,
                use_live_sources=use_live,
                scope=self.scope,
                study_mode=self.study_mode,
                attachments=self.attachments or None,
            )
            self.finished_reply.emit(True, reply, sources, "")
        except Exception as e:
            self.finished_reply.emit(False, "", [], str(e))


class ChatWidget(QWidget):
    """Claude/ChatGPT-inspired Research Chat with centered stream, starter chips, and unified composer."""

    STARTER_PROMPTS = [
        ("Literature Review", "Synthesize peer-reviewed findings on federated learning privacy."),
        ("Historical Archives", "Find archived primary sources on the early ARPANET protocols."),
        ("Exam Breakdown", "Explain CRISPR-Cas9 mechanisms and limitations for an exam."),
        ("Policy Analysis", "Compare global AI safety regulation frameworks with primary citations."),
    ]

    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.history: List[Dict[str, str]] = []
        self.collected_sources: List[str] = []
        self.collected_source_objs: List[VerifiedSource] = []
        self.worker: Optional[ChatWorkerThread] = None

        self.init_ui()
        self.refresh_models()
        self.refresh_theme()

    def init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 14, 24, 16)
        layout.setSpacing(10)

        # 1. Compact Top Controls Bar
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        lbl_title = QLabel("AI Chat")
        lbl_title.setObjectName("h2")
        top_bar.addWidget(lbl_title)

        self.btn_clear = QPushButton("+ New Chat")
        self.btn_clear.setObjectName("ghostBtn")
        self.btn_clear.setFixedHeight(28)
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.clicked.connect(self.clear_chat)
        top_bar.addWidget(self.btn_clear)

        top_bar.addStretch()

        self.provider_combo = QComboBox()
        self.provider_combo.setFixedHeight(28)
        self.provider_combo.setMinimumWidth(125)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        top_bar.addWidget(self.provider_combo)

        self.model_combo = QComboBox()
        self.model_combo.setFixedHeight(28)
        self.model_combo.setMinimumWidth(195)
        top_bar.addWidget(self.model_combo)

        self.study_mode_combo = QComboBox()
        self.study_mode_combo.setFixedHeight(28)
        for mode_name in STUDY_MODES:
            self.study_mode_combo.addItem(mode_name, mode_name)
        top_bar.addWidget(self.study_mode_combo)

        self.citation_combo = QComboBox()
        self.citation_combo.setFixedHeight(28)
        self.citation_combo.addItems(list(VALID_CITATION_STYLES))
        top_bar.addWidget(self.citation_combo)

        self.btn_copy_citations = QPushButton("Cite")
        self.btn_copy_citations.setObjectName("ghostBtn")
        self.btn_copy_citations.setFixedHeight(28)
        self.btn_copy_citations.setEnabled(False)
        self.btn_copy_citations.setToolTip("Copy collected sources in selected citation style")
        self.btn_copy_citations.clicked.connect(self.copy_citations)
        top_bar.addWidget(self.btn_copy_citations)

        self.btn_speak_reply = QPushButton("Speak")
        self.btn_speak_reply.setObjectName("ghostBtn")
        self.btn_speak_reply.setFixedHeight(28)
        self.btn_speak_reply.setEnabled(False)
        self.btn_speak_reply.setToolTip("Read the latest reply aloud")
        self.btn_speak_reply.clicked.connect(self.speak_last_reply)
        top_bar.addWidget(self.btn_speak_reply)

        self.btn_fact_check_reply = QPushButton("Fact-Check →")
        self.btn_fact_check_reply.setObjectName("ghostBtn")
        self.btn_fact_check_reply.setFixedHeight(28)
        self.btn_fact_check_reply.setEnabled(False)
        self.btn_fact_check_reply.setToolTip("Verify claims in the latest reply")
        self.btn_fact_check_reply.clicked.connect(self.send_to_fact_check)
        top_bar.addWidget(self.btn_fact_check_reply)

        layout.addLayout(top_bar)

        self.voice_bar = VoiceBar(self)
        layout.addWidget(self.voice_bar)

        # 2. Conversation Area (Welcome Empty State OR Centered Message Stream)
        self.view_stack = QStackedWidget()

        # Page 0: Empty welcome state with starter chips
        welcome_page = QWidget()
        w_lay = QVBoxLayout(welcome_page)
        w_lay.addStretch(1)

        self.lbl_welcome = QLabel("What are we researching today?")
        self.lbl_welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_welcome.setObjectName("h1")
        w_lay.addWidget(self.lbl_welcome)

        self.lbl_welcome_sub = QLabel(
            "Grounded in live academic databases, historical archives, and verified web pages."
        )
        self.lbl_welcome_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_welcome_sub.setObjectName("subtitle")
        w_lay.addWidget(self.lbl_welcome_sub)

        w_lay.addSpacing(18)

        chips_row = QHBoxLayout()
        chips_row.addStretch(1)
        chips_grid = QGridLayout()
        chips_grid.setSpacing(10)
        self.starter_buttons: List[QPushButton] = []
        for idx, (chip_title, chip_prompt) in enumerate(self.STARTER_PROMPTS):
            btn = QPushButton(f"{chip_title}\n{chip_prompt[:54]}...")
            btn.setObjectName("starterChip")
            btn.setFixedSize(310, 62)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, p=chip_prompt: self._use_starter(p))
            chips_grid.addWidget(btn, idx // 2, idx % 2)
            self.starter_buttons.append(btn)
        chips_row.addLayout(chips_grid)
        chips_row.addStretch(1)
        w_lay.addLayout(chips_row)
        w_lay.addStretch(1)

        # Page 1: Active Chat Transcript
        self.chat_display = QTextBrowser()
        self.chat_display.setOpenExternalLinks(True)

        self.view_stack.addWidget(welcome_page)
        self.view_stack.addWidget(self.chat_display)
        self.view_stack.setCurrentIndex(0)
        layout.addWidget(self.view_stack, 1)

        # 3. Thinking Pill + Toast Status Row
        status_row = QHBoxLayout()
        self.thinking_pill = AnimatedThinkingPill(self)
        status_row.addWidget(self.thinking_pill)
        self.lbl_status = QLabel("Ready")
        status_row.addWidget(self.lbl_status)
        status_row.addStretch()
        self.toast = ToastBanner(self)
        status_row.addWidget(self.toast)
        layout.addLayout(status_row)

        # 4. Unified Claude/ChatGPT-Style Bottom Composer
        self.composer_card = QFrame()
        self.composer_card.setObjectName("composerCard")
        comp_layout = QVBoxLayout(self.composer_card)
        comp_layout.setContentsMargins(14, 10, 14, 10)
        comp_layout.setSpacing(6)

        self.attachment_bar = AttachmentBar(self, button_label="+ Attach PDF / Doc / Image")
        comp_layout.addWidget(self.attachment_bar)

        self.chat_input = ChatComposer(self)
        self.chat_input.submit_requested.connect(self.send_message)
        comp_layout.addWidget(self.chat_input)

        comp_toolbar = QHBoxLayout()
        comp_toolbar.setSpacing(8)

        self.scope_combo = QComboBox()
        self.scope_combo.addItem("All Sources (Web + Academic + Archives)", "all")
        self.scope_combo.addItem("Academic & Archives", "academic")
        self.scope_combo.addItem("Live Web & Archives", "web")
        self.scope_combo.addItem("Offline (LLM Only)", "offline")
        self.scope_combo.setFixedHeight(28)
        comp_toolbar.addWidget(self.scope_combo)

        self.voice_mic_btn = VoiceMicButton(self, label="Voice")
        self.voice_mic_btn.setFixedHeight(28)
        self.voice_mic_btn.transcription_ready.connect(self._on_voice_transcribed)
        self.voice_mic_btn.status_changed.connect(self.lbl_status.setText)
        comp_toolbar.addWidget(self.voice_mic_btn)

        comp_toolbar.addStretch()

        self.btn_send = QPushButton("Send ↑")
        self.btn_send.setObjectName("primaryBtn")
        self.btn_send.setFixedHeight(32)
        self.btn_send.setMinimumWidth(86)
        self.btn_send.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send.clicked.connect(self.send_message)
        comp_toolbar.addWidget(self.btn_send)

        comp_layout.addLayout(comp_toolbar)
        layout.addWidget(self.composer_card)

    def _use_starter(self, prompt_text: str) -> None:
        self.chat_input.setPlainText(prompt_text)
        self.chat_input.setFocus()

    def refresh_models(self) -> None:
        """Populates in-chat provider and model selectors based on configured API keys."""
        prev_prov = self.provider_combo.currentData() if self.provider_combo.count() else None
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()

        has_gemini = bool(get_active_api_key("gemini"))
        has_nvidia = bool(get_active_api_key("nvidia"))

        if has_gemini or not has_nvidia:
            suffix = "" if has_gemini else " (No Key)"
            self.provider_combo.addItem(f"Google Gemini{suffix}", "gemini")
        if has_nvidia or not has_gemini:
            suffix = "" if has_nvidia else " (No Key)"
            self.provider_combo.addItem(f"NVIDIA NIM{suffix}", "nvidia")

        target_prov = prev_prov or get_active_provider_name()
        idx = self.provider_combo.findData(target_prov)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.provider_combo.blockSignals(False)
        self._populate_models_for_provider(str(self.provider_combo.currentData() or "gemini"))

    def _on_provider_changed(self) -> None:
        prov = str(self.provider_combo.currentData() or "gemini")
        self._populate_models_for_provider(prov)

    def _populate_models_for_provider(self, prov_name: str) -> None:
        prev_model = self.model_combo.currentData() if self.model_combo.count() else None
        self.model_combo.clear()
        candidates = (
            list(NvidiaProvider.CANDIDATE_MODELS)
            if prov_name == "nvidia"
            else list(GeminiProvider.CANDIDATE_MODELS)
        )
        configured = get_active_model(prov_name)
        if configured and configured not in candidates:
            candidates.insert(0, configured)

        for m in candidates:
            self.model_combo.addItem(m, m)

        target = prev_model if prev_model in candidates else configured
        idx = self.model_combo.findData(target)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

    def _on_voice_transcribed(self, text: str) -> None:
        existing = self.chat_input.toPlainText().strip()
        self.chat_input.setPlainText(f"{existing} {text}".strip() if existing else text)
        self.chat_input.setFocus()

    def copy_citations(self) -> None:
        if not self.collected_source_objs:
            return
        style = self.citation_combo.currentText() or "APA"
        formatted = "\n\n".join(format_bibliography(self.collected_source_objs, style=style))
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(formatted)
        self.toast.show_toast(f"Copied {len(self.collected_source_objs)} {style} citation(s)")

    def send_message(self) -> None:
        query = self.chat_input.toPlainText().strip()
        attachments = self.attachment_bar.get_attachments()
        if not query and not attachments:
            return
        if not query and attachments:
            query = "Analyze and summarize the attached document(s) and image(s)."

        prov_name = str(self.provider_combo.currentData() or get_active_provider_name())
        selected_model = str(self.model_combo.currentData() or get_active_model(prov_name))
        study_mode = str(self.study_mode_combo.currentData() or "General Research")

        if not get_active_api_key(prov_name):
            label = "NVIDIA NIM" if prov_name == "nvidia" else "Google Gemini"
            QMessageBox.warning(
                self,
                "Missing API Key",
                f"{label} API key not found. Please configure it in Settings first.",
            )
            return

        self.chat_input.clear()
        self.attachment_bar.clear()
        self.btn_send.setEnabled(False)
        att_note = f" [{', '.join(a.name for a in attachments)}]" if attachments else ""
        self.history.append({"role": "user", "content": f"{query}{att_note}"})
        self.view_stack.setCurrentIndex(1)
        self._render_transcript()

        scope = str(self.scope_combo.currentData() or "all")
        self.lbl_status.setText("")
        self.thinking_pill.start(
            f"Searching live sources & synthesizing ({selected_model})"
            if scope != "offline"
            else f"Synthesizing ({selected_model})"
        )
        self.worker = ChatWorkerThread(
            query=query,
            history=self.history[:-1],
            scope=scope,
            provider_name=prov_name,
            model=selected_model,
            study_mode=study_mode,
            attachments=attachments,
        )
        self.worker.finished_reply.connect(self._on_reply_received)
        self.worker.start()

    def _on_reply_received(self, success: bool, reply: str, sources: list, error: str) -> None:
        self.btn_send.setEnabled(True)
        self.thinking_pill.stop()
        if not success:
            self.lbl_status.setText(f"Error: {error}")
            QMessageBox.warning(self, "Research Chat Error", error)
            return

        src_items: List[VerifiedSource] = [s for s in sources if isinstance(s, VerifiedSource)]
        for s in src_items:
            if s.canonical_url and s.canonical_url not in self.collected_sources:
                self.collected_sources.append(s.canonical_url)
                self.collected_source_objs.append(s)

        self.history.append({
            "role": "assistant",
            "content": reply,
            "sources": [
                {
                    "title": s.title,
                    "url": s.canonical_url,
                    "credibility": s.credibility,
                    "accessible": s.is_accessible,
                    "status": s.http_status,
                }
                for s in src_items[:8]
            ],
        })
        self.btn_fact_check_reply.setEnabled(True)
        self.btn_speak_reply.setEnabled(True)
        self.btn_copy_citations.setEnabled(bool(self.collected_source_objs))
        verified_cnt = sum(1 for s in src_items if s.is_accessible)
        self.lbl_status.setText(f"Grounded with {verified_cnt}/{len(src_items)} verified live source(s).")
        self._render_transcript()
        fade_in_widget(self.chat_display, duration=160)

    def _render_transcript(self) -> None:
        p = get_palette()
        blocks: List[str] = ["<div style='max-width:820px; margin:0 auto;'>"]
        for msg in self.history:
            role = msg.get("role")
            raw_content = msg.get("content", "")
            if role == "user":
                content_html = html.escape(raw_content).replace("\n", "<br>")
                blocks.append(
                    f"<div style='margin:10px 0 14px auto; padding:11px 16px; "
                    f"background:{p['BG_PANEL']}; border:1px solid {p['BORDER_DEFAULT']}; "
                    f"border-radius:14px; color:{p['TEXT_PRIMARY']};'>"
                    f"<span style='font-size:11px; font-weight:700; color:{p['NAVY_INK']};'>YOU</span><br>"
                    f"{content_html}</div>"
                )
            else:
                content_html = _markdown_to_html(
                    raw_content, accent=p["NAVY_INK"], code_bg=p["BG_PANEL"], border=p["BORDER_DEFAULT"]
                )
                src_html = ""
                srcs = msg.get("sources") or []
                if srcs:
                    links = []
                    for s in srcs:
                        badge = "✓" if s.get("accessible", True) else "•"
                        links.append(
                            f"<li style='margin:2px 0;'>"
                            f"<span style='color:{p['SUCCESS'] if s.get('accessible', True) else p['TEXT_MUTED']};'>"
                            f"{badge} [{html.escape(s['credibility'])}]</span> "
                            f"<a href=\"{html.escape(s['url'], quote=True)}\" style='color:{p['TEXT_SECONDARY']};'>"
                            f"{html.escape(s['title'])}</a></li>"
                        )
                    src_html = (
                        f"<div style='margin-top:10px; padding-top:8px; border-top:1px solid {p['BORDER_SUBTLE']}; "
                        f"font-size:12px; color:{p['TEXT_SECONDARY']};'>"
                        "<b>Verified Sources</b><ul style='margin:4px 0 0 18px;'>"
                        + "".join(links)
                        + "</ul></div>"
                    )
                blocks.append(
                    f"<div style='margin-bottom:18px; padding:12px 16px; "
                    f"border-left:3px solid {p['ACCENT']}; color:{p['TEXT_PRIMARY']};'>"
                    f"<span style='font-size:11px; font-weight:700; color:{p['ACCENT']};'>BFORGE</span><br>"
                    f"{content_html}{src_html}</div>"
                )
        blocks.append("</div>")
        self.chat_display.setHtml("".join(blocks))
        sb = self.chat_display.verticalScrollBar()
        sb.setValue(sb.maximum())

    def refresh_theme(self) -> None:
        p = get_palette()
        self.chat_display.setStyleSheet(f"""
            QTextBrowser {{
                background-color: {p['BG_SURFACE']};
                border: 1px solid {p['BORDER_SUBTLE']};
                border-radius: 10px;
                padding: 18px 24px;
                color: {p['TEXT_PRIMARY']};
                font-size: 14px;
                line-height: 1.6;
            }}
        """)
        self.composer_card.setStyleSheet(f"""
            #composerCard {{
                background-color: {p['BG_SURFACE']};
                border: 1px solid {p['BORDER_DEFAULT']};
                border-radius: 14px;
            }}
            #composerCard:focus-within {{
                border: 1px solid {p['BORDER_FOCUS']};
            }}
        """)
        self.chat_input.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                color: {p['TEXT_PRIMARY']};
                font-size: 14px;
                padding: 4px 2px;
            }}
        """)
        for btn in self.starter_buttons:
            btn.setStyleSheet(f"""
                QPushButton#starterChip {{
                    background-color: {p['BG_SURFACE']};
                    border: 1px solid {p['BORDER_DEFAULT']};
                    border-radius: 10px;
                    color: {p['TEXT_PRIMARY']};
                    text-align: left;
                    padding: 10px 14px;
                    font-size: 12px;
                }}
                QPushButton#starterChip:hover {{
                    background-color: {p['BG_HOVER']};
                    border-color: {p['ACCENT']};
                }}
            """)
        self.lbl_status.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 11px;")
        self.thinking_pill.refresh_theme()
        self.toast.refresh_theme()
        self.voice_bar.refresh_theme()
        if self.history:
            self._render_transcript()

    def clear_chat(self) -> None:
        self.history.clear()
        self.collected_sources.clear()
        self.collected_source_objs.clear()
        self.btn_fact_check_reply.setEnabled(False)
        self.btn_speak_reply.setEnabled(False)
        self.btn_copy_citations.setEnabled(False)
        self.voice_bar.stop()
        self.thinking_pill.stop()
        self.lbl_status.setText("Ready")
        self.view_stack.setCurrentIndex(0)
        fade_in_widget(self.view_stack.currentWidget(), duration=150)

    def send_to_fact_check(self) -> None:
        last_reply = next(
            (m.get("content", "") for m in reversed(self.history) if m.get("role") == "assistant"),
            "",
        )
        if last_reply and self.main_window and hasattr(self.main_window, "send_to_fact_check"):
            self.main_window.send_to_fact_check(last_reply)

    def speak_last_reply(self) -> None:
        last_reply = next(
            (m.get("content", "") for m in reversed(self.history) if m.get("role") == "assistant"),
            "",
        )
        self.voice_bar.speak_text(last_reply)

    def cleanup_threads(self) -> None:
        self.voice_bar.cleanup()
        if hasattr(self, "voice_mic_btn"):
            self.voice_mic_btn.cleanup()
        if self.worker and self.worker.isRunning():
            self.worker.wait(1500)
