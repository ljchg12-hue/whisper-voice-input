"""User feedback utilities for Voice Input Assistant.

Provides audio, visual, and notification feedback to inform users
about application state changes.
"""

import os
import sys
import threading
from typing import Callable

import numpy as np
import sounddevice as sd
from loguru import logger

# Constants for sound generation
SAMPLE_RATE = 44100


class SoundFeedback:
    """Audio feedback using sounddevice for beep sounds."""

    def __init__(self, volume: float = 0.5, enabled: bool = True):
        """Initialize sound feedback.

        Args:
            volume: Volume level (0.0-1.0).
            enabled: Whether sound feedback is enabled.
        """
        self.volume = min(1.0, max(0.0, volume))
        self.enabled = enabled
        self._lock = threading.Lock()

    def _generate_tone(
        self,
        frequency: float,
        duration: float,
        fade_ms: float = 10.0,
    ) -> np.ndarray:
        """Generate a sine wave tone.

        Args:
            frequency: Tone frequency in Hz.
            duration: Duration in seconds.
            fade_ms: Fade in/out duration in milliseconds.

        Returns:
            Audio samples as numpy array.
        """
        samples = int(duration * SAMPLE_RATE)
        t = np.linspace(0, duration, samples, dtype=np.float32)
        tone = np.sin(2 * np.pi * frequency * t) * self.volume

        # Apply fade in/out to prevent clicks
        fade_samples = int(fade_ms / 1000 * SAMPLE_RATE)
        if fade_samples > 0 and fade_samples * 2 < samples:
            fade_in = np.linspace(0, 1, fade_samples, dtype=np.float32)
            fade_out = np.linspace(1, 0, fade_samples, dtype=np.float32)
            tone[:fade_samples] *= fade_in
            tone[-fade_samples:] *= fade_out

        return tone

    def _play_async(self, audio: np.ndarray) -> None:
        """Play audio in a background thread."""
        def play():
            with self._lock:
                try:
                    sd.play(audio, SAMPLE_RATE, blocking=True)
                except Exception as e:
                    logger.debug(f"Sound playback failed: {e}")

        thread = threading.Thread(target=play, daemon=True)
        thread.start()

    def beep_start(self) -> None:
        """Play recording start beep (ascending tone)."""
        if not self.enabled:
            return

        # Two-tone ascending beep
        tone1 = self._generate_tone(800, 0.08)
        tone2 = self._generate_tone(1200, 0.08)
        silence = np.zeros(int(0.02 * SAMPLE_RATE), dtype=np.float32)
        audio = np.concatenate([tone1, silence, tone2])
        self._play_async(audio)

    def beep_stop(self) -> None:
        """Play recording stop beep (descending tone)."""
        if not self.enabled:
            return

        # Two-tone descending beep
        tone1 = self._generate_tone(1200, 0.08)
        tone2 = self._generate_tone(800, 0.08)
        silence = np.zeros(int(0.02 * SAMPLE_RATE), dtype=np.float32)
        audio = np.concatenate([tone1, silence, tone2])
        self._play_async(audio)

    def beep_success(self) -> None:
        """Play success beep (pleasant chord)."""
        if not self.enabled:
            return

        # Pleasant three-tone chord
        tone1 = self._generate_tone(523, 0.1)  # C5
        tone2 = self._generate_tone(659, 0.1)  # E5
        tone3 = self._generate_tone(784, 0.15)  # G5
        silence = np.zeros(int(0.03 * SAMPLE_RATE), dtype=np.float32)
        audio = np.concatenate([tone1, silence, tone2, silence, tone3])
        self._play_async(audio)

    def beep_error(self) -> None:
        """Play error beep (low buzz)."""
        if not self.enabled:
            return

        # Low frequency buzz
        tone = self._generate_tone(200, 0.2)
        self._play_async(tone)


class TerminalStatusDisplay:
    """Real-time terminal status display with live indicators."""

    # Status indicators
    IDLE = "○"
    RECORDING = "●"
    PROCESSING = "◐"
    SUCCESS = "✓"
    ERROR = "✗"

    # ANSI color codes
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"
    CLEAR_LINE = "\033[2K\r"

    def __init__(self, enabled: bool = True):
        """Initialize terminal display.

        Args:
            enabled: Whether terminal display is enabled.
        """
        self.enabled = enabled
        self._current_status = "idle"
        self._lock = threading.Lock()

    def _supports_ansi(self) -> bool:
        """Check if terminal supports ANSI escape codes."""
        return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

    def _print_status(self, indicator: str, color: str, message: str) -> None:
        """Print status line with indicator.

        Args:
            indicator: Status indicator symbol.
            color: ANSI color code.
            message: Status message.
        """
        if not self.enabled:
            return

        with self._lock:
            if self._supports_ansi():
                sys.stdout.write(
                    f"{self.CLEAR_LINE}{color}{indicator}{self.RESET} {message}"
                )
                sys.stdout.flush()
            else:
                # Fallback for non-ANSI terminals
                print(f"[{indicator}] {message}")

    def show_idle(self) -> None:
        """Show idle status."""
        self._current_status = "idle"
        self._print_status(
            self.IDLE,
            self.BLUE,
            "대기 중... (Ctrl+Shift+Space를 누르고 말하세요)",
        )

    def show_recording(self) -> None:
        """Show recording status."""
        self._current_status = "recording"
        self._print_status(self.RECORDING, self.RED, "녹음 중... (키를 놓으면 인식)")

    def show_processing(self) -> None:
        """Show processing status."""
        self._current_status = "processing"
        self._print_status(self.PROCESSING, self.YELLOW, "처리 중...")

    def show_success(self, text: str) -> None:
        """Show success status with recognized text.

        Args:
            text: Recognized text.
        """
        self._current_status = "success"
        # Print on new line to preserve the result
        if self._supports_ansi():
            sys.stdout.write(f"{self.CLEAR_LINE}")
        print(f"{self.GREEN}{self.SUCCESS}{self.RESET} 인식됨: {text}")
        # Return to idle display after showing result
        self.show_idle()

    def show_error(self, message: str) -> None:
        """Show error status.

        Args:
            message: Error message.
        """
        self._current_status = "error"
        if self._supports_ansi():
            sys.stdout.write(f"{self.CLEAR_LINE}")
        print(f"{self.RED}{self.ERROR}{self.RESET} 오류: {message}")
        # Return to idle display after showing error
        self.show_idle()

    def clear(self) -> None:
        """Clear current status line."""
        if self._supports_ansi():
            sys.stdout.write(self.CLEAR_LINE)
            sys.stdout.flush()

    def newline(self) -> None:
        """Print newline to preserve current output."""
        print()


class NotificationManager:
    """Desktop notification manager using libnotify."""

    def __init__(self, enabled: bool = True, app_name: str = "Voice Input"):
        """Initialize notification manager.

        Args:
            enabled: Whether notifications are enabled.
            app_name: Application name for notifications.
        """
        self.enabled = enabled
        self.app_name = app_name
        self._notify_available = self._check_notify()

    def _check_notify(self) -> bool:
        """Check if notify-send is available."""
        try:
            import shutil
            return shutil.which("notify-send") is not None
        except Exception:
            return False

    def _send_notification(
        self,
        title: str,
        message: str,
        urgency: str = "normal",
        icon: str = "audio-input-microphone",
    ) -> None:
        """Send desktop notification.

        Args:
            title: Notification title.
            message: Notification message.
            urgency: Urgency level (low, normal, critical).
            icon: Icon name.
        """
        if not self.enabled or not self._notify_available:
            return

        def send():
            try:
                import subprocess
                subprocess.run(
                    [
                        "notify-send",
                        "-u", urgency,
                        "-i", icon,
                        "-a", self.app_name,
                        title,
                        message,
                    ],
                    capture_output=True,
                    timeout=5,
                )
            except Exception as e:
                logger.debug(f"Notification failed: {e}")

        # Run in background to not block
        thread = threading.Thread(target=send, daemon=True)
        thread.start()

    def notify_ready(self) -> None:
        """Send ready notification."""
        self._send_notification(
            "Voice Input 준비됨",
            "Ctrl+Shift+Space를 눌러 음성 입력을 시작하세요",
            urgency="low",
        )

    def notify_recording_start(self) -> None:
        """Send recording start notification."""
        self._send_notification(
            "녹음 시작",
            "말씀하세요...",
            urgency="low",
        )

    def notify_success(self, text: str) -> None:
        """Send success notification with recognized text.

        Args:
            text: Recognized text.
        """
        # Truncate long text
        display_text = text[:100] + "..." if len(text) > 100 else text
        self._send_notification(
            "음성 인식 완료",
            display_text,
            urgency="low",
        )

    def notify_error(self, message: str) -> None:
        """Send error notification.

        Args:
            message: Error message.
        """
        self._send_notification(
            "오류",
            message,
            urgency="normal",
            icon="dialog-error",
        )


class FeedbackManager:
    """Unified feedback manager integrating all feedback types."""

    def __init__(
        self,
        sound_enabled: bool = True,
        sound_volume: float = 0.5,
        terminal_enabled: bool = True,
        notification_enabled: bool = True,
    ):
        """Initialize feedback manager.

        Args:
            sound_enabled: Enable sound feedback.
            sound_volume: Sound volume (0.0-1.0).
            terminal_enabled: Enable terminal status display.
            notification_enabled: Enable desktop notifications.
        """
        self.sound = SoundFeedback(volume=sound_volume, enabled=sound_enabled)
        self.terminal = TerminalStatusDisplay(enabled=terminal_enabled)
        self.notification = NotificationManager(enabled=notification_enabled)

        logger.debug(
            f"Feedback initialized: sound={sound_enabled}, "
            f"terminal={terminal_enabled}, notification={notification_enabled}"
        )

    def on_ready(self) -> None:
        """Application is ready."""
        self.terminal.show_idle()
        self.notification.notify_ready()

    def on_recording_start(self) -> None:
        """Recording started."""
        self.sound.beep_start()
        self.terminal.show_recording()
        # Don't send notification for every recording (too spammy)

    def on_recording_stop(self) -> None:
        """Recording stopped, processing started."""
        self.sound.beep_stop()
        self.terminal.show_processing()

    def on_success(self, text: str) -> None:
        """Recognition and typing succeeded.

        Args:
            text: Recognized text.
        """
        self.sound.beep_success()
        self.terminal.show_success(text)
        self.notification.notify_success(text)

    def on_error(self, message: str) -> None:
        """Error occurred.

        Args:
            message: Error message.
        """
        self.sound.beep_error()
        self.terminal.show_error(message)
        self.notification.notify_error(message)

    def on_no_audio(self) -> None:
        """No audio recorded or audio too short."""
        self.terminal.show_error("녹음된 음성이 너무 짧습니다")
        # No sound/notification for this common case

    def on_no_text(self) -> None:
        """No text recognized."""
        self.terminal.show_error("음성을 인식하지 못했습니다")
        # No sound/notification for this common case
