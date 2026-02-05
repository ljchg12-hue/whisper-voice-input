"""Tests for configuration module."""

from pathlib import Path

import yaml

from src.config import Config, load_config


class TestConfig:
    """Test cases for Config class."""

    def test_default_config(self):
        """Test default configuration values."""
        config = Config()

        assert config.language == "ko"
        assert config.sample_rate == 16000
        assert config.channels == 1
        assert config.recognition_engine == "faster-whisper"
        assert config.model_name == "base"
        assert config.device in ["cuda", "cpu"]

    def test_load_from_file(self, tmp_path):
        """Test loading configuration from YAML file."""
        config_data = {
            "general": {"language": "en", "log_level": "DEBUG"},
            "audio": {"sample_rate": 22050, "vad_threshold": 0.3},
            "recognition": {"model": "small", "device": "cpu"},
        }

        config_file = tmp_path / "test_config.yaml"
        with open(config_file, "w") as f:
            yaml.dump(config_data, f)

        config = Config(config_file)

        assert config.language == "en"
        assert config.log_level == "DEBUG"
        assert config.sample_rate == 22050
        assert config.vad_threshold == 0.3
        assert config.model_name == "small"
        assert config.device == "cpu"

    def test_invalid_yaml(self, tmp_path):
        """Test handling of invalid YAML file."""
        config_file = tmp_path / "invalid.yaml"
        config_file.write_text("invalid: yaml: content: [")

        # Should fall back to defaults
        config = Config(config_file)
        assert config.language == "ko"

    def test_missing_file(self):
        """Test handling of missing configuration file."""
        config = Config(Path("/nonexistent/config.yaml"))
        assert config.language == "ko"  # Should use defaults

    def test_get_method(self):
        """Test get method for retrieving values."""
        config = Config()

        assert config.get("audio", "sample_rate") == 16000
        assert config.get("audio", "nonexistent", default="test") == "test"
        assert config.get("nonexistent", "key", default=42) == 42

    def test_get_section(self):
        """Test getting entire configuration section."""
        config = Config()

        audio_config = config.get_section("audio")
        assert isinstance(audio_config, dict)
        assert "sample_rate" in audio_config
        assert audio_config["sample_rate"] == 16000

    def test_validate_success(self, tmp_path):
        """Test successful configuration validation."""
        config = Config()
        config._config["recognition"]["model_dir"] = str(tmp_path / "models")

        assert config.validate() is True

    def test_validate_invalid_vad(self):
        """Test validation with invalid VAD threshold."""
        config = Config()
        config._config["audio"]["vad_threshold"] = 1.5  # Invalid

        assert config.validate() is False

    def test_path_expansion(self, tmp_path):
        """Test path expansion for ~ and environment variables."""
        config_data = {
            "recognition": {"model_dir": "~/.local/share/models"},
            "general": {"log_file": "~/logs/app.log"},
        }

        config_file = tmp_path / "path_test.yaml"
        with open(config_file, "w") as f:
            yaml.dump(config_data, f)

        config = Config(config_file)

        # Paths should be expanded
        assert "~" not in config.model_dir
        assert config.model_dir.startswith("/")

    def test_load_config_function(self):
        """Test load_config convenience function."""
        config = load_config()
        assert isinstance(config, Config)
        assert config.language in ["ko", "en", "ja"]

    def test_properties(self):
        """Test configuration properties."""
        config = Config()

        # Test all properties exist and return expected types
        assert isinstance(config.language, str)
        assert isinstance(config.log_level, str)
        assert isinstance(config.sample_rate, int)
        assert isinstance(config.channels, int)
        assert isinstance(config.vad_threshold, float)
        assert isinstance(config.min_duration, float)
        assert isinstance(config.max_duration, float)
        assert isinstance(config.recognition_engine, str)
        assert isinstance(config.model_name, str)
        assert isinstance(config.device, str)
        assert isinstance(config.input_method, str)
        assert isinstance(config.typing_delay, float)
        assert isinstance(config.trigger_hotkey, str)
