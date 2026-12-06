"""Reusable Groq TTS voice playback bar for Writing Studio and Research Chat."""

import os
import tempfile
from typing import Optional

from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
)

from app.core.config import get_groq_api_key, get_groq_tts_model, get_groq_tts_voice
from app.providers.groq_tts import GroqTTSProvider
from app.ui.theme import get_palette, BG_PANEL, BORDER_DEFAULT, ERROR, SUCCESS, TEXT_MUTED, TEXT_SECONDARY


class SpeechSynthThread(QThread):
    """Background worker that synthesizes speech audio via GroqTTSProvider."""

    finished_synth = Signal(bool, bytes, str)

    def __init__(self, text: str, voice: str, model: str, api_key: str):
        super().__init__()
        self.text = text
        self.voice = voice
        self.model = model
        self.api_key = api_key

    def run(self):
        try:
            provider = GroqTTSProvider(api_key=self.api_key, model=self.model, voice=self.voice)
            audio_bytes = provider.synthesize(self.text, voice=self.voice, model=self.model)
            self.finished_synth.emit(True, audio_bytes, "")
        except Exception as e:
            self.finished_synth.emit(False, b"", str(e))


class VoiceBar(QFrame):
    """Compact inline voice synthesis and playback bar powered by Groq TTS."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("voiceBar")
        self.setStyleSheet(f"""
            #voiceBar {{
                background-color: {BG_PANEL};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: 6px;
            }}
            #voiceBar QLabel {{
                background-color: transparent;
                border: none;
            }}
        """)

        self._audio_bytes: bytes = b""
        self._temp_file: Optional[str] = None
        self._synth_thread: Optional[SpeechSynthThread] = None

        self._player: Optional[QMediaPlayer] = None
        self._audio_output: Optional[QAudioOutput] = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        lbl_v = QLabel("Voice (Groq TTS):")
        lbl_v.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600;")
        layout.addWidget(lbl_v)

        self.voice_combo = QComboBox()
        self.voice_combo.setFixedHeight(26)
        for v in GroqTTSProvider.ALL_VOICES:
            self.voice_combo.addItem(v.capitalize(), v)
        saved_voice = get_groq_tts_voice().lower()
        idx = self.voice_combo.findData(saved_voice)
        if idx >= 0:
            self.voice_combo.setCurrentIndex(idx)
        layout.addWidget(self.voice_combo)

        self.btn_pause_resume = QPushButton("Pause")
        self.btn_pause_resume.setObjectName("ghostBtn")
        self.btn_pause_resume.setFixedHeight(26)
        self.btn_pause_resume.setEnabled(False)
        self.btn_pause_resume.clicked.connect(self.toggle_pause_resume)
        layout.addWidget(self.btn_pause_resume)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("ghostBtn")
        self.btn_stop.setFixedHeight(26)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop)
        layout.addWidget(self.btn_stop)

        self.btn_save_audio = QPushButton("Save Audio")
        self.btn_save_audio.setObjectName("ghostBtn")
        self.btn_save_audio.setFixedHeight(26)
        self.btn_save_audio.setEnabled(False)
        self.btn_save_audio.clicked.connect(self.save_audio)
        layout.addWidget(self.btn_save_audio)

        self.lbl_status = QLabel("Ready to speak.")
        self.lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        layout.addWidget(self.lbl_status, 1)

        self.hide()

    def speak_text(self, text: str) -> None:
        """Synthesizes and plays the provided text using Groq TTS."""
        api_key = get_groq_api_key()
        if not api_key:
            QMessageBox.warning(
                self,
                "Groq API Key Required",
                "Please configure your GROQ_API_KEY in Settings to use Voice Speaking.",
            )
            return

        if not (text or "").strip():
            QMessageBox.information(self, "Nothing to Speak", "There is no text to read aloud.")
            return

        self.stop()
        self.show()
        voice = str(self.voice_combo.currentData() or get_groq_tts_voice())
        model = get_groq_tts_model()
        self.lbl_status.setText(f"Synthesizing speech with Groq ({voice})...")
        self.lbl_status.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")

        self._synth_thread = SpeechSynthThread(text=text, voice=voice, model=model, api_key=api_key)
        self._synth_thread.finished_synth.connect(self._on_synth_finished)
        self._synth_thread.start()

    def _ensure_player(self) -> QMediaPlayer:
        if self._player is None:
            self._player = QMediaPlayer(self)
            self._audio_output = QAudioOutput(self)
            self._audio_output.setVolume(1.0)
            self._player.setAudioOutput(self._audio_output)
            self._player.playbackStateChanged.connect(self._on_playback_state_changed)
        return self._player

    def _on_synth_finished(self, success: bool, audio_bytes: bytes, error: str) -> None:
        if not success or not audio_bytes:
            self.lbl_status.setText(f"Speech error: {error}")
            self.lbl_status.setStyleSheet(f"color: {ERROR}; font-size: 12px;")
            return

        self._audio_bytes = audio_bytes
        self._cleanup_temp_file()
        fd, tmp_path = tempfile.mkstemp(prefix="bforge_tts_", suffix=".wav")
        os.close(fd)
        with open(tmp_path, "wb") as f:
            f.write(audio_bytes)
        self._temp_file = tmp_path

        player = self._ensure_player()
        player.setSource(QUrl.fromLocalFile(tmp_path))
        player.play()
        self.btn_pause_resume.setEnabled(True)
        self.btn_pause_resume.setText("Pause")
        self.btn_stop.setEnabled(True)
        self.btn_save_audio.setEnabled(True)
        self.lbl_status.setText("Speaking...")
        self.lbl_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: 500;")

    def _on_playback_state_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        if state == QMediaPlayer.PlaybackState.StoppedState and self._audio_bytes:
            self.btn_pause_resume.setEnabled(False)
            self.btn_pause_resume.setText("Pause")
            self.btn_stop.setEnabled(False)
            self.lbl_status.setText("Finished speaking.")
            self.lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")

    def toggle_pause_resume(self) -> None:
        if self._player is None:
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
            self.btn_pause_resume.setText("Resume")
            self.lbl_status.setText("Paused.")
        elif self._player.playbackState() == QMediaPlayer.PlaybackState.PausedState:
            self._player.play()
            self.btn_pause_resume.setText("Pause")
            self.lbl_status.setText("Speaking...")

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()
        self.btn_pause_resume.setEnabled(False)
        self.btn_pause_resume.setText("Pause")
        self.btn_stop.setEnabled(False)

    def save_audio(self) -> None:
        if not self._audio_bytes:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Spoken Audio", "bforge_speech.wav", "WAV Audio (*.wav)")
        if path:
            with open(path, "wb") as f:
                f.write(self._audio_bytes)
            self.lbl_status.setText(f"Saved audio to {os.path.basename(path)}")

    def _cleanup_temp_file(self) -> None:
        if self._temp_file and os.path.exists(self._temp_file):
            try:
                os.remove(self._temp_file)
            except OSError:
                pass
            self._temp_file = None

    def refresh_theme(self) -> None:
        """Reapplies active theme colors to VoiceBar."""
        p = get_palette()
        self.setStyleSheet(f"""
            #voiceBar {{
                background-color: {p['BG_PANEL']};
                border: 1px solid {p['BORDER_DEFAULT']};
                border-radius: 6px;
            }}
            #voiceBar QLabel {{
                background-color: transparent;
                border: none;
            }}
        """)
        self.lbl_status.setStyleSheet(f"color: {p['TEXT_MUTED']}; font-size: 11px;")

    def cleanup(self) -> None:
        self.stop()
        if self._synth_thread and self._synth_thread.isRunning():
            self._synth_thread.wait(1500)
        self._cleanup_temp_file()
