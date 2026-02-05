"""Tests for model manager module."""

import pytest

from src.recognition.model_manager import ModelManager


class TestModelManager:
    """Test cases for ModelManager class."""

    def test_init(self, tmp_path):
        """Test initialization."""
        manager = ModelManager(tmp_path / "models")
        assert manager.model_dir.exists()

    def test_default_model_dir(self):
        """Test default model directory."""
        manager = ModelManager()
        assert manager.model_dir.exists()

    def test_get_model_path_faster_whisper(self, tmp_path):
        """Test getting model path for faster-whisper."""
        manager = ModelManager(tmp_path / "models")

        # Should return Hugging Face model ID for automatic download
        path = manager.get_model_path("base", engine="faster-whisper")
        assert "faster-whisper" in path.lower()

    def test_get_model_path_whisper(self):
        """Test getting model path for openai-whisper."""
        manager = ModelManager()

        # Should return model name directly
        path = manager.get_model_path("base", engine="whisper")
        assert path == "base"

    def test_invalid_model_name(self):
        """Test handling of invalid model name."""
        manager = ModelManager()

        with pytest.raises(ValueError, match="Invalid model name"):
            manager.get_model_path("nonexistent", engine="faster-whisper")

    def test_invalid_engine(self):
        """Test handling of invalid engine."""
        manager = ModelManager()

        with pytest.raises(ValueError, match="Unknown engine"):
            manager.get_model_path("base", engine="invalid")

    def test_is_model_available(self, tmp_path):
        """Test checking model availability."""
        manager = ModelManager(tmp_path / "models")

        # Model should not be available initially
        assert manager.is_model_available("base") is False

        # Create fake model directory
        model_dir = tmp_path / "models" / "faster-whisper-base"
        model_dir.mkdir(parents=True)

        # Now should be available
        assert manager.is_model_available("base") is True

    def test_get_available_models(self):
        """Test getting list of available models."""
        manager = ModelManager()

        models = manager.get_available_models("faster-whisper")
        assert isinstance(models, list)
        assert "tiny" in models
        assert "base" in models
        assert "large-v3" in models

    def test_estimate_model_size(self):
        """Test estimating model size."""
        manager = ModelManager()

        size = manager.estimate_model_size("tiny")
        assert "MB" in size or "GB" in size

        size = manager.estimate_model_size("large-v3")
        assert "GB" in size

    def test_cleanup_old_models(self, tmp_path):
        """Test cleaning up old models."""
        manager = ModelManager(tmp_path / "models")

        # Create multiple model directories
        for i in range(5):
            model_dir = tmp_path / "models" / f"model_{i}"
            model_dir.mkdir(parents=True)
            (model_dir / "test.txt").write_text("test")

        # Cleanup keeping only 2 latest
        manager.cleanup_old_models(keep_latest=2)

        # Should have exactly 2 directories left
        remaining = list((tmp_path / "models").iterdir())
        assert len(remaining) == 2
