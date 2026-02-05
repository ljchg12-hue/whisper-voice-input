"""Main entry point for Voice Input Assistant.

This module provides the CLI interface and integrates all components
for voice-to-text transcription with keyboard simulation.
"""

import sys
import time
from pathlib import Path

import click
from loguru import logger

from src.audio.recorder import AudioRecorder
from src.config import Config, load_config
from src.input.keyboard_sim import KeyboardSimulator
from src.recognition.faster_whisper_engine import FasterWhisperEngine
from src.utils.feedback import FeedbackManager
from src.utils.hotkey import HotkeyManager


class VoiceInputApp:
    """Main application class for voice input assistant.

    Integrates audio recording, speech recognition, and keyboard simulation
    into a unified voice-to-text workflow.
    """

    def __init__(self, config: Config):
        """Initialize application.

        Args:
            config: Configuration object.
        """
        self.config = config
        self.recorder: AudioRecorder | None = None
        self.recognizer: FasterWhisperEngine | None = None
        self.keyboard: KeyboardSimulator | None = None
        self.hotkey_manager: HotkeyManager | None = None
        self.feedback: FeedbackManager | None = None
        self._is_recording = False
        self._running = False

    def initialize(self) -> bool:
        """Initialize all components.

        Returns:
            True if initialization succeeded, False otherwise.
        """
        try:
            logger.info("Initializing Voice Input Assistant...")

            # Initialize audio recorder
            logger.info("Initializing audio recorder...")
            self.recorder = AudioRecorder(
                sample_rate=self.config.sample_rate,
                channels=self.config.channels,
                vad_threshold=self.config.vad_threshold,
                min_duration=self.config.min_duration,
                max_duration=self.config.max_duration,
            )

            # Initialize keyboard simulator
            logger.info("Initializing keyboard simulator...")
            self.keyboard = KeyboardSimulator(
                typing_delay=self.config.typing_delay,
            )

            if not self.keyboard.is_available():
                logger.warning(
                    "Keyboard simulation not fully available. " "Install ydotool for best results."
                )
                logger.info(f"Required tools: {self.keyboard.list_requirements()}")

            # Initialize recognition engine
            logger.info("Loading speech recognition model...")
            logger.info(
                f"Model: {self.config.model_name}, "
                f"Device: {self.config.device}, "
                f"Language: {self.config.language}"
            )

            self.recognizer = FasterWhisperEngine(
                model_name=self.config.model_name,
                device=self.config.device,
                compute_type=self.config.compute_type,
                language=self.config.language,
                model_dir=self.config.model_dir,
            )

            # Initialize hotkey manager
            logger.info("Initializing hotkey manager...")
            self.hotkey_manager = HotkeyManager()

            # Register push-to-talk hotkey
            self.hotkey_manager.register_hotkey(
                name="trigger",
                combination=self.config.trigger_hotkey,
                on_press=self._on_trigger_press,
                on_release=self._on_trigger_release,
            )

            # Initialize feedback manager
            self.feedback = FeedbackManager(
                sound_enabled=True,
                sound_volume=0.5,
                terminal_enabled=True,
                notification_enabled=True,
            )

            logger.success("Initialization complete!")
            return True

        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            return False

    def start(self) -> None:
        """Start the application main loop."""
        if not self.hotkey_manager:
            logger.error("Application not initialized")
            return

        try:
            # Start hotkey listener
            self.hotkey_manager.start()
            self._running = True

            # Display usage instructions
            self._display_instructions()

            # Main loop
            logger.info("Voice Input Assistant is ready!")
            logger.info("Press Ctrl+C to exit")

            # Show ready feedback
            if self.feedback:
                self.feedback.on_ready()

            while self._running:
                time.sleep(0.1)

        except KeyboardInterrupt:
            logger.info("\nShutting down...")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Shutdown application and cleanup resources."""
        logger.info("Cleaning up...")

        if self.hotkey_manager:
            self.hotkey_manager.stop()

        if self.recognizer:
            self.recognizer.unload()

        self._running = False
        logger.info("Goodbye!")

    def _on_trigger_press(self) -> None:
        """Handle trigger hotkey press (start recording)."""
        if self._is_recording:
            return

        logger.info("🎤 Recording started (hold key to record)...")
        self._is_recording = True

        # Provide feedback
        if self.feedback:
            self.feedback.on_recording_start()

        try:
            # Start recording
            if self.recorder:
                self.recorder.start_recording()

        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self._is_recording = False
            if self.feedback:
                self.feedback.on_error(f"녹음 시작 실패: {e}")

    def _on_trigger_release(self) -> None:
        """Handle trigger hotkey release (stop recording and process)."""
        if not self._is_recording:
            return

        logger.info("🛑 Recording stopped, processing...")
        self._is_recording = False

        # Provide stop feedback
        if self.feedback:
            self.feedback.on_recording_stop()

        try:
            # Stop recording and get audio
            if not self.recorder:
                logger.error("Recorder not initialized")
                if self.feedback:
                    self.feedback.on_error("녹음기가 초기화되지 않았습니다")
                return

            audio = self.recorder.stop_recording()

            if audio is None or len(audio) == 0:
                logger.warning("No audio recorded")
                if self.feedback:
                    self.feedback.on_no_audio()
                return

            # Check audio duration
            duration = len(audio) / self.config.sample_rate
            if duration < self.config.min_duration:
                logger.warning(
                    f"Audio too short: {duration:.2f}s (minimum: {self.config.min_duration}s)"
                )
                if self.feedback:
                    self.feedback.on_no_audio()
                return

            logger.info(f"📊 Audio: {duration:.2f}s, processing...")

            # Transcribe audio
            if not self.recognizer:
                logger.error("Recognizer not initialized")
                if self.feedback:
                    self.feedback.on_error("음성 인식기가 초기화되지 않았습니다")
                return

            text = self.recognizer.transcribe(audio)

            if not text:
                logger.warning("No text recognized")
                if self.feedback:
                    self.feedback.on_no_text()
                return

            logger.success(f"✅ Recognized: {text}")

            # Type the text
            if not self.keyboard:
                logger.error("Keyboard simulator not initialized")
                if self.feedback:
                    self.feedback.on_error("키보드 시뮬레이터가 초기화되지 않았습니다")
                return

            logger.info("⌨️  Typing...")
            success = self.keyboard.type_text(text)

            if success:
                logger.success("✓ Text typed successfully")
                if self.feedback:
                    self.feedback.on_success(text)
            else:
                logger.error("Failed to type text")
                if self.feedback:
                    self.feedback.on_error("텍스트 입력 실패")

        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            if self.feedback:
                self.feedback.on_error(f"처리 오류: {e}")

    def _display_instructions(self) -> None:
        """Display usage instructions."""
        trigger = self.config.trigger_hotkey.upper()

        instructions = f"""
╔══════════════════════════════════════════════════════════════╗
║           Voice Input Assistant - Ready to Use               ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  🎤 Push-to-Talk:  {trigger:<40} ║
║     • Press and hold to record                               ║
║     • Release to transcribe and type                         ║
║                                                              ║
║  ⚙️  Settings:                                                ║
║     • Model: {self.config.model_name:<48} ║
║     • Language: {self.config.language:<44} ║
║     • Device: {self.config.device:<46} ║
║                                                              ║
║  ℹ️  Tips:                                                    ║
║     • Speak clearly and naturally                            ║
║     • Avoid background noise                                 ║
║     • Wait for "Processing..." message                       ║
║                                                              ║
║  🛑 To exit: Press Ctrl+C                                     ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""
        print(instructions)


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Voice Input Assistant for Linux.

    A voice-to-text application with keyboard simulation for seamless
    voice input in any application.
    """
    pass


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=True, path_type=Path),
    help="Path to configuration file",
)
@click.option(
    "--model",
    type=str,
    help="Override model name (tiny, base, small, medium, large-v3)",
)
@click.option(
    "--device",
    type=click.Choice(["cuda", "cpu"]),
    help="Override compute device",
)
@click.option(
    "--language",
    type=str,
    help="Override language (ko, en, ja, zh, etc.)",
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Enable verbose logging",
)
def run(
    config: Path | None,
    model: str | None,
    device: str | None,
    language: str | None,
    verbose: bool,
):
    """Run the voice input assistant."""
    # Load configuration
    cfg = load_config(config)

    # Apply CLI overrides
    if model:
        cfg._config["recognition"]["model"] = model
    if device:
        cfg._config["recognition"]["device"] = device
    if language:
        cfg._config["general"]["language"] = language

    # Setup logging
    log_level = "DEBUG" if verbose else cfg.log_level
    logger.remove()  # Remove default handler
    logger.add(
        sys.stderr,
        level=log_level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
    )

    if cfg.log_file:
        log_file_path = Path(cfg.log_file)
        log_file_path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            cfg.log_file,
            level=log_level,
            rotation="10 MB",
            retention="7 days",
        )

    # Create and run application
    app = VoiceInputApp(cfg)

    if not app.initialize():
        logger.error("Failed to initialize application")
        sys.exit(1)

    app.start()


@cli.command()
def list_devices():
    """List available audio input devices."""
    try:
        recorder = AudioRecorder()
        devices = recorder.list_devices()

        if not devices:
            click.echo("No input devices found")
            return

        click.echo("\n╔═══════════════════════════════════════════════════════════╗")
        click.echo("║              Available Audio Input Devices                ║")
        click.echo("╠═══════════════════════════════════════════════════════════╣")

        for device in devices:
            click.echo(
                f"║ [{device['index']:2d}] {device['name'][:40]:<40} "
                f"{device['channels']:2d}ch {device['sample_rate']:>6.0f}Hz ║"
            )

        click.echo("╚═══════════════════════════════════════════════════════════╝\n")

    except Exception as e:
        logger.error(f"Failed to list devices: {e}")
        sys.exit(1)


@cli.command()
@click.option(
    "--config",
    type=click.Path(exists=False, path_type=Path),
    help="Output path for configuration file",
)
def init_config(config: Path | None):
    """Initialize configuration file from template."""
    if config is None:
        config = Config.DEFAULT_CONFIG_PATH

    if config.exists():
        click.confirm(
            f"Configuration file already exists at {config}. Overwrite?",
            abort=True,
        )

    try:
        # Copy example config
        import shutil

        example_config = Path(__file__).parent.parent / "config.example.yaml"

        if not example_config.exists():
            click.echo("Error: config.example.yaml not found", err=True)
            sys.exit(1)

        config.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(example_config, config)

        click.echo(f"✓ Configuration initialized at: {config}")
        click.echo(f"\nEdit {config} to customize settings")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    cli()
