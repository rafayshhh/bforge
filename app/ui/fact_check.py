"""Fact-Checking workspace widget for claim verification, evidence scoring, and citation export."""

import json
import os
import uuid
from typing import Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.config import get_active_api_key
from app.providers.factory import resolve_active_provider
from app.research.attachments import Attachment
from app.research.citations import VALID_CITATION_STYLES, format_bibliography
from app.research.fact_check import (
    FactCheckReport,
    FactCheckService,
    export_fact_check_markdown,
)
from app.research.providers.mock import MockSearchProvider
from app.research.providers.multi_search import MultiSourceSearchProvider
from app.ui.components.animations import AnimatedThinkingPill
from app.ui.components.model_selector import AttachmentBar, ModelSelectorBar
from app.ui.components.voice_input import VoiceMicButton
from app.ui.theme import get_palette, TEXT_MUTED


class FactCheckWorkerThread(QThread):
    """Background worker executing claim extraction, live search, and evidence verification."""

    finished_check = Signal(bool, object, str)

    def __init__(
        self,
        text: str,
        scope: str = "all",
        provider_name: str = "gemini",
        model: str = "",
        attachments: Optional[list[Attachment]] = None,
    ):
        super().__init__()
        self.text = text
        self.scope = scope
        self.provider_name = provider_name
        self.model = model
        self.attachments = list(attachments or [])

    def run(self):
        try:
            prov_name = self.provider_name
            api_key = get_active_api_key(prov_name)
            ai_prov = resolve_active_provider(
                provider_name=prov_name,
                api_key=api_key,
                model=self.model or None,
            )

            other_prov_name = "nvidia" if prov_name == "gemini" else "gemini"
            other_key = get_active_api_key(other_prov_name)
            fallback_ai = (
                resolve_active_provider(provider_name=other_prov_name, api_key=other_key)
                if other_key
                else None
            )

            search_prov = (
                MockSearchProvider()
                if self.scope == "offline"
                else MultiSourceSearchProvider(scope=self.scope)
            )
            service = FactCheckService(
                ai_provider=ai_prov,
                search_provider=search_prov,
                search_scope=self.scope,
                fallback_provider=fallback_ai,
            )
            report = service.verify_text(self.text, attachments=self.attachments or None)
            self.finished_check.emit(True, report, "Fact-check verification complete.")
        except Exception as e:
            self.finished_check.emit(False, None, f"Fact-check error: {e}")


class FactCheckWidget(QWidget):
    """Dedicated student fact-checking studio with claim verdicts, evidence, and citation export."""

    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.fact_check_dir = "data/fact_checks"
        os.makedirs(self.fact_check_dir, exist_ok=True)
        self.current_report: Optional[FactCheckReport] = None
        self.worker: Optional[FactCheckWorkerThread] = None
        self.init_ui()

    def init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 18, 28, 18)
        layout.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_title = QLabel("Fact-Check & Evidence Studio")
        lbl_title.setObjectName("h1")
        title_col.addWidget(lbl_title)
        lbl_sub = QLabel(
            "Verify claims, statistics, or essay excerpts against live academic and web sources."
        )
        lbl_sub.setObjectName("subtitle")
        title_col.addWidget(lbl_sub)
        header.addLayout(title_col, 1)

        self.scope_combo = QComboBox()
        self.scope_combo = QComboBox()
        self.scope_combo.addItem("All Sources (Academic + Web + Archives)", "all")
        self.scope_combo.addItem("Academic & Archives (OpenAlex, arXiv, Crossref)", "academic")
        self.scope_combo.addItem("Live Web & Wayback Archives", "web")
        self.scope_combo.addItem("Offline Mock", "offline")
        self.scope_combo.setFixedHeight(32)
        header.addWidget(self.scope_combo)

        self.citation_combo = QComboBox()
        self.citation_combo.addItems(list(VALID_CITATION_STYLES))
        self.citation_combo.setFixedHeight(32)
        header.addWidget(self.citation_combo)

        self.btn_copy_citations = QPushButton("Copy Citations")
        self.btn_copy_citations.setObjectName("ghostBtn")
        self.btn_copy_citations.setFixedHeight(32)
        self.btn_copy_citations.setEnabled(False)
        self.btn_copy_citations.clicked.connect(self.copy_citations)
        header.addWidget(self.btn_copy_citations)

        self.btn_export_md = QPushButton("Export Report")
        self.btn_export_md.setObjectName("ghostBtn")
        self.btn_export_md.setFixedHeight(32)
        self.btn_export_md.setEnabled(False)
        self.btn_export_md.clicked.connect(self.export_report)
        header.addWidget(self.btn_export_md)

        layout.addLayout(header)

        # Model Selector + Attachment Bar
        tools_row = QHBoxLayout()
        tools_row.setSpacing(12)
        self.model_selector = ModelSelectorBar(self)
        tools_row.addWidget(self.model_selector)
        self.attachment_bar = AttachmentBar(self, button_label="Attach PDF / Doc / Image")
        tools_row.addWidget(self.attachment_bar, 1)
        layout.addLayout(tools_row)

        # Input Box + Voice + Run
        input_row = QHBoxLayout()
        input_row.setSpacing(10)
        self.claim_input = QTextEdit()
        self.claim_input.setPlaceholderText(
            "Paste a claim, statistic, or paragraph from a paper/article to verify..."
        )
        self.claim_input.setFixedHeight(88)
        input_row.addWidget(self.claim_input, 1)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(6)
        self.voice_mic_btn = VoiceMicButton(self, label="Voice")
        self.voice_mic_btn.setFixedHeight(36)
        self.voice_mic_btn.transcription_ready.connect(self._on_voice_transcribed)
        self.voice_mic_btn.status_changed.connect(self._set_status)
        btn_col.addWidget(self.voice_mic_btn)

        self.btn_verify = QPushButton("Verify Claims")
        self.btn_verify.setObjectName("primaryBtn")
        self.btn_verify.setFixedHeight(42)
        self.btn_verify.setMinimumWidth(130)
        self.btn_verify.setCursor(Qt.PointingHandCursor)
        self.btn_verify.clicked.connect(self.start_verification)
        btn_col.addWidget(self.btn_verify)
        input_row.addLayout(btn_col)

        layout.addLayout(input_row)

        status_row = QHBoxLayout()
        self.thinking_pill = AnimatedThinkingPill(self)
        status_row.addWidget(self.thinking_pill)
        self.lbl_status = QLabel("Ready to verify claims.")
        self.lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        status_row.addWidget(self.lbl_status)
        status_row.addStretch()
        layout.addLayout(status_row)

        # Split Results: Verdicts Table + Evidence Summary
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.verdict_table = QTableWidget(0, 4)
        self.verdict_table.setHorizontalHeaderLabels(["Claim", "Verdict", "Confidence", "Analysis"])
        self.verdict_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.verdict_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.verdict_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.verdict_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.verdict_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        splitter.addWidget(self.verdict_table)

        self.sources_browser = QTextBrowser()
        self.sources_browser.setOpenExternalLinks(True)
        splitter.addWidget(self.sources_browser)
        splitter.setSizes([280, 200])

        layout.addWidget(splitter, 1)

    def _set_status(self, msg: str) -> None:
        self.lbl_status.setText(msg)

    def _on_voice_transcribed(self, text: str) -> None:
        existing = self.claim_input.toPlainText().strip()
        self.claim_input.setPlainText(f"{existing} {text}".strip() if existing else text)

    def set_input_text(self, text: str) -> None:
        self.claim_input.setPlainText(text or "")

    def refresh_models(self) -> None:
        if hasattr(self, "model_selector"):
            self.model_selector.refresh_models()

    def start_verification(self) -> None:
        text = self.claim_input.toPlainText().strip()
        attachments = self.attachment_bar.get_attachments()
        if not text and not attachments:
            QMessageBox.warning(
                self, "Input Required", "Please enter, dictate, or attach a document/image to verify."
            )
            return

        prov_name = self.model_selector.selected_provider()
        selected_model = self.model_selector.selected_model()
        if not get_active_api_key(prov_name):
            label = "NVIDIA NIM" if prov_name == "nvidia" else "Google Gemini"
            QMessageBox.warning(
                self,
                "Missing API Key",
                f"{label} API key not found. Please configure it in Settings first.",
            )
            return

        scope = str(self.scope_combo.currentData() or "all")
        self.btn_verify.setEnabled(False)
        self.lbl_status.setText("")
        self.thinking_pill.start(f"Verifying claims ({selected_model})")
        self.worker = FactCheckWorkerThread(
            text=text,
            scope=scope,
            provider_name=prov_name,
            model=selected_model,
            attachments=attachments,
        )
        self.worker.finished_check.connect(self._on_verification_finished)
        self.worker.start()

    def _on_verification_finished(self, success: bool, report: Optional[FactCheckReport], message: str) -> None:
        self.btn_verify.setEnabled(True)
        self.thinking_pill.stop()
        if not success or report is None:
            self.lbl_status.setText(f"Failed: {message}")
            QMessageBox.warning(self, "Fact-Check Failed", message)
            return

        self.current_report = report
        self._save_report(report)
        self._render_report(report)
        self.btn_copy_citations.setEnabled(bool(report.verified_sources))
        self.btn_export_md.setEnabled(True)
        self.lbl_status.setText(
            f"Verified {len(report.verdicts)} claim(s) across {len(report.verified_sources)} source(s)."
        )
        if self.main_window and hasattr(self.main_window, "refresh_dashboard_state"):
            self.main_window.refresh_dashboard_state()

    def _save_report(self, report: FactCheckReport) -> None:
        os.makedirs(self.fact_check_dir, exist_ok=True)
        fname = f"factcheck_{uuid.uuid4().hex[:8]}.json"
        with open(os.path.join(self.fact_check_dir, fname), "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))

    def load_report_file(self, path: str) -> None:
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            report = FactCheckReport.model_validate_json(f.read())
        self.current_report = report
        self.claim_input.setPlainText(report.input_text)
        self._render_report(report)
        self.btn_copy_citations.setEnabled(bool(report.verified_sources))
        self.btn_export_md.setEnabled(True)

    def _render_report(self, report: FactCheckReport) -> None:
        self.verdict_table.setRowCount(0)
        for v in report.verdicts:
            row = self.verdict_table.rowCount()
            self.verdict_table.insertRow(row)
            self.verdict_table.setItem(row, 0, QTableWidgetItem(v.claim))
            self.verdict_table.setItem(row, 1, QTableWidgetItem(v.verdict))
            pct = f"{int(round(max(0.0, min(1.0, v.confidence)) * 100))}%"
            self.verdict_table.setItem(row, 2, QTableWidgetItem(pct))
            self.verdict_table.setItem(row, 3, QTableWidgetItem(v.explanation))
        self.verdict_table.resizeRowsToContents()

        p = get_palette()
        summary_html = f"<p><b>Overall Summary:</b> {report.overall_summary}</p>" if report.overall_summary else ""
        src_items = "".join(
            f"<li>[{s.credibility}] <a href='{s.canonical_url}' style='color:{p['TEXT_SECONDARY']};'>"
            f"{s.title}</a> — <span style='color:{p['TEXT_MUTED']};'>{s.snippet[:160]}</span></li>"
            for s in report.verified_sources[:12]
        )
        self.sources_browser.setHtml(
            f"<div style='color:{p['TEXT_PRIMARY']};'>{summary_html}"
            f"<b>Verified Evidence Sources ({len(report.verified_sources)}):</b>"
            f"<ul>{src_items or '<li>No external sources attached.</li>'}</ul></div>"
        )

    def copy_citations(self) -> None:
        if not self.current_report or not self.current_report.verified_sources:
            return
        style = self.citation_combo.currentText() or "APA"
        formatted = "\n\n".join(format_bibliography(self.current_report.verified_sources, style=style))
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(formatted)
        self.lbl_status.setText(f"Copied {len(self.current_report.verified_sources)} {style} citation(s).")

    def export_report(self) -> None:
        if not self.current_report:
            return
        path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Fact-Check Report",
            "fact_check_report.md",
            "Markdown (*.md);;JSON (*.json)",
        )
        if not path:
            return
        if path.endswith(".json") or "JSON" in selected_filter:
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(self.current_report.model_dump(), indent=2))
        else:
            style = self.citation_combo.currentText() or "APA"
            with open(path, "w", encoding="utf-8") as f:
                f.write(export_fact_check_markdown(self.current_report, citation_style=style))
        QMessageBox.information(self, "Exported", f"Fact-check report saved to:\n{path}")

    def refresh_theme(self) -> None:
        p = get_palette()
        self.lbl_status.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 12px;")
        if self.current_report is not None:
            self._render_report(self.current_report)

    def cleanup_threads(self) -> None:
        if hasattr(self, "voice_mic_btn"):
            self.voice_mic_btn.cleanup()
        if self.worker and self.worker.isRunning():
            self.worker.wait(1500)
