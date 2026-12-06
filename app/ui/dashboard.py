"""Minimal centered 4-icon Home page for BForge."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget


class DashboardWidget(QWidget):
    """Centered 4-button Home screen: Research, Fact-Check, AI Chat, and Settings."""

    navigate_to = Signal(int)
    open_research_requested = Signal(str)
    open_fact_check_requested = Signal(str)

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 24, 36, 24)
        outer.addStretch(1)

        center_row = QHBoxLayout()
        center_row.addStretch(1)

        grid = QGridLayout()
        grid.setSpacing(22)

        tiles = [
            (0, 0, "🔍\n\nResearch", "Search papers, archives & web", 1),
            (0, 1, "✓\n\nFact-Check", "Verify claims & statistics", 2),
            (1, 0, "💬\n\nAI Chat", "Claude-style study chat & voice", 3),
            (1, 1, "⚙\n\nSettings", "API keys, models & theme", 4),
        ]

        self.home_buttons = []
        for row, col, label, tooltip, tab_idx in tiles:
            btn = QPushButton(label)
            btn.setObjectName("homeTileBtn")
            btn.setFixedSize(240, 155)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tooltip)
            btn.clicked.connect(lambda checked=False, idx=tab_idx: self.navigate_to.emit(idx))
            grid.addWidget(btn, row, col)
            self.home_buttons.append(btn)

        center_row.addLayout(grid)
        center_row.addStretch(1)
        outer.addLayout(center_row)
        outer.addStretch(1)

    def refresh_theme(self) -> None:
        pass
