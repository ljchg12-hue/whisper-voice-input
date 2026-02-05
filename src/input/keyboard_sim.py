"""Keyboard simulation for text input.

This module handles typing transcribed text into active applications
using ydotool for Wayland/X11 compatibility.
"""

import subprocess
import time

from loguru import logger


class KeyboardSimulator:
    """Simulates keyboard typing using ydotool.

    Provides text typing functionality compatible with Wayland and X11
    desktop environments. Falls back to clipboard if ydotool unavailable.
    """

    def __init__(self, typing_delay: float = 0.01, backend: str = "ydotool"):
        """Initialize keyboard simulator.

        Args:
            typing_delay: Delay between keystrokes in seconds.
            backend: Keyboard simulation backend ('ydotool', 'xdotool', 'clipboard').
        """
        self.typing_delay = typing_delay
        self.backend = backend
        self._ydotool_available = self._check_ydotool()

        if not self._ydotool_available and backend == "ydotool":
            logger.warning("ydotool not available, will fall back to clipboard")

    def _check_ydotool(self) -> bool:
        """Check if ydotool is available.

        Returns:
            True if ydotool is installed and accessible, False otherwise.
        """
        try:
            # ydotool 0.1.8 doesn't support --version, so just check if it exists
            result = subprocess.run(
                ["which", "ydotool"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            available = result.returncode == 0
            if available:
                logger.debug(f"ydotool found at: {result.stdout.strip()}")
            return available
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.debug("ydotool not found in PATH")
            return False

    def type_text(self, text: str, method: str | None = None) -> bool:
        """Type text into active application.

        Args:
            text: Text to type.
            method: Typing method override ('keyboard' or 'clipboard').

        Returns:
            True if typing succeeded, False otherwise.
        """
        if not text:
            logger.warning("Empty text provided for typing")
            return False

        # Determine method
        typing_method = method or ("keyboard" if self._ydotool_available else "clipboard")

        try:
            if typing_method == "keyboard":
                return self._type_with_keyboard(text)
            else:
                return self._type_with_clipboard(text)
        except Exception as e:
            logger.error(f"Failed to type text: {e}")
            return False

    def _type_with_keyboard(self, text: str) -> bool:
        """Type text using keyboard simulation.

        Args:
            text: Text to type.

        Returns:
            True if successful, False otherwise.
        """
        if not self._ydotool_available:
            logger.error("ydotool not available for keyboard simulation")
            return False

        try:
            # Use ydotool type command
            # --key-delay specifies delay between keystrokes in milliseconds
            delay_ms = int(self.typing_delay * 1000)

            result = subprocess.run(
                ["ydotool", "type", "--key-delay", str(delay_ms), text],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode != 0:
                logger.error(f"ydotool failed: {result.stderr}")
                return False

            logger.debug(f"Typed {len(text)} characters successfully")
            return True

        except subprocess.TimeoutExpired:
            logger.error("ydotool type command timed out")
            return False
        except Exception as e:
            logger.error(f"Keyboard typing failed: {e}")
            return False

    def _type_with_clipboard(self, text: str) -> bool:
        """Type text using clipboard method.

        Copies text to clipboard and simulates Ctrl+V paste.

        Args:
            text: Text to type.

        Returns:
            True if successful, False otherwise.
        """
        try:
            # Try xclip first (X11)
            try:
                subprocess.run(
                    ["xclip", "-selection", "clipboard"],
                    input=text.encode("utf-8"),
                    check=True,
                    timeout=2,
                )
                clipboard_method = "xclip"
            except (FileNotFoundError, subprocess.CalledProcessError):
                # Fall back to wl-copy (Wayland)
                try:
                    subprocess.run(
                        ["wl-copy"],
                        input=text.encode("utf-8"),
                        check=True,
                        timeout=2,
                    )
                    clipboard_method = "wl-copy"
                except (FileNotFoundError, subprocess.CalledProcessError):
                    logger.error("Neither xclip nor wl-copy available for clipboard")
                    return False

            logger.debug(f"Text copied to clipboard using {clipboard_method}")

            # Simulate Ctrl+V to paste
            time.sleep(0.05)  # Small delay for clipboard sync

            if self._ydotool_available:
                # Use ydotool for paste
                subprocess.run(
                    ["ydotool", "key", "29:1", "47:1", "47:0", "29:0"],
                    capture_output=True,
                    timeout=2,
                )
            else:
                # Try xdotool as fallback
                try:
                    subprocess.run(
                        ["xdotool", "key", "ctrl+v"],
                        capture_output=True,
                        timeout=2,
                    )
                except FileNotFoundError:
                    logger.warning("No tool available for paste simulation")
                    logger.info(f"Text copied to clipboard, paste manually: {text[:50]}...")
                    return True

            logger.debug("Paste command executed")
            return True

        except Exception as e:
            logger.error(f"Clipboard typing failed: {e}")
            return False

    def press_key(self, key: str) -> bool:
        """Simulate single key press.

        Args:
            key: Key to press (e.g., 'Return', 'Escape').

        Returns:
            True if successful, False otherwise.
        """
        if not self._ydotool_available:
            logger.error("ydotool not available for key press")
            return False

        try:
            # Map common key names to ydotool keycodes
            key_map = {
                "return": "28",
                "enter": "28",
                "escape": "1",
                "esc": "1",
                "tab": "15",
                "backspace": "14",
                "delete": "111",
                "space": "57",
            }

            keycode = key_map.get(key.lower())
            if not keycode:
                logger.error(f"Unknown key: {key}")
                return False

            # Press and release key
            subprocess.run(
                ["ydotool", "key", f"{keycode}:1", f"{keycode}:0"],
                capture_output=True,
                timeout=2,
            )

            logger.debug(f"Key pressed: {key}")
            return True

        except Exception as e:
            logger.error(f"Key press failed: {e}")
            return False

    def is_available(self) -> bool:
        """Check if keyboard simulation is available.

        Returns:
            True if ydotool or clipboard method is available, False otherwise.
        """
        # Check if either keyboard or clipboard method is available
        if self._ydotool_available:
            return True

        # Check clipboard tools
        try:
            subprocess.run(["xclip", "-version"], capture_output=True, timeout=1)
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        try:
            subprocess.run(["wl-copy", "--version"], capture_output=True, timeout=1)
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        return False

    @staticmethod
    def list_requirements() -> dict[str, str]:
        """Get list of required system tools.

        Returns:
            Dictionary of tool names and their purposes.
        """
        return {
            "ydotool": "Keyboard simulation (Wayland/X11)",
            "xclip": "Clipboard access (X11) - fallback",
            "wl-copy": "Clipboard access (Wayland) - fallback",
            "xdotool": "Key simulation (X11) - fallback",
        }
