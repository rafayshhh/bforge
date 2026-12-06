"""Reusable Groq Voice-to-Prompt microphone capture & transcription button."""

import io
import struct
from typing import Optional

from PySide6.QtCore import QBuffer, QIODevice, QThread, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
from PySide6.QtWidgets import QMessageBox, QPushButton

from app.core.config import get_groq_api_key, get_groq_stt_model
from app.providers.groq_stt import GroqSTTProvider


def build_wav_bytes(pcm_bytes: bytes, sample_rate: int = 16000, channels: int = 1, bits_per_sample: int = 16) -> bytes:
    """Wraps raw little-endian PCM bytes in a standard RIFF/WAV header."""
    byte_rate = sample_rate * channels * (bits_per_sample // 8)
    block_align = channels * (bits_per_sample // 8)
    data_size = len(pcm_bytes)
    buf = io.BytesIO()
    buf.write(b"RIFF")
    buf.write(struct.pack("<I", 36 + data_size))
    buf.write(b"WAVEfmt ")
    buf.write(struct.pack("<IHHIIHH", 16, 1, channels, sample_rate, byte_rate, block_align, bits_per_sample))
    buf.write(b"data")
    buf.write(struct.pack("<I", data_size))
    buf.write(pcm_bytes)
    return buf.getvalue()


class SpeechToTextThread(QThread):
    """Background worker transcribing recorded WAV audio via GroqSTTProvider."""

    finished_stt = Signal(bool, str, str)

    def __init__(self, wav_bytes: bytes, api_key: str, model: str):
        super().__init__()
        self.wav_bytes = wav_bytes
        self.api_key = api_key
        self.model = model

    def run(self):
        try:
            provider = GroqSTTProvider(api_key=self.api_key, model=self.model)
            text = provider.transcribe_audio(self.wav_bytes, filename="voice_prompt.wav")
            self.finished_stt.emit(True, text, "")
        except Exception as e:
            self.finished_stt.emit(False, "", str(e))


class VoiceMicButton(QPushButton):
    """Toggleable microphone button that records voice and emits transcribed prompt text."""

    transcription_ready = Signal(str)
    status_changed = Signal(str)

    def __init__(self, parent=None, label: str = "Voice"):
        super().__init__(label, parent)
        self._base_label = label
        self._is_recording = False
        self._audio_source: Optional[QAudioSource] = None
        self._audio_buffer: Optional[QBuffer] = None
        self._stt_thread: Optional[SpeechToTextThread] = None

        self.setObjectName("voiceMicBtn")
        self.setCheckable(True)
        self.setFixedHeight(34)
        self.setToolTip("Click to dictate a prompt with your microphone (Groq Whisper STT)")
        self.clicked.connect(self._on_clicked)

    def _on_clicked(self, checked: bool) -> None:
        if checked:
            self._start_recording()
        else:
            self._stop_and_transcribe()

    def _start_recording(self) -> None:
        api_key = get_groq_api_key()
        if not api_key:
            self.setChecked(False)
            QMessageBox.information(
                self,
                "Groq API Key Required",
                "Please add your Groq API key (GROQ_API_KEY) in Settings to use Voice Input.",
            )
            return

        device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            self.setChecked(False)
            QMessageBox.warning(
                self,
                "No Microphone Found",
                "No audio input device was detected on this system.",
            )
            return

        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)

        if not device.isFormatSupported(fmt):
            fmt = device.preferredFormat()

        self._fmt = fmt
        self._audio_buffer = QBuffer()
        self._audio_buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        self._audio_source = QAudioSource(device, fmt, self)
        self._audio_source.start(self._audio_buffer)

        self._is_recording = True
        self.setText("Stop ●")
        self.status_changed.emit("Listening... click Stop when finished.")

    def _stop_and_transcribe(self) -> None:
        self._is_recording = False
        pcm_data = b""
        if self._audio_source is not None:
            self._audio_source.stop()
            self._audio_source.deleteLater()
            self._audio_source = None
        if self._audio_buffer is not None:
            self._audio_buffer.close()
            pcm_data = bytes(self._audio_buffer.data())
            self._audio_buffer.deleteLater()
            self._audio_buffer = None

        if len(pcm_data) < 800:
            self.setText(self._base_label)
            self.status_changed.emit("Recording too short.")
            return

        sample_rate = getattr(self, "_fmt", None).sampleRate() if hasattr(self, "_fmt") else 16000
        channels = getattr(self, "_fmt", None).channelCount() if hasattr(self, "_fmt") else 1
        wav_bytes = build_wav_bytes(pcm_data, sample_rate=sample_rate, channels=channels, bits_per_sample=16)

        self.setEnabled(False)
        self.setText("Transcribing...")
        self.status_changed.emit("Transcribing voice prompt via Groq Whisper...")

        self._stt_thread = SpeechToTextThread(
            wav_bytes=wav_bytes,
            api_key=get_groq_api_key(),
            model=get_groq_stt_model(),
        )
        self._stt_thread.finished_stt.connect(self._on_stt_finished)
        self._stt_thread.start()

    def _on_stt_finished(self, success: bool, text: str, error: str) -> None:
        self.setEnabled(True)
        self.setChecked(False)
        self.setText(self._base_label)
        if success and text:
            self.status_changed.emit("Voice prompt transcribed.")
            self.transcription_ready.emit(text)
        else:
            self.status_changed.emit(f"Voice error: {error}")
            QMessageBox.warning(self, "Voice Input Error", error or "Could not transcribe audio.")

    def cleanup(self) -> None:
        if self._audio_source is not None:
            self._audio_source.stop()
            self._audio_source = None
        if self._stt_thread and self._stt_thread.isRunning():
            self._stt_thread.wait(1500)
