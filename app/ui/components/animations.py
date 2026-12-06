"""Reusable Qt animations, thinking indicators, and toast feedback components for BForge."""

from typing import Optional
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from app.ui.theme import get_palette


def fade_in_widget(widget: Optional[QWidget], duration: int = 180) -> None:
    """Applies a smooth opacity fade-in animation to a widget."""
    if widget is None:
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _cleanup() -> None:
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)

    anim.finished.connect(_cleanup)
    widget._fade_anim = anim  # keep reference alive during animation
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


class AnimatedThinkingPill(QFrame):
    """Compact animated status pill showing pulsing dots while AI/search tasks run."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("thinkingPill")
        self._base_text = "Searching & synthesizing"
        self._dot_phase = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 5, 12, 5)
        layout.setSpacing(8)

        self._dot = QLabel("●")
        self._dot.setFixedWidth(12)
        layout.addWidget(self._dot)

        self._label = QLabel(self._base_text)
        layout.addWidget(self._label)

        self._timer = QTimer(self)
        self._timer.setInterval(360)
        self._timer.timeout.connect(self._tick)

        self.refresh_theme()
        self.hide()

    def start(self, message: str = "Searching live sources & synthesizing") -> None:
        """Starts the pulsing animation with the given status text."""
        self._base_text = message.rstrip(".")
        self._dot_phase = 0
        self._tick()
        self.show()
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        """Stops the animation and hides the pill."""
        self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        p = get_palette()
        self._dot_phase = (self._dot_phase + 1) % 4
        dots = "." * self._dot_phase
        self._label.setText(f"{self._base_text}{dots}")
        dot_color = p["ACCENT"] if self._dot_phase % 2 == 0 else p["NAVY_INK"]
        self._dot.setStyleSheet(f"color: {dot_color}; font-size: 11px; border: none; background: transparent;")

    def refresh_theme(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"""
            #thinkingPill {{
                background-color: {p['INFO_BG']};
                border: 1px solid {p['INFO_BORDER']};
                border-radius: 12px;
            }}
            #thinkingPill QLabel {{
                color: {p['TEXT_SECONDARY']};
                font-size: 12px;
                font-weight: 500;
                border: none;
                background: transparent;
            }}
        """)


class ToastBanner(QLabel):
    """Non-blocking animated pill for quick confirmation feedback (Copied, Saved, etc.)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(28)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        self.refresh_theme()
        self.hide()

    def show_toast(self, text: str, duration_ms: int = 2200) -> None:
        """Displays the toast message with a smooth fade-in and auto-hides."""
        self.setText(f"  {text}  ")
        self.show()
        fade_in_widget(self, duration=150)
        self._hide_timer.start(duration_ms)

    def refresh_theme(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {p['SUCCESS_BG']};
                color: {p['SUCCESS']};
                border: 1px solid {p['SUCCESS_BORDER']};
                border-radius: 14px;
                padding: 2px 12px;
                font-size: 11px;
                font-weight: 600;
            }}
        """)
