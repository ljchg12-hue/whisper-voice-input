"""Model manager for downloading and managing Whisper models.

This module handles model downloading, caching, and loading for
different Whisper implementations (faster-whisper, openai-whisper).
"""

from pathlib import Path

from loguru import logger


class ModelManager:
    """Manages Whisper model downloads and caching.

    Handles model downloads from Hugging Face, local caching,
    and model path resolution for different Whisper implementations.
    """

    # Faster-Whisper models (Hugging Face format)
    FASTER_WHISPER_MODELS = {
        "tiny": "Systran/faster-whisper-tiny",
        "tiny.en": "Systran/faster-whisper-tiny.en",
        "base": "Systran/faster-whisper-base",
        "base.en": "Systran/faster-whisper-base.en",
        "small": "Systran/faster-whisper-small",
        "small.en": "Systran/faster-whisper-small.en",
        "medium": "Systran/faster-whisper-medium",
        "medium.en": "Systran/faster-whisper-medium.en",
        "large-v1": "Systran/faster-whisper-large-v1",
        "large-v2": "Systran/faster-whisper-large-v2",
        "large-v3": "Systran/faster-whisper-large-v3",
    }

    def __init__(self, model_dir: Path | str | None = None):
        """Initialize model manager.

        Args:
            model_dir: Directory for storing models. If None, uses default.
        """
        if model_dir is None:
            self.model_dir = Path.home() / ".local" / "share" / "voice-input" / "models"
        else:
            self.model_dir = Path(model_dir).expanduser()
        self._ensure_model_dir()

    def _ensure_model_dir(self) -> None:
        """Ensure model directory exists."""
        try:
            self.model_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Model directory: {self.model_dir}")
        except Exception as e:
            logger.error(f"Failed to create model directory: {e}")
            raise

    def get_model_path(self, model_name: str, engine: str = "faster-whisper") -> str:
        """Get model path or identifier for loading.

        Args:
            model_name: Model name (e.g., 'base', 'large-v3').
            engine: Engine type ('faster-whisper' or 'whisper').

        Returns:
            Model path or identifier for the specified engine.

        Raises:
            ValueError: If model name is invalid.
        """
        if engine == "faster-whisper":
            return self._get_faster_whisper_path(model_name)
        elif engine == "whisper":
            # OpenAI Whisper uses model names directly
            return model_name
        else:
            raise ValueError(f"Unknown engine: {engine}")

    def _get_faster_whisper_path(self, model_name: str) -> str:
        """Get path for faster-whisper model.

        For faster-whisper, we return the Hugging Face model ID,
        which it will download automatically on first use.

        Args:
            model_name: Model name (e.g., 'base', 'large-v3').

        Returns:
            Hugging Face model ID or local path.

        Raises:
            ValueError: If model name is invalid.
        """
        if model_name not in self.FASTER_WHISPER_MODELS:
            valid_models = ", ".join(self.FASTER_WHISPER_MODELS.keys())
            raise ValueError(f"Invalid model name '{model_name}'. Valid models: {valid_models}")

        # Check if model exists locally
        local_path = self.model_dir / f"faster-whisper-{model_name}"
        if local_path.exists():
            logger.info(f"Using local model: {local_path}")
            return str(local_path)

        # Return Hugging Face model ID for automatic download
        hf_model_id = self.FASTER_WHISPER_MODELS[model_name]
        logger.info(f"Model will be downloaded from Hugging Face: {hf_model_id}")
        return hf_model_id

    def is_model_available(self, model_name: str, engine: str = "faster-whisper") -> bool:
        """Check if model is available locally.

        Args:
            model_name: Model name.
            engine: Engine type.

        Returns:
            True if model is available locally, False otherwise.
        """
        if engine == "faster-whisper":
            local_path = self.model_dir / f"faster-whisper-{model_name}"
            return local_path.exists()
        else:
            # For OpenAI Whisper, check if model is in cache
            # Models are cached in ~/.cache/whisper/
            cache_dir = Path.home() / ".cache" / "whisper"
            return (cache_dir / f"{model_name}.pt").exists()

    def get_available_models(self, engine: str = "faster-whisper") -> list[str]:
        """Get list of available models for engine.

        Args:
            engine: Engine type.

        Returns:
            List of available model names.
        """
        if engine == "faster-whisper":
            return list(self.FASTER_WHISPER_MODELS.keys())
        else:
            return ["tiny", "base", "small", "medium", "large", "large-v2", "large-v3"]

    def estimate_model_size(self, model_name: str) -> str:
        """Estimate model download size.

        Args:
            model_name: Model name.

        Returns:
            Human-readable size estimate.
        """
        # Approximate sizes for faster-whisper models
        sizes = {
            "tiny": "75 MB",
            "tiny.en": "75 MB",
            "base": "145 MB",
            "base.en": "145 MB",
            "small": "466 MB",
            "small.en": "466 MB",
            "medium": "1.5 GB",
            "medium.en": "1.5 GB",
            "large-v1": "3.0 GB",
            "large-v2": "3.0 GB",
            "large-v3": "3.0 GB",
        }
        return sizes.get(model_name, "Unknown")

    def cleanup_old_models(self, keep_latest: int = 2) -> None:
        """Remove old model versions to save space.

        Args:
            keep_latest: Number of latest models to keep.
        """
        try:
            model_dirs = sorted(
                [d for d in self.model_dir.iterdir() if d.is_dir()],
                key=lambda x: x.stat().st_mtime,
                reverse=True,
            )

            if len(model_dirs) > keep_latest:
                for old_model in model_dirs[keep_latest:]:
                    logger.info(f"Removing old model: {old_model}")
                    import shutil

                    shutil.rmtree(old_model)
        except Exception as e:
            logger.error(f"Failed to cleanup old models: {e}")
