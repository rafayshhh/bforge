"""Research workspace widget connecting topic intelligence, search landscapes, and editorial strategy."""

import os
import uuid
import json
from typing import Optional
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QTextEdit, QTabWidget, QListWidget, QMessageBox
)
from PySide6.QtCore import Qt, QThread, Signal

from app.research.attachments import Attachment
from app.research.citations import VALID_CITATION_STYLES, format_bibliography
from app.research.engine import ResearchEngine
from app.research.providers.multi_search import MultiSourceSearchProvider
from app.research.providers.mock import MockSearchProvider
from app.research.models import ResearchRun
from app.core.config import get_active_api_key
from app.providers.factory import resolve_active_provider
from app.ui.components.animations import AnimatedThinkingPill
from app.ui.components.model_selector import AttachmentBar, ModelSelectorBar
from app.ui.components.voice_input import VoiceMicButton
from app.ui.theme import get_palette, TEXT_MUTED


class ResearchWorkerThread(QThread):
    """Background worker executing research query generation and landscape synthesis."""
    finished_research = Signal(bool, object, str)

    def __init__(
        self,
        topic: str,
        depth: str,
        api_key: Optional[str] = None,
        use_live_search: bool = True,
        scope: str = "all",
        provider_name: str = "gemini",
        model: str = "",
        attachments: Optional[list[Attachment]] = None,
    ):
        super().__init__()
        self.topic = topic
        self.depth = depth
        self.api_key = api_key
        self.use_live_search = use_live_search
        self.scope = scope
        self.provider_name = provider_name
        self.model = model
        self.attachments = list(attachments or [])

    def run(self):
        try:
            key_param = self.api_key if self.api_key else None
            prov_name = self.provider_name
            ai_prov = resolve_active_provider(
                provider_name=prov_name,
                api_key=key_param,
                model=self.model or None,
            )
            if self.use_live_search and self.scope != "offline":
                search_prov = MultiSourceSearchProvider(scope=self.scope)
                mode_label = f"real-time {self.scope} sources"
            else:
                search_prov = MockSearchProvider()
                mode_label = "offline mode"
            engine = ResearchEngine(ai_provider=ai_prov, search_provider=search_prov)

            run_result = engine.run_research(
                topic=self.topic,
                depth=self.depth,
                attachments=self.attachments or None,
            )
            prov_label = "NVIDIA NIM" if prov_name == "nvidia" else "Google Gemini"
            msg = f"Research completed with {prov_label} ({self.model or 'default'}, {mode_label})."
            self.finished_research.emit(True, run_result, msg)
        except Exception as e:
            self.finished_research.emit(False, None, f"Research error: {str(e)}")


class ResearchWidget(QWidget):
    """Dedicated editorial research studio for topic exploration, competitor landscape, and strategy."""

    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.research_dir = "data/research"
        os.makedirs(self.research_dir, exist_ok=True)
        self.current_run: Optional[ResearchRun] = None
        self.current_run_path: Optional[str] = None
        self.worker: Optional[ResearchWorkerThread] = None

        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(20)

        # ---------------------------------------------------------------------
        # Left Panel: Research Controls & Query Pipeline
        # ---------------------------------------------------------------------
        left_panel = QWidget()
        left_panel.setFixedWidth(310)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        lbl_head = QLabel("RESEARCH INITIATION")
        lbl_head.setObjectName("sectionHead")
        left_layout.addWidget(lbl_head)

        lbl_topic = QLabel("Topic or Keyword Brief")
        lbl_topic.setObjectName("caption")
        left_layout.addWidget(lbl_topic)

        topic_row = QHBoxLayout()
        topic_row.setSpacing(6)
        self.topic_input = QLineEdit()
        self.topic_input.setPlaceholderText("e.g. Serverless Architecture Trends 2026")
        self.topic_input.setFixedHeight(34)
        topic_row.addWidget(self.topic_input, 1)

        self.voice_mic_btn = VoiceMicButton(self, label="Voice")
        self.voice_mic_btn.setFixedHeight(34)
        self.voice_mic_btn.transcription_ready.connect(self._on_voice_transcribed)
        self.voice_mic_btn.status_changed.connect(lambda msg: self.lbl_status.setText(msg))
        topic_row.addWidget(self.voice_mic_btn)
        left_layout.addLayout(topic_row)

        lbl_depth = QLabel("Research Depth")
        lbl_depth.setObjectName("caption")
        left_layout.addWidget(lbl_depth)

        self.depth_combo = QComboBox()
        self.depth_combo.addItems(["Standard", "Deep", "Competitive Analysis"])
        self.depth_combo.setFixedHeight(32)
        left_layout.addWidget(self.depth_combo)

        lbl_mode = QLabel("Search Source Mode")
        lbl_mode.setObjectName("caption")
        left_layout.addWidget(lbl_mode)

        self.search_mode_combo = QComboBox()
        self.search_mode_combo.addItem("All Sources (Web, Academic, Archives)", "all")
        self.search_mode_combo.addItem("Academic & Archives (OpenAlex, arXiv, Archive.org)", "academic")
        self.search_mode_combo.addItem("Live Web & Wayback Archives", "web")
        self.search_mode_combo.addItem("Offline Mock Search", "offline")
        self.search_mode_combo.setFixedHeight(32)
        left_layout.addWidget(self.search_mode_combo)

        self.model_selector = ModelSelectorBar(self)
        left_layout.addWidget(self.model_selector)

        self.attachment_bar = AttachmentBar(self, button_label="Attach PDF / Doc / Image")
        left_layout.addWidget(self.attachment_bar)

        self.btn_run = QPushButton("Run Topic Research")
        self.btn_run.setObjectName("primaryBtn")
        self.btn_run.setFixedHeight(36)
        self.btn_run.setCursor(Qt.PointingHandCursor)
        self.btn_run.clicked.connect(self.start_research)
        left_layout.addWidget(self.btn_run)

        self.thinking_pill = AnimatedThinkingPill(self)
        left_layout.addWidget(self.thinking_pill)

        self.lbl_status = QLabel("Ready for topic research.")
        self.lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        self.lbl_status.setWordWrap(True)
        left_layout.addWidget(self.lbl_status)

        # Generated Queries List
        lbl_queries = QLabel("GENERATED SEARCH QUERIES")
        lbl_queries.setObjectName("sectionHead")
        left_layout.addWidget(lbl_queries)

        self.queries_list = QListWidget()
        self.queries_list.setFixedHeight(110)
        left_layout.addWidget(self.queries_list)

        # Past Research Runs History
        lbl_history = QLabel("PAST RESEARCH RUNS")
        lbl_history.setObjectName("sectionHead")
        left_layout.addWidget(lbl_history)

        self.history_combo = QComboBox()
        self.history_combo.setFixedHeight(30)
        self.history_combo.currentIndexChanged.connect(self.load_selected_history_run)
        left_layout.addWidget(self.history_combo)

        history_btn_layout = QHBoxLayout()
        self.btn_del_run = QPushButton("Delete Run")
        self.btn_del_run.setObjectName("dangerBtn")
        self.btn_del_run.setFixedHeight(28)
        self.btn_del_run.clicked.connect(self.delete_selected_history_run)
        history_btn_layout.addWidget(self.btn_del_run)
        left_layout.addLayout(history_btn_layout)

        left_layout.addSpacing(10)

        cite_row = QHBoxLayout()
        cite_row.setSpacing(6)
        self.citation_style_combo = QComboBox()
        self.citation_style_combo.addItems(list(VALID_CITATION_STYLES))
        self.citation_style_combo.setFixedHeight(30)
        cite_row.addWidget(self.citation_style_combo, 1)

        self.btn_copy_citations = QPushButton("Copy Citations")
        self.btn_copy_citations.setObjectName("ghostBtn")
        self.btn_copy_citations.setFixedHeight(30)
        self.btn_copy_citations.setToolTip("Copy verified research sources in APA, MLA, IEEE, or BibTeX format")
        self.btn_copy_citations.clicked.connect(self.copy_citations)
        cite_row.addWidget(self.btn_copy_citations)
        left_layout.addLayout(cite_row)

        # Bridge: Send to Fact-Check Studio
        self.btn_draft_studio = QPushButton("Verify Claims in Fact-Check →")
        self.btn_draft_studio.setObjectName("primaryBtn")
        self.btn_draft_studio.setFixedHeight(34)
        self.btn_draft_studio.setCursor(Qt.PointingHandCursor)
        self.btn_draft_studio.setToolTip("Send extracted claims & strategy to the Fact-Check Studio.")
        self.btn_draft_studio.clicked.connect(self.draft_article_from_research)
        left_layout.addWidget(self.btn_draft_studio)

        left_layout.addStretch()
        layout.addWidget(left_panel)

        # ---------------------------------------------------------------------
        # Right Panel: Landscapes, Strategy & Notes
        # ---------------------------------------------------------------------
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        self.tabs = QTabWidget()

        # Tab 1: Sources & Landscape
        tab_sources = QWidget()
        ts_layout = QVBoxLayout(tab_sources)
        ts_layout.setContentsMargins(16, 16, 16, 16)
        ts_layout.setSpacing(10)

        lbl_src_title = QLabel("Discovered Sources & Competitor Landscape")
        lbl_src_title.setObjectName("h2")
        ts_layout.addWidget(lbl_src_title)

        self.sources_table = QTableWidget(0, 3)
        self.sources_table.setHorizontalHeaderLabels(["Query", "Source Title", "Snippet"])
        header = self.sources_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.sources_table.itemSelectionChanged.connect(self.on_source_selected)
        ts_layout.addWidget(self.sources_table, 2)

        self.source_detail = QTextEdit()
        self.source_detail.setReadOnly(True)
        self.source_detail.setPlaceholderText("Select a source row above to inspect snippet and URL.")
        self.source_detail.setFixedHeight(90)
        ts_layout.addWidget(self.source_detail, 1)

        self.tabs.addTab(tab_sources, "Sources && Landscape")

        # Tab 2: Content Strategy
        tab_strategy = QWidget()
        strat_layout = QVBoxLayout(tab_strategy)
        strat_layout.setContentsMargins(16, 16, 16, 16)
        strat_layout.setSpacing(10)

        lbl_strat_title = QLabel("Synthesized Editorial Content Strategy")
        lbl_strat_title.setObjectName("h2")
        strat_layout.addWidget(lbl_strat_title)

        self.strategy_view = QTextEdit()
        self.strategy_view.setReadOnly(True)
        self.strategy_view.setPlaceholderText("Editorial angles, audience insights, and content gaps will appear here.")
        strat_layout.addWidget(self.strategy_view)

        self.tabs.addTab(tab_strategy, "Content Strategy && Angles")

        # Tab 3: Research Notes
        tab_notes = QWidget()
        notes_layout = QVBoxLayout(tab_notes)
        notes_layout.setContentsMargins(16, 16, 16, 16)
        notes_layout.setSpacing(10)

        lbl_notes_title = QLabel("Editorial Scratchpad & Research Notes")
        lbl_notes_title.setObjectName("h2")
        notes_layout.addWidget(lbl_notes_title)

        self.notes_editor = QTextEdit()
        self.notes_editor.setPlaceholderText("Record quotes, citations, key findings, and thesis outlines...")
        notes_layout.addWidget(self.notes_editor)

        notes_btn_row = QHBoxLayout()
        notes_btn_row.addStretch()
        self.btn_save_notes = QPushButton("Save Research Notes")
        self.btn_save_notes.setObjectName("primaryBtn")
        self.btn_save_notes.setFixedHeight(32)
        self.btn_save_notes.setCursor(Qt.PointingHandCursor)
        self.btn_save_notes.clicked.connect(self.save_current_notes)
        notes_btn_row.addWidget(self.btn_save_notes)
        notes_layout.addLayout(notes_btn_row)

        self.tabs.addTab(tab_notes, "Research Notes")

        right_layout.addWidget(self.tabs)
        layout.addWidget(right_panel, 1)

        self.refresh_previous_runs()

    def refresh_models(self) -> None:
        if hasattr(self, "model_selector"):
            self.model_selector.refresh_models()

    def start_research(self):
        topic = self.topic_input.text().strip()
        attachments = self.attachment_bar.get_attachments()
        if not topic:
            QMessageBox.warning(self, "Topic Required", "Please enter a topic or keyword brief to research.")
            return

        prov_name = self.model_selector.selected_provider()
        selected_model = self.model_selector.selected_model()
        api_key = get_active_api_key(prov_name)
        if not api_key:
            label = "NVIDIA NIM" if prov_name == "nvidia" else "Google Gemini"
            QMessageBox.warning(
                self, "Missing API Credentials",
                f"{label} API key not found. Please configure it in Settings first."
            )
            return

        self.btn_run.setEnabled(False)
        self.lbl_status.setText("")
        self.thinking_pill.start(f"Searching & synthesizing ({selected_model})")
        self.queries_list.clear()
        self.sources_table.setRowCount(0)
        self.strategy_view.clear()

        depth = self.depth_combo.currentText()
        scope = str(self.search_mode_combo.currentData() or "all")
        use_live = scope != "offline"
        self.worker = ResearchWorkerThread(
            topic=topic,
            depth=depth,
            api_key=api_key,
            use_live_search=use_live,
            scope=scope,
            provider_name=prov_name,
            model=selected_model,
            attachments=attachments,
        )
        self.worker.finished_research.connect(self.on_research_complete)
        self.worker.start()

    def on_research_complete(self, success: bool, result, message: str):
        self.btn_run.setEnabled(True)
        self.thinking_pill.stop()
        self.lbl_status.setText(message)

        if not success or not result:
            QMessageBox.warning(self, "Research Failed", message)
            return

        self.current_run = result
        self.current_run_path = None
        if hasattr(self, "notes_editor"):
            existing_notes = self.notes_editor.toPlainText().strip()
            if existing_notes and not result.notes:
                result.notes = existing_notes
        self.save_research_run(result)
        self.display_research_run(result)
        self.refresh_previous_runs()
        if self.main_window and hasattr(self.main_window, "refresh_dashboard_state"):
            self.main_window.refresh_dashboard_state()

    def save_research_run(self, run: ResearchRun) -> None:
        """Persists the ResearchRun to local JSON storage."""
        target_path = getattr(self, "current_run_path", None)
        if not target_path:
            run_id = str(uuid.uuid4())
            target_path = os.path.join(self.research_dir, f"{run_id}.json")
            self.current_run_path = target_path
        os.makedirs(self.research_dir, exist_ok=True)
        try:
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(run.model_dump_json(indent=2))
        except Exception:
            pass

    def save_current_notes(self) -> None:
        """Saves manual scratchpad notes into the active ResearchRun on disk."""
        if not self.current_run:
            QMessageBox.warning(
                self, "No Active Research",
                "Run or select a saved research dossier before saving notes."
            )
            return
        self.current_run.notes = self.notes_editor.toPlainText()
        self.save_research_run(self.current_run)
        self.lbl_status.setText("✓ Research notes saved locally.")

    def refresh_previous_runs(self) -> None:
        """Populates the history combo box sorted chronologically newest-first."""
        self.history_combo.blockSignals(True)
        self.history_combo.clear()
        self.history_combo.addItem("Select previous research run...", None)

        entries = []
        if os.path.exists(self.research_dir):
            for fname in os.listdir(self.research_dir):
                if fname.endswith(".json"):
                    fpath = os.path.join(self.research_dir, fname)
                    try:
                        mtime = os.path.getmtime(fpath)
                        with open(fpath, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        topic = data.get("topic", fname)
                        entries.append((mtime, topic, fpath))
                    except Exception:
                        continue

        entries.sort(key=lambda x: x[0], reverse=True)
        selected_idx = 0
        active_path = getattr(self, "current_run_path", None)
        for idx, (_, topic, fpath) in enumerate(entries, start=1):
            self.history_combo.addItem(topic, fpath)
            if active_path and fpath == active_path:
                selected_idx = idx

        self.history_combo.setCurrentIndex(selected_idx)
        self.history_combo.blockSignals(False)

    def load_selected_history_run(self) -> None:
        """Loads and displays the research run selected from the history dropdown."""
        fpath = self.history_combo.currentData()
        if not fpath or not os.path.exists(fpath):
            return
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                run = ResearchRun.model_validate_json(f.read())
            self.current_run = run
            self.current_run_path = fpath
            self.topic_input.setText(run.topic)
            self.display_research_run(run)
            self.lbl_status.setText(f"Loaded saved research for: {run.topic}")
        except Exception as e:
            QMessageBox.warning(self, "Load Error", f"Failed to load research run: {e}")

    def display_research_run(self, run: ResearchRun):
        # Restore notes if UI initialized
        if hasattr(self, "notes_editor"):
            self.notes_editor.setPlainText(run.notes or "")

        # Display queries
        self.queries_list.clear()
        for q in run.queries:
            self.queries_list.addItem(q)

        # Display sources
        self.sources_table.setRowCount(0)
        for landscape in run.search_landscape:
            for res in landscape.results:
                row = self.sources_table.rowCount()
                self.sources_table.insertRow(row)
                self.sources_table.setItem(row, 0, QTableWidgetItem(landscape.query))
                title_item = QTableWidgetItem(res.title)
                title_item.setData(int(Qt.ItemDataRole.UserRole), res.url)
                self.sources_table.setItem(row, 1, title_item)

                self.sources_table.setItem(row, 2, QTableWidgetItem(res.snippet))

        # Display strategy
        if run.strategy:
            strat = run.strategy
            gaps_text = "\n".join([f"• {g.topic}: {g.description}" for g in strat.content_gaps])
            outline_text = "\n".join([f"• {s}" for s in strat.recommended_outline])
            questions_text = "\n".join([f"• {q}" for q in strat.questions_to_answer])

            formatted_strategy = (
                f"TARGET AUDIENCE:\n{strat.audience}\n\n"
                f"RECOMMENDED ANGLE:\n{strat.recommended_angle}\n\n"
                f"IDENTIFIED CONTENT GAPS:\n{gaps_text}\n\n"
                f"CORE QUESTIONS TO ANSWER:\n{questions_text}\n\n"
                f"RECOMMENDED OUTLINE:\n{outline_text}"
            )
            self.strategy_view.setPlainText(formatted_strategy)
        else:
            self.strategy_view.setPlainText("No automated strategy synthesized for this topic.")

    def on_source_selected(self):
        selected_rows = self.sources_table.selectedItems()
        if not selected_rows:
            return
        row = self.sources_table.currentRow()
        q_item = self.sources_table.item(row, 0)
        t_item = self.sources_table.item(row, 1)
        s_item = self.sources_table.item(row, 2)

        query = q_item.text() if q_item else ""
        title = t_item.text() if t_item else ""
        snippet = s_item.text() if s_item else ""
        url = t_item.data(int(Qt.ItemDataRole.UserRole)) if t_item else ""
        url_line = f"\nURL: {url}" if url else ""

        self.source_detail.setPlainText(f"SOURCE: {title}{url_line}\nSEARCH QUERY: {query}\n\nSNIPPET:\n{snippet}")

    def delete_selected_history_run(self):
        """Permanently deletes the currently selected research run from disk."""
        fpath = self.history_combo.currentData()
        if not fpath or not os.path.exists(fpath):
            QMessageBox.warning(self, "No Run Selected", "Please select a research run to delete.")
            return

        ans = QMessageBox.question(
            self, "Confirm Delete",
            "Are you sure you want to delete this research run?",
            QMessageBox.Yes | QMessageBox.No
        )
        if ans == QMessageBox.Yes:
            try:
                os.remove(fpath)
                self.current_run = None
                self.current_run_path = None
                self.queries_list.clear()
                self.sources_table.setRowCount(0)
                self.source_detail.clear()
                self.strategy_view.clear()
                self.notes_editor.clear()
                self.lbl_status.setText("Research run deleted.")
                self.refresh_previous_runs()
                if self.main_window and hasattr(self.main_window, "refresh_dashboard_state"):
                    self.main_window.refresh_dashboard_state()
            except Exception as e:
                QMessageBox.warning(self, "Delete Error", f"Failed to delete research run: {e}")

    def draft_article_from_research(self):
        """Sends research claims and summary to the Fact-Check Studio."""
        if not self.current_run:
            QMessageBox.warning(
                self, "Research Required",
                "Please run or select a research topic first."
            )
            return

        claims = [c.claim for c in (self.current_run.grounded_claims or [])[:5]]
        if not claims and self.current_run.strategy:
            claims = [self.current_run.strategy.recommended_angle]
        text_to_check = "\n".join(claims) if claims else self.current_run.topic

        if self.main_window and hasattr(self.main_window, "send_to_fact_check"):
            self.main_window.send_to_fact_check(text_to_check)

    def _on_voice_transcribed(self, text: str) -> None:
        existing = self.topic_input.text().strip()
        self.topic_input.setText(f"{existing} {text}".strip() if existing else text)
        self.topic_input.setFocus()

    def copy_citations(self) -> None:
        """Copies verified sources from the active research run in the selected academic format."""
        if not self.current_run or not self.current_run.verified_sources:
            QMessageBox.information(self, "No Sources", "Run topic research first to collect verified sources.")
            return
        style = self.citation_style_combo.currentText() or "APA"
        formatted = "\n\n".join(format_bibliography(self.current_run.verified_sources, style=style))
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(formatted)
        self.lbl_status.setText(f"Copied {len(self.current_run.verified_sources)} {style} citation(s).")

    def refresh_theme(self) -> None:
        p = get_palette()
        self.lbl_status.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 12px;")

    def cleanup_threads(self) -> None:
        """Gracefully stops active background worker threads prior to widget teardown."""
        if hasattr(self, "voice_mic_btn"):
            self.voice_mic_btn.cleanup()
        if self.worker and self.worker.isRunning():
            self.worker.wait(2000)
