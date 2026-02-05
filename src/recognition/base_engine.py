"""Base interface for speech recognition engines.

This module defines the abstract base class for all recognition engines,
ensuring consistent API across different implementations.
"""

from abc import ABC, abstractmethod

import numpy as np


class BaseRecognitionEngine(ABC):
    """Abstract base class for speech recognition engines.

    All recognition engines (faster-whisper, openai-whisper, etc.)
    must implement this interface for consistent usage.
    """

    @abstractmethod
    def __init__(
        self,
        model_name: str,
        device: str = "cuda",
        language: str | None = None,
        **kwargs,
    ):
        """Initialize recognition engine.

        Args:
            model_name: Name of the model to use.
            device: Compute device ('cuda' or 'cpu').
            language: Primary language for recognition (ISO code).
            **kwargs: Additional engine-specific parameters.
        """
        pass

    @abstractmethod
    def transcribe(self, audio: np.ndarray, language: str | None = None) -> str:
        """Transcribe audio to text.

        Args:
            audio: Audio data as numpy array (float32, mono, 16kHz recommended).
            language: Override language for this transcription.

        Returns:
            Transcribed text.

        Raises:
            RuntimeError: If transcription fails.
        """
        pass

    @abstractmethod
    def is_ready(self) -> bool:
        """Check if engine is ready for transcription.

        Returns:
            True if engine is initialized and ready, False otherwise.
        """
        pass

    @abstractmethod
    def unload(self) -> None:
        """Unload model from memory.

        Frees up GPU/CPU memory occupied by the model.
        """
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Get current model name."""
        pass

    @property
    @abstractmethod
    def device(self) -> str:
        """Get current compute device."""
        pass

    @property
    @abstractmethod
    def language(self) -> str | None:
        """Get current language setting."""
        pass
