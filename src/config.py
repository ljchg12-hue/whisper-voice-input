"""Configuration management for Voice Input Assistant.

This module handles loading, validating, and providing configuration
settings from YAML files with sensible defaults.
"""

import os
from pathlib import Path
from typing import Any

import yaml
from loguru import logger


class Config:
    """Configuration manager for Voice Input Assistant.

    Loads configuration from YAML file with fallback to defaults.
    Supports environment variable expansion and path resolution.
    """

    DEFAULT_CONFIG_PATH = Path.home() / ".config" / "voice-input" / "config.yaml"
    DEFAULT_MODEL_DIR = Path.home() / ".local" / "share" / "voice-input" / "models"
    DEFAULT_LOG_DIR = Path.home() / ".local" / "share" / "voice-input" / "logs"

    # Default configuration values
    DEFAULTS = {
        "general": {
            "language": "ko",
            "log_level": "INFO",
            "log_file": str(DEFAULT_LOG_DIR / "app.log"),
        },
        "audio": {
            "sample_rate": 16000,
            "channels": 1,
            "chunk_size": 1024,
            "device_index": None,
            "vad_threshold": 0.5,
            "min_duration": 0.5,
            "max_duration": 30,
        },
        "recognition": {
            "engine": "faster-whisper",
            "model": "base",
            "device": "cuda",
            "compute_type": "float16",
            "beam_size": 5,
            "vad_filter": True,
            "model_dir": str(DEFAULT_MODEL_DIR),
        },
        "input": {
            "method": "keyboard",
            "backend": "ydotool",
            "typing_delay": 0.01,
            "auto_paste": True,
        },
        "hotkeys": {
            "trigger": "ctrl+shift+space",
            "toggle": "ctrl+shift+t",
            "stop": "ctrl+shift+x",
        },
    }

    def __init__(self, config_path: Path | None = None):
        """Initialize configuration.

        Args:
            config_path: Path to configuration file. If None, uses default location.
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: dict[str, Any] = {}
        self._load_config()

    def _load_config(self) -> None:
        """Load configuration from file with fallback to defaults."""
        # Start with defaults
        self._config = self._deep_merge(self.DEFAULTS, {})

        # Try to load from file
        if self.config_path.exists():
            try:
                with open(self.config_path, encoding="utf-8") as f:
                    user_config = yaml.safe_load(f) or {}
                self._config = self._deep_merge(self._config, user_config)
                logger.info(f"Loaded configuration from {self.config_path}")
            except Exception as e:
                logger.warning(
                    f"Failed to load config from {self.config_path}: {e}. Using defaults."
                )
        else:
            logger.info(f"Configuration file not found at {self.config_path}. Using defaults.")

        # Expand paths
        self._expand_paths()

    def _deep_merge(self, base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        """Deep merge two dictionaries.

        Args:
            base: Base dictionary.
            override: Dictionary to merge into base.

        Returns:
            Merged dictionary.
        """
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _expand_paths(self) -> None:
        """Expand ~ and environment variables in path configurations."""
        # Expand model directory
        model_dir = self._config["recognition"]["model_dir"]
        self._config["recognition"]["model_dir"] = str(
            Path(os.path.expanduser(os.path.expandvars(model_dir)))
        )

        # Expand log file
        log_file = self._config["general"]["log_file"]
        if log_file:
            self._config["general"]["log_file"] = str(
                Path(os.path.expanduser(os.path.expandvars(log_file)))
            )

    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Get configuration value.

        Args:
            section: Configuration section (e.g., 'audio', 'recognition').
            key: Configuration key within section.
            default: Default value if key not found.

        Returns:
            Configuration value or default.
        """
        try:
            return self._config[section][key]
        except KeyError:
            logger.debug(f"Config key not found: {section}.{key}, using default: {default}")
            return default

    def get_section(self, section: str) -> dict[str, Any]:
        """Get entire configuration section.

        Args:
            section: Configuration section name.

        Returns:
            Dictionary of section configuration.
        """
        return self._config.get(section, {})

    @property
    def language(self) -> str:
        """Get primary language."""
        return self.get("general", "language", "ko")

    @property
    def log_level(self) -> str:
        """Get logging level."""
        return self.get("general", "log_level", "INFO")

    @property
    def log_file(self) -> str | None:
        """Get log file path."""
        return self.get("general", "log_file")

    @property
    def sample_rate(self) -> int:
        """Get audio sample rate."""
        return self.get("audio", "sample_rate", 16000)

    @property
    def channels(self) -> int:
        """Get audio channels."""
        return self.get("audio", "channels", 1)

    @property
    def vad_threshold(self) -> float:
        """Get VAD threshold."""
        return self.get("audio", "vad_threshold", 0.5)

    @property
    def min_duration(self) -> float:
        """Get minimum audio duration."""
        return self.get("audio", "min_duration", 0.5)

    @property
    def max_duration(self) -> float:
        """Get maximum audio duration."""
        return float(self.get("audio", "max_duration", 30))

    @property
    def recognition_engine(self) -> str:
        """Get recognition engine name."""
        return self.get("recognition", "engine", "faster-whisper")

    @property
    def model_name(self) -> str:
        """Get model name."""
        return self.get("recognition", "model", "base")

    @property
    def device(self) -> str:
        """Get compute device."""
        return self.get("recognition", "device", "cuda")

    @property
    def compute_type(self) -> str:
        """Get compute type."""
        return self.get("recognition", "compute_type", "float16")

    @property
    def model_dir(self) -> str:
        """Get model directory."""
        return self.get("recognition", "model_dir", str(self.DEFAULT_MODEL_DIR))

    @property
    def input_method(self) -> str:
        """Get input method."""
        return self.get("input", "method", "keyboard")

    @property
    def typing_delay(self) -> float:
        """Get typing delay."""
        return self.get("input", "typing_delay", 0.01)

    @property
    def trigger_hotkey(self) -> str:
        """Get trigger hotkey."""
        return self.get("hotkeys", "trigger", "ctrl+shift+space")

    def validate(self) -> bool:
        """Validate configuration values.

        Returns:
            True if configuration is valid, False otherwise.
        """
        valid = True

        # Validate sample rate
        if self.sample_rate not in [8000, 16000, 22050, 44100, 48000]:
            logger.warning(f"Invalid sample rate: {self.sample_rate}. Recommended: 16000")
            valid = False

        # Validate VAD threshold
        if not 0.0 <= self.vad_threshold <= 1.0:
            logger.error(f"VAD threshold must be between 0.0 and 1.0: {self.vad_threshold}")
            valid = False

        # Validate model directory
        model_dir = Path(self.model_dir)
        if not model_dir.exists():
            logger.info(f"Model directory does not exist, will create: {model_dir}")
            try:
                model_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                logger.error(f"Failed to create model directory: {e}")
                valid = False

        # Validate log file directory
        if self.log_file:
            log_file = Path(self.log_file)
            log_dir = log_file.parent
            if not log_dir.exists():
                try:
                    log_dir.mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    logger.error(f"Failed to create log directory: {e}")
                    valid = False

        return valid


def load_config(config_path: Path | None = None) -> Config:
    """Load and validate configuration.

    Args:
        config_path: Optional path to configuration file.

    Returns:
        Validated Config instance.
    """
    config = Config(config_path)
    if not config.validate():
        logger.warning("Configuration validation failed, but continuing with defaults")
    return config
