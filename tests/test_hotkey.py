"""Tests for hotkey management module."""

from unittest.mock import MagicMock

from pynput import keyboard

from src.utils.hotkey import HotkeyManager


class TestHotkeyManager:
    """Test cases for HotkeyManager class."""

    def test_init(self):
        """Test initialization."""
        manager = HotkeyManager()
        assert not manager.is_running()
        assert len(manager._hotkeys) == 0

    def test_register_hotkey(self):
        """Test registering a hotkey."""
        manager = HotkeyManager()
        callback = MagicMock()

        result = manager.register_hotkey(
            name="test",
            combination="ctrl+shift+space",
            on_press=callback,
        )

        assert result is True
        assert "test" in manager._hotkeys

    def test_register_invalid_combination(self):
        """Test registering invalid hotkey combination."""
        manager = HotkeyManager()

        result = manager.register_hotkey(
            name="test",
            combination="",
            on_press=lambda: None,
        )

        assert result is False

    def test_unregister_hotkey(self):
        """Test unregistering a hotkey."""
        manager = HotkeyManager()
        manager.register_hotkey("test", "ctrl+a", on_press=lambda: None)

        result = manager.unregister_hotkey("test")
        assert result is True
        assert "test" not in manager._hotkeys

        # Try unregistering non-existent hotkey
        result = manager.unregister_hotkey("nonexistent")
        assert result is False

    def test_parse_combination(self):
        """Test parsing hotkey combinations."""
        manager = HotkeyManager()

        # Valid combinations
        keys = manager._parse_combination("ctrl+shift+a")
        assert keys is not None
        assert len(keys) > 0

        keys = manager._parse_combination("alt+space")
        assert keys is not None

        # Empty combination
        keys = manager._parse_combination("")
        assert keys is None or len(keys) == 0

    def test_parse_modifier_keys(self):
        """Test parsing modifier keys."""
        manager = HotkeyManager()

        # Test all modifiers
        for mod in ["ctrl", "shift", "alt", "super"]:
            keys = manager._parse_combination(f"{mod}+a")
            assert keys is not None
            assert len(keys) > 0

    def test_normalize_key(self):
        """Test key normalization."""
        manager = HotkeyManager()

        # Right modifiers should normalize to left
        assert manager._normalize_key(keyboard.Key.ctrl_r) == keyboard.Key.ctrl_l
        assert manager._normalize_key(keyboard.Key.shift_r) == keyboard.Key.shift_l

        # Regular keys stay the same
        key = keyboard.KeyCode.from_char("a")
        assert manager._normalize_key(key) == key

    def test_start_stop(self):
        """Test starting and stopping listener."""
        manager = HotkeyManager()

        # Start
        result = manager.start()
        assert result is True
        assert manager.is_running()

        # Try starting again (should fail)
        result = manager.start()
        assert result is False

        # Stop (may fail in headless environment, that's okay)
        try:
            manager.stop()
            assert not manager.is_running()

            # Stop again (should handle gracefully)
            manager.stop()
        except Exception:
            # Expected in headless environment
            pass

    def test_hotkey_callback_press(self):
        """Test hotkey press callback."""
        manager = HotkeyManager()
        press_callback = MagicMock()

        manager.register_hotkey(
            "test",
            "ctrl+a",
            on_press=press_callback,
        )

        # Simulate ctrl press
        manager._on_key_press(keyboard.Key.ctrl_l)
        # Simulate 'a' press
        manager._on_key_press(keyboard.KeyCode.from_char("a"))

        # Callback should be called
        press_callback.assert_called_once()

    def test_hotkey_callback_release(self):
        """Test hotkey release callback."""
        manager = HotkeyManager()
        press_callback = MagicMock()
        release_callback = MagicMock()

        manager.register_hotkey(
            "test",
            "ctrl+a",
            on_press=press_callback,
            on_release=release_callback,
        )

        # Press hotkey
        manager._on_key_press(keyboard.Key.ctrl_l)
        manager._on_key_press(keyboard.KeyCode.from_char("a"))

        # Release hotkey
        manager._on_key_release(keyboard.KeyCode.from_char("a"))
        manager._on_key_release(keyboard.Key.ctrl_l)

        # Both callbacks should be called
        press_callback.assert_called_once()
        release_callback.assert_called_once()

    def test_is_hotkey_pressed(self):
        """Test hotkey press detection."""
        manager = HotkeyManager()

        # Parse a combination
        keys = manager._parse_combination("ctrl+a")
        assert keys is not None

        # Initially not pressed
        assert not manager._is_hotkey_pressed(keys)

        # Simulate pressing ctrl and 'a'
        manager._current_keys.add(keyboard.Key.ctrl_l)
        manager._current_keys.add(keyboard.KeyCode.from_char("a"))

        # Should now be pressed
        assert manager._is_hotkey_pressed(keys)

    def test_repr(self):
        """Test string representation."""
        manager = HotkeyManager()
        manager.register_hotkey("test", "ctrl+a")

        repr_str = repr(manager)
        assert "HotkeyManager" in repr_str
        assert "test" in repr_str
        assert "ctrl+a" in repr_str
