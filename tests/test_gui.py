"""Offscreen GUI interaction tests for BForge Student Research & Fact-Checking Studio."""

from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QMessageBox

from app.providers.gemini import GeminiProvider
from app.ui.components.tutorial import TutorialDialog
from app.ui.main_window import MainWindow
from app.ui.settings import SettingsWidget, TestConnectionThread
from app.ui.theme import apply_theme


def get_qapp():
    """Returns or creates a headless QApplication instance."""
    app = QApplication.instance()
    if not app:
        app = QApplication(["test_bforge", "-platform", "offscreen"])
    app.processEvents()
    return app


def test_theme_application():
    """Verify apply_theme configures global stylesheet and font without exceptions."""
    app = get_qapp()
    apply_theme(app)
    sheet = app.styleSheet()
    assert "background-color" in sheet
    assert "QListWidget" in sheet


def test_main_window_navigation(tmp_path, monkeypatch):
    """Verify MainWindow initializes 5 student research tabs and switches views cleanly."""
    monkeypatch.chdir(tmp_path)
    get_qapp()

    window = MainWindow()
    assert window.stack.count() == 5

    for tab_idx in range(5):
        window.switch_tab(tab_idx)
        assert window.stack.currentIndex() == tab_idx

    window.close()


def test_dashboard_widget_quick_actions(tmp_path, monkeypatch):
    """Verify DashboardWidget displays only 4 centered icon buttons and navigates cleanly."""
    monkeypatch.chdir(tmp_path)
    get_qapp()

    window = MainWindow()
    dashboard = window.dashboard_view
    assert len(dashboard.home_buttons) == 4

    for idx, btn in enumerate(dashboard.home_buttons, 1):
        btn.click()
        assert window.stack.currentIndex() == idx

    window.close()


def test_send_to_fact_check_handoff(tmp_path, monkeypatch):
    """Verify send_to_fact_check switches to Fact-Check tab and populates input."""
    monkeypatch.chdir(tmp_path)
    get_qapp()

    window = MainWindow()
    window.send_to_fact_check("Water boils at 100 degrees Celsius at sea level.")
    assert window.stack.currentIndex() == 2
    assert "100 degrees Celsius" in window.fact_check_view.claim_input.toPlainText()
    window.close()


def test_settings_widget_interactions(tmp_path, monkeypatch):
    """Verify SettingsWidget saves credentials and runs mocked connection test."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_DummyTestKey")
    get_qapp()

    settings = SettingsWidget()
    settings.api_input.setText("AIza_NewKey")
    with patch.object(QMessageBox, "information"):
        settings.save_api_key()

    with patch.object(
        GeminiProvider,
        "diagnose_connection",
        return_value=(True, "Connected successfully", {}),
    ):
        thread = TestConnectionThread(api_key="AIza_NewKey", model="gemini-3.8-flash")
        results = []
        thread.result.connect(lambda ok, msg: results.append((ok, msg)))
        thread.run()

    assert len(results) == 1
    assert results[0][0] is True


def test_tutorial_dialog_navigation():
    """Verify TutorialDialog steps through all 5 student workflow slides."""
    get_qapp()
    dlg = TutorialDialog()
    assert len(dlg.STEPS) == 5
    assert dlg.current_step == 0
    dlg._next_step()
    assert dlg.current_step == 1
    dlg._prev_step()
    assert dlg.current_step == 0
    dlg.close()


def test_main_entry_point(monkeypatch):
    """Verify main() sets up environment, styling, and launches window."""
    from app.main import main

    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    monkeypatch.setattr(MainWindow, "show", lambda self: None)

    with patch("sys.exit") as mock_exit:
        main()
        assert mock_exit.called


def test_onboarding_and_chat_composer(tmp_path, monkeypatch):
    """Verify OnboardingDialog, ChatComposer Enter/Shift+Enter, and starter chips."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from app.core.config import is_onboarding_needed
    from app.ui.components.onboarding import OnboardingDialog

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("ONBOARDING_COMPLETED", raising=False)
    assert is_onboarding_needed() is True

    get_qapp()
    onboard = OnboardingDialog()
    onboard._next_step()
    assert onboard.stack.currentIndex() == 1
    onboard._on_skip()
    assert is_onboarding_needed() is False

    win = MainWindow()
    chat = win.chat_view
    assert len(chat.starter_buttons) == 4
    chat._use_starter("Explain QUIC handshake")
    assert "QUIC" in chat.chat_input.toPlainText()

    submitted = []
    chat.chat_input.submit_requested.disconnect()
    chat.chat_input.submit_requested.connect(lambda: submitted.append(True))
    ev_shift = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    chat.chat_input.keyPressEvent(ev_shift)
    assert submitted == []

    ev_enter = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
    chat.chat_input.keyPressEvent(ev_enter)
    assert submitted == [True]
    win.close()
