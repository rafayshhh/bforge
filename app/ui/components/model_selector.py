"""Reusable Provider/Model selector and Document/Image Attachment bar for Research, Fact-Check & Chat."""

from typing import List
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QWidget,
)

from app.core.config import get_active_api_key, get_active_model, get_active_provider_name
from app.providers.gemini import GeminiProvider
from app.providers.nvidia import NvidiaProvider
from app.research.attachments import Attachment, SUPPORTED_ALL_EXTENSIONS, load_attachment


class ModelSelectorBar(QWidget):
    """Inline Provider (Gemini / NVIDIA) and Model dropdowns synced with configured API keys."""

    model_changed = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        lbl_prov = QLabel("Provider:")
        lbl_prov.setObjectName("caption")
        lay.addWidget(lbl_prov)

        self.provider_combo = QComboBox()
        self.provider_combo.setFixedHeight(30)
        self.provider_combo.setMinimumWidth(140)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        lay.addWidget(self.provider_combo)

        lbl_mod = QLabel("Model:")
        lbl_mod.setObjectName("caption")
        lay.addWidget(lbl_mod)

        self.model_combo = QComboBox()
        self.model_combo.setFixedHeight(30)
        self.model_combo.setMinimumWidth(220)
        self.model_combo.currentIndexChanged.connect(
            lambda: self.model_changed.emit(self.selected_provider(), self.selected_model())
        )
        lay.addWidget(self.model_combo)

        self.refresh_models()

    def selected_provider(self) -> str:
        return str(self.provider_combo.currentData() or get_active_provider_name())

    def selected_model(self) -> str:
        prov = self.selected_provider()
        return str(self.model_combo.currentData() or get_active_model(prov))

    def refresh_models(self) -> None:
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
        self._populate_models_for_provider(self.selected_provider())

    def _on_provider_changed(self) -> None:
        self._populate_models_for_provider(self.selected_provider())
        self.model_changed.emit(self.selected_provider(), self.selected_model())

    def _populate_models_for_provider(self, prov_name: str) -> None:
        prev_model = self.model_combo.currentData() if self.model_combo.count() else None
        self.model_combo.blockSignals(True)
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
        self.model_combo.blockSignals(False)


class AttachmentBar(QWidget):
    """Compact toolbar allowing students to attach PDFs, DOCX, text files, and images."""

    attachments_changed = Signal(int)

    def __init__(self, parent=None, button_label: str = "Attach File / Image"):
        super().__init__(parent)
        self._attachments: List[Attachment] = []

        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(6)

        self.btn_attach = QPushButton(button_label)
        self.btn_attach.setObjectName("ghostBtn")
        self.btn_attach.setFixedHeight(30)
        self.btn_attach.setCursor(Qt.PointingHandCursor)
        self.btn_attach.setToolTip(
            "Attach PDF, DOCX, TXT, MD, CSV, JSON, or Image (PNG/JPG/WEBP)"
        )
        self.btn_attach.clicked.connect(self.open_file_picker)
        self._lay.addWidget(self.btn_attach)

        self._chips_lay = QHBoxLayout()
        self._chips_lay.setSpacing(6)
        self._lay.addLayout(self._chips_lay)
        self._lay.addStretch()

    def open_file_picker(self) -> None:
        ext_glob = " ".join(f"*{e}" for e in SUPPORTED_ALL_EXTENSIONS)
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Attach Documents or Images",
            "",
            f"Documents & Images ({ext_glob});;All Files (*)",
        )
        for path in paths:
            self.add_file(path)

    def add_file(self, file_path: str) -> None:
        try:
            att = load_attachment(file_path)
            if any(a.path == att.path for a in self._attachments):
                return
            self._attachments.append(att)
            self._rebuild_chips()
            self.attachments_changed.emit(len(self._attachments))
        except Exception as e:
            QMessageBox.warning(self, "Attachment Error", str(e))

    def remove_attachment(self, path: str) -> None:
        self._attachments = [a for a in self._attachments if a.path != path]
        self._rebuild_chips()
        self.attachments_changed.emit(len(self._attachments))

    def clear(self) -> None:
        self._attachments.clear()
        self._rebuild_chips()
        self.attachments_changed.emit(0)

    def get_attachments(self) -> List[Attachment]:
        return list(self._attachments)

    def _rebuild_chips(self) -> None:
        while self._chips_lay.count():
            item = self._chips_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        for att in self._attachments:
            icon = "🖼" if att.kind == "image" else "📄"
            chip = QPushButton(f"{icon} {att.name}  ✕")
            chip.setObjectName("ghostBtn")
            chip.setFixedHeight(26)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setToolTip(f"Click to remove {att.name}")
            chip.clicked.connect(lambda checked=False, p=att.path: self.remove_attachment(p))
            self._chips_lay.addWidget(chip)
