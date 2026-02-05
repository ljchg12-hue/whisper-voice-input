"""Faster-Whisper recognition engine implementation.

This module implements the BaseRecognitionEngine interface using
the faster-whisper library for efficient speech recognition.
"""


import numpy as np
from faster_whisper import WhisperModel
from loguru import logger

from src.recognition.base_engine import BaseRecognitionEngine
from src.recognition.model_manager import ModelManager


class FasterWhisperEngine(BaseRecognitionEngine):
    """Faster-Whisper implementation of speech recognition.

    Uses faster-whisper library with CTranslate2 for optimized inference.
    Supports CUDA acceleration and various compute types.
    """

    def __init__(
        self,
        model_name: str,
        device: str = "cuda",
        compute_type: str = "float16",
        language: str | None = None,
        beam_size: int = 5,
        vad_filter: bool = True,
        model_dir: str | None = None,
        **kwargs,
    ):
        """Initialize Faster-Whisper engine.

        Args:
            model_name: Model size (tiny, base, small, medium, large-v3).
            device: Compute device ('cuda' or 'cpu').
            compute_type: Compute precision ('float16', 'int8', 'float32').
            language: Primary language for recognition (ISO code).
            beam_size: Beam size for decoding (higher = more accurate, slower).
            vad_filter: Enable VAD filter to remove silence.
            model_dir: Directory for storing models.
            **kwargs: Additional parameters passed to WhisperModel.
        """
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._language = language
        self._beam_size = beam_size
        self._vad_filter = vad_filter
        self._model: WhisperModel | None = None
        self._is_ready = False

        # Adjust compute type based on device
        if device == "cpu" and compute_type in ["float16", "int8"]:
            logger.warning(f"Compute type '{compute_type}' not optimal for CPU, using 'float32'")
            self._compute_type = "float32"

        # Initialize model manager
        self._model_manager = ModelManager(model_dir)

        # Load model
        self._load_model()

    def _load_model(self) -> None:
        """Load Whisper model.

        Raises:
            RuntimeError: If model loading fails.
        """
        try:
            model_path = self._model_manager.get_model_path(
                self._model_name, engine="faster-whisper"
            )

            logger.info(
                f"Loading faster-whisper model: {self._model_name} "
                f"(device: {self._device}, compute_type: {self._compute_type})"
            )

            self._model = WhisperModel(
                model_path,
                device=self._device,
                compute_type=self._compute_type,
                download_root=str(self._model_manager.model_dir),
            )

            self._is_ready = True
            logger.info(f"Model loaded successfully: {self._model_name}")

        except Exception as e:
            logger.error(f"Failed to load model '{self._model_name}': {e}")
            self._is_ready = False
            raise RuntimeError(f"Failed to load model: {e}") from e

    def transcribe(self, audio: np.ndarray, language: str | None = None) -> str:
        """Transcribe audio to text.

        Args:
            audio: Audio data as numpy array (float32, mono).
            language: Override language for this transcription.

        Returns:
            Transcribed text.

        Raises:
            RuntimeError: If transcription fails or model not ready.
        """
        if not self.is_ready():
            raise RuntimeError("Model not ready for transcription")

        if audio is None or len(audio) == 0:
            logger.warning("Empty audio provided for transcription")
            return ""

        try:
            # Use provided language or fall back to configured language
            lang = language or self._language

            # Transcribe with faster-whisper
            segments, info = self._model.transcribe(
                audio,
                language=lang,
                beam_size=self._beam_size,
                vad_filter=self._vad_filter,
            )

            # Combine all segments into final text
            text = " ".join([segment.text for segment in segments])

            logger.debug(
                f"Transcription complete: {len(text)} chars, "
                f"detected language: {info.language}, "
                f"confidence: {info.language_probability:.2f}"
            )

            return text.strip()

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise RuntimeError(f"Transcription failed: {e}") from e

    def is_ready(self) -> bool:
        """Check if engine is ready for transcription.

        Returns:
            True if model is loaded and ready, False otherwise.
        """
        return self._is_ready and self._model is not None

    def unload(self) -> None:
        """Unload model from memory.

        Frees up GPU/CPU memory occupied by the model.
        """
        if self._model is not None:
            logger.info("Unloading model from memory")
            del self._model
            self._model = None
            self._is_ready = False

            # Force garbage collection for GPU memory
            import gc

            gc.collect()

            # Clear CUDA cache if using GPU
            if self._device == "cuda":
                try:
                    import torch

                    torch.cuda.empty_cache()
                    logger.debug("CUDA cache cleared")
                except ImportError:
                    pass

    @property
    def model_name(self) -> str:
        """Get current model name."""
        return self._model_name

    @property
    def device(self) -> str:
        """Get current compute device."""
        return self._device

    @property
    def language(self) -> str | None:
        """Get current language setting."""
        return self._language

    @property
    def compute_type(self) -> str:
        """Get current compute type."""
        return self._compute_type

    def __repr__(self) -> str:
        """String representation of engine."""
        return (
            f"FasterWhisperEngine(model={self._model_name}, "
            f"device={self._device}, compute_type={self._compute_type}, "
            f"language={self._language}, ready={self._is_ready})"
        )
