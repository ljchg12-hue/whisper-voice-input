"""Global hotkey management for voice input control.

This module handles global hotkey detection using pynput,
supporting push-to-talk and other control hotkeys.
"""

from collections.abc import Callable

from loguru import logger
from pynput import keyboard


class HotkeyManager:
    """Manages global hotkeys for voice input control.

    Supports configurable hotkey combinations and provides
    callbacks for hotkey press and release events.
    """

    def __init__(self):
        """Initialize hotkey manager."""
        self._listener: keyboard.Listener | None = None
        self._hotkeys: dict[str, dict] = {}
        self._current_keys: set = set()
        self._is_running = False

    def register_hotkey(
        self,
        name: str,
        combination: str,
        on_press: Callable | None = None,
        on_release: Callable | None = None,
    ) -> bool:
        """Register a hotkey combination.

        Args:
            name: Hotkey identifier.
            combination: Hotkey combination (e.g., 'ctrl+shift+space').
            on_press: Callback function for press event.
            on_release: Callback function for release event.

        Returns:
            True if registration succeeded, False otherwise.
        """
        try:
            # Parse hotkey combination
            keys = self._parse_combination(combination)
            if not keys:
                logger.error(f"Invalid hotkey combination: {combination}")
                return False

            self._hotkeys[name] = {
                "combination": combination,
                "keys": keys,
                "on_press": on_press,
                "on_release": on_release,
                "is_pressed": False,
            }

            logger.info(f"Registered hotkey '{name}': {combination}")
            return True

        except Exception as e:
            logger.error(f"Failed to register hotkey '{name}': {e}")
            return False

    def unregister_hotkey(self, name: str) -> bool:
        """Unregister a hotkey.

        Args:
            name: Hotkey identifier.

        Returns:
            True if unregistration succeeded, False otherwise.
        """
        if name in self._hotkeys:
            del self._hotkeys[name]
            logger.info(f"Unregistered hotkey: {name}")
            return True
        return False

    def start(self) -> bool:
        """Start hotkey listener.

        Returns:
            True if listener started successfully, False otherwise.
        """
        if self._is_running:
            logger.warning("Hotkey listener already running")
            return False

        try:
            self._listener = keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release,
            )
            self._listener.start()
            self._is_running = True
            logger.info("Hotkey listener started")
            return True

        except Exception as e:
            logger.error(f"Failed to start hotkey listener: {e}")
            return False

    def stop(self) -> None:
        """Stop hotkey listener."""
        if self._listener:
            self._listener.stop()
            self._listener = None
            self._is_running = False
            self._current_keys.clear()
            logger.info("Hotkey listener stopped")

    def is_running(self) -> bool:
        """Check if listener is running.

        Returns:
            True if listener is active, False otherwise.
        """
        return self._is_running

    def _parse_combination(self, combination: str) -> set | None:
        """Parse hotkey combination string into key set.

        Args:
            combination: Hotkey string (e.g., 'ctrl+shift+space').

        Returns:
            Set of keyboard key objects or None if invalid.
        """
        try:
            parts = combination.lower().split("+")
            keys = set()

            for part in parts:
                part = part.strip()

                # Map common key names
                if part in ["ctrl", "control"]:
                    keys.add(keyboard.Key.ctrl_l)
                    keys.add(keyboard.Key.ctrl_r)
                elif part in ["shift"]:
                    keys.add(keyboard.Key.shift_l)
                    keys.add(keyboard.Key.shift_r)
                elif part in ["alt", "option"]:
                    keys.add(keyboard.Key.alt_l)
                    keys.add(keyboard.Key.alt_r)
                elif part in ["cmd", "command", "super", "win"]:
                    keys.add(keyboard.Key.cmd)
                elif part == "space":
                    keys.add(keyboard.Key.space)
                elif part == "tab":
                    keys.add(keyboard.Key.tab)
                elif part == "enter":
                    keys.add(keyboard.Key.enter)
                elif part == "esc":
                    keys.add(keyboard.Key.esc)
                elif len(part) == 1:
                    # Single character key
                    keys.add(keyboard.KeyCode.from_char(part))
                else:
                    logger.warning(f"Unknown key in combination: {part}")

            return keys if keys else None

        except Exception as e:
            logger.error(f"Failed to parse combination '{combination}': {e}")
            return None

    def _on_key_press(self, key: keyboard.Key) -> None:
        """Handle key press event.

        Args:
            key: Pressed key.
        """
        try:
            # Normalize key (handle both left and right modifiers)
            normalized_key = self._normalize_key(key)
            self._current_keys.add(normalized_key)

            # Check all hotkeys
            for name, hotkey in self._hotkeys.items():
                if not hotkey["is_pressed"]:
                    # Check if all keys in combination are pressed
                    if self._is_hotkey_pressed(hotkey["keys"]):
                        hotkey["is_pressed"] = True
                        logger.debug(f"Hotkey pressed: {name}")

                        # Call press callback
                        if hotkey["on_press"]:
                            try:
                                hotkey["on_press"]()
                            except Exception as e:
                                logger.error(f"Error in hotkey press callback: {e}")

        except Exception as e:
            logger.error(f"Error handling key press: {e}")

    def _on_key_release(self, key: keyboard.Key) -> None:
        """Handle key release event.

        Args:
            key: Released key.
        """
        try:
            normalized_key = self._normalize_key(key)
            self._current_keys.discard(normalized_key)

            # Check all hotkeys for release
            for name, hotkey in self._hotkeys.items():
                if hotkey["is_pressed"]:
                    # Check if hotkey is no longer pressed
                    if not self._is_hotkey_pressed(hotkey["keys"]):
                        hotkey["is_pressed"] = False
                        logger.debug(f"Hotkey released: {name}")

                        # Call release callback
                        if hotkey["on_release"]:
                            try:
                                hotkey["on_release"]()
                            except Exception as e:
                                logger.error(f"Error in hotkey release callback: {e}")

        except Exception as e:
            logger.error(f"Error handling key release: {e}")

    def _normalize_key(self, key: keyboard.Key) -> keyboard.Key:
        """Normalize key (treat left/right modifiers as same).

        Args:
            key: Key to normalize.

        Returns:
            Normalized key.
        """
        # Map right modifiers to left
        if hasattr(key, "value"):
            if key == keyboard.Key.ctrl_r:
                return keyboard.Key.ctrl_l
            elif key == keyboard.Key.shift_r:
                return keyboard.Key.shift_l
            elif key == keyboard.Key.alt_r:
                return keyboard.Key.alt_l
        return key

    def _is_hotkey_pressed(self, required_keys: set) -> bool:
        """Check if all required keys are currently pressed.

        Args:
            required_keys: Set of required keys (some may be alternatives).

        Returns:
            True if hotkey combination is pressed, False otherwise.
        """
        # For modifier keys, accept either left or right
        # For regular keys, exact match required

        # Group keys by type
        modifiers = set()
        regular_keys = set()

        for key in required_keys:
            if hasattr(key, "value"):
                # Modifier keys
                modifiers.add(self._normalize_key(key))
            else:
                # Regular keys
                regular_keys.add(key)

        # Check if all modifiers are pressed
        for modifier in modifiers:
            if modifier not in self._current_keys:
                return False

        # Check if any regular key is pressed
        if regular_keys:
            if not any(key in self._current_keys for key in regular_keys):
                return False

        return True

    def __repr__(self) -> str:
        """String representation."""
        hotkey_list = ", ".join(f"{name}={hk['combination']}" for name, hk in self._hotkeys.items())
        return f"HotkeyManager(running={self._is_running}, hotkeys=[{hotkey_list}])"
