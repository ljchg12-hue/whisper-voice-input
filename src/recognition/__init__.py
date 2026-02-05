"""Speech recognition module."""

from src.recognition.base_engine import BaseRecognitionEngine
from src.recognition.faster_whisper_engine import FasterWhisperEngine

__all__ = ["BaseRecognitionEngine", "FasterWhisperEngine"]
