"""Main desktop application window and navigation shell for BForge Student Research Studio."""

import os
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.core.config import (
    get_active_api_key,
    get_active_model,
    get_active_provider_name,
    is_onboarding_needed,
    get_theme_mode,
    save_config_value,
)
from app.core.constants import APP_NAME, APP_VERSION, ICON_PATH, LOGO_PATH
from app.ui.chat import ChatWidget
from app.ui.components.animations import fade_in_widget
from app.ui.components.onboarding import OnboardingDialog
from app.ui.components.tutorial import TutorialDialog
from app.ui.dashboard import DashboardWidget
from app.ui.fact_check import FactCheckWidget
from app.ui.research import ResearchWidget
from app.ui.settings import SettingsWidget
from app.ui.theme import apply_theme, get_current_theme, get_palette, BORDER_DEFAULT, TEXT_MUTED, TEXT_PRIMARY


class MainWindow(QMainWindow):
    """Root application window coordinating Research, Fact-Checking, AI Chat, and Settings."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — Academic Research & Fact-Check Studio (v{APP_VERSION})")
        icon_file = ICON_PATH if os.path.exists(ICON_PATH) else LOGO_PATH
        if os.path.exists(icon_file):
            self.setWindowIcon(QIcon(icon_file))
        self.resize(1280, 840)
        self.setMinimumSize(960, 640)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Top Navigation Chrome
        top_header = QFrame()
        top_header.setObjectName("topHeaderBar")
        top_header.setFixedHeight(48)
        top_layout = QHBoxLayout(top_header)
        top_layout.setContentsMargins(16, 0, 16, 0)
        top_layout.setSpacing(10)

        if os.path.exists(LOGO_PATH):
            lbl_icon = QLabel()
            pix = QPixmap(LOGO_PATH).scaled(
                24, 24,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            lbl_icon.setPixmap(pix)
            lbl_icon.setFixedSize(26, 26)
            top_layout.addWidget(lbl_icon)

        self.lbl_logo = QLabel("BFORGE")
        self.lbl_logo.setStyleSheet(f"""
            font-family: Georgia, serif;
            font-size: 15px;
            font-weight: 700;
            letter-spacing: 1.4px;
            color: {TEXT_PRIMARY};
        """)
        top_layout.addWidget(self.lbl_logo)

        self.lbl_div = QLabel("│")
        self.lbl_div.setStyleSheet(f"color: {BORDER_DEFAULT}; font-size: 14px;")
        top_layout.addWidget(self.lbl_div)

        self.nav_buttons = []
        nav_items = [
            ("Home", "Recent research runs & fact-checks"),
            ("Research", "Deep academic & web topic exploration"),
            ("Fact-Check", "Verify claims & statistics against live sources"),
            ("AI Chat", "Unflagged academic AI chat with model switching & voice"),
            ("Settings", "Gemini, NVIDIA NIM, Groq Voice & preferences"),
        ]

        for idx, (title, tooltip) in enumerate(nav_items):
            btn = QPushButton(title)
            btn.setObjectName("navTabBtn")
            btn.setCheckable(True)
            btn.setToolTip(tooltip)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, i=idx: self.switch_tab(i))
            top_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        top_layout.addStretch()

        self.lbl_top_model = QLabel("gemini-3.8-flash")
        self.lbl_top_model.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-family: monospace;")
        self.lbl_top_model.setToolTip("Active AI model")
        top_layout.addWidget(self.lbl_top_model)

        top_layout.addSpacing(6)

        self.btn_theme_toggle = QPushButton("Light" if get_theme_mode() == "dark" else "Dark")
        self.btn_theme_toggle.setObjectName("ghostBtn")
        self.btn_theme_toggle.setFixedHeight(28)
        self.btn_theme_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_theme_toggle.setToolTip("Toggle between Dark Obsidian and Light Lavender Paper themes.")
        self.btn_theme_toggle.clicked.connect(self.toggle_theme)
        top_layout.addWidget(self.btn_theme_toggle)

        self.btn_top_tutorial = QPushButton("Tutorial")
        self.btn_top_tutorial.setObjectName("ghostBtn")
        self.btn_top_tutorial.setFixedHeight(28)
        self.btn_top_tutorial.setCursor(Qt.PointingHandCursor)
        self.btn_top_tutorial.setToolTip("Launch the interactive BForge student guide.")
        self.btn_top_tutorial.clicked.connect(self.launch_tutorial)
        top_layout.addWidget(self.btn_top_tutorial)

        root_layout.addWidget(top_header)

        # 2. Main Workspace (QStackedWidget)
        self.stack = QStackedWidget()
        self.dashboard_view = DashboardWidget()
        self.research_view = ResearchWidget(self)
        self.fact_check_view = FactCheckWidget(self)
        self.chat_view = ChatWidget(self)
        self.settings_view = SettingsWidget()

        self.stack.addWidget(self.dashboard_view)
        self.stack.addWidget(self.research_view)
        self.stack.addWidget(self.fact_check_view)
        self.stack.addWidget(self.chat_view)
        self.stack.addWidget(self.settings_view)
        root_layout.addWidget(self.stack, 1)

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_msg = QLabel("Academic Shield Active — Ready")
        self.status_bar.addWidget(self.status_msg)

        # Connect signals
        self.dashboard_view.navigate_to.connect(self.switch_tab)
        self.dashboard_view.open_research_requested.connect(self.open_research_from_dashboard)
        self.dashboard_view.open_fact_check_requested.connect(self.open_fact_check_from_dashboard)
        self.settings_view.settings_updated.connect(self.on_settings_updated)
        self.settings_view.theme_change_requested.connect(self.set_theme)

        self.switch_tab(0)
        self.update_top_model_label()
        self.refresh_dashboard_state()
        QTimer.singleShot(120, self._maybe_show_onboarding)

    def switch_tab(self, index: int) -> None:
        if 0 <= index < self.stack.count():
            changed = self.stack.currentIndex() != index
            self.stack.setCurrentIndex(index)
            for idx, btn in enumerate(self.nav_buttons):
                btn.setChecked(idx == index)
            if changed:
                fade_in_widget(self.stack.currentWidget(), duration=160)
            if index == 0:
                self.refresh_dashboard_state()

    def open_research_from_dashboard(self, path: str) -> None:
        self.switch_tab(1)
        if os.path.exists(path):
            self.research_view.load_run_file(path)

    def open_fact_check_from_dashboard(self, path: str) -> None:
        self.switch_tab(2)
        if os.path.exists(path):
            self.fact_check_view.load_report_file(path)

    def send_to_fact_check(self, text: str) -> None:
        self.switch_tab(2)
        self.fact_check_view.set_input_text(text)

    def on_settings_updated(self) -> None:
        self.update_top_model_label()
        self.refresh_dashboard_state()
        for view_name in ("chat_view", "fact_check_view", "research_view"):
            view = getattr(self, view_name, None)
            if view is not None and hasattr(view, "refresh_models"):
                view.refresh_models()

    def toggle_theme(self) -> None:
        next_mode = "light" if get_current_theme() == "dark" else "dark"
        self.set_theme(next_mode)

    def set_theme(self, mode: str) -> None:
        next_mode = "light" if (mode or "").lower().strip() == "light" else "dark"
        save_config_value("APP_THEME", next_mode)
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, mode=next_mode)
        self.btn_theme_toggle.setText("Light" if next_mode == "dark" else "Dark")
        if hasattr(self, "settings_view") and hasattr(self.settings_view, "theme_combo"):
            cb = self.settings_view.theme_combo
            cb.blockSignals(True)
            idx = cb.findData(next_mode)
            if idx >= 0:
                cb.setCurrentIndex(idx)
            cb.blockSignals(False)
        self.refresh_theme()

    def refresh_theme(self) -> None:
        p = get_palette()
        self.lbl_logo.setStyleSheet(f"""
            font-family: Georgia, serif;
            font-size: 15px;
            font-weight: 700;
            letter-spacing: 1.4px;
            color: {p['TEXT_PRIMARY']};
        """)
        self.lbl_div.setStyleSheet(f"color: {p['BORDER_DEFAULT']}; font-size: 14px;")
        self.lbl_top_model.setStyleSheet(
            f"color: {p['TEXT_MUTED']}; font-size: 11px; font-family: monospace;"
        )
        for view_name in (
            "dashboard_view", "research_view", "fact_check_view", "chat_view", "settings_view"
        ):
            view = getattr(self, view_name, None)
            if view is not None and hasattr(view, "refresh_theme"):
                view.refresh_theme()

    def refresh_dashboard_state(self) -> None:
        prov_name = get_active_provider_name()
        has_key = bool(get_active_api_key(prov_name))
        self.status_msg.setText(
            f"Ready ({prov_name.upper()})" if has_key else "Setup needed — add an API key in Settings"
        )

    def _maybe_show_onboarding(self) -> None:
        if os.getenv("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return
        if is_onboarding_needed() and self.isVisible():
            self.launch_onboarding()

    def launch_onboarding(self) -> None:
        dlg = OnboardingDialog(self)
        dlg.theme_selected.connect(self.set_theme)
        dlg.keys_saved.connect(self.on_settings_updated)
        dlg.exec()
        if dlg.launch_tutorial:
            self.launch_tutorial()

    def update_top_model_label(self) -> None:
        prov = get_active_provider_name()
        model = get_active_model(prov)
        if prov == "nvidia":
            self.lbl_top_model.setText(f"nvidia: {model}")
            self.lbl_top_model.setToolTip(f"Active NVIDIA NIM model ({model})")
        else:
            thinking = os.getenv("GEMINI_THINKING_LEVEL", "medium")
            self.lbl_top_model.setText(f"{model} ({thinking})")
            self.lbl_top_model.setToolTip(f"Active Google Gemini model ({model})")

    def launch_tutorial(self) -> None:
        dlg = TutorialDialog(self)
        dlg.exec()

    def closeEvent(self, event) -> None:
        for view_name in ("settings_view", "research_view", "fact_check_view", "chat_view"):
            view = getattr(self, view_name, None)
            if view is not None and hasattr(view, "cleanup_threads"):
                view.cleanup_threads()
        super().closeEvent(event)
