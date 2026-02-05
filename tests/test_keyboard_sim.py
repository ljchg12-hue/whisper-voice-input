"""Tests for keyboard simulation module."""

from unittest.mock import MagicMock, patch

from src.input.keyboard_sim import KeyboardSimulator


class TestKeyboardSimulator:
    """Test cases for KeyboardSimulator class."""

    def test_init(self):
        """Test initialization."""
        kb = KeyboardSimulator()
        assert kb.typing_delay == 0.01
        assert kb.backend == "ydotool"

    def test_custom_params(self):
        """Test initialization with custom parameters."""
        kb = KeyboardSimulator(typing_delay=0.05, backend="clipboard")
        assert kb.typing_delay == 0.05
        assert kb.backend == "clipboard"

    def test_check_ydotool_available(self):
        """Test ydotool availability check."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="ydotool v1.0")
            kb = KeyboardSimulator()
            assert kb._ydotool_available is True

    def test_check_ydotool_not_available(self):
        """Test ydotool not available."""
        with patch("subprocess.run", side_effect=FileNotFoundError):
            kb = KeyboardSimulator()
            assert kb._ydotool_available is False

    def test_type_empty_text(self):
        """Test typing empty text."""
        kb = KeyboardSimulator()
        result = kb.type_text("")
        assert result is False

    @patch("subprocess.run")
    def test_type_with_keyboard_success(self, mock_run):
        """Test successful keyboard typing."""
        mock_run.return_value = MagicMock(returncode=0)

        kb = KeyboardSimulator()
        kb._ydotool_available = True

        result = kb.type_text("Hello", method="keyboard")
        assert result is True
        # Check last call was the type command
        assert mock_run.call_args[0][0][0] == "ydotool"
        assert mock_run.call_args[0][0][1] == "type"

    @patch("subprocess.run")
    def test_type_with_keyboard_failure(self, mock_run):
        """Test keyboard typing failure."""
        mock_run.return_value = MagicMock(returncode=1, stderr="Error")

        kb = KeyboardSimulator()
        kb._ydotool_available = True

        result = kb.type_text("Hello", method="keyboard")
        assert result is False

    @patch("subprocess.run")
    def test_type_with_clipboard(self, mock_run):
        """Test clipboard typing method."""
        mock_run.return_value = MagicMock(returncode=0)

        kb = KeyboardSimulator()

        result = kb.type_text("Hello", method="clipboard")
        # Result depends on whether clipboard tools are available
        assert isinstance(result, bool)

    def test_type_without_ydotool(self):
        """Test typing falls back to clipboard when ydotool unavailable."""
        kb = KeyboardSimulator()
        kb._ydotool_available = False

        with patch.object(kb, "_type_with_clipboard", return_value=True) as mock_clip:
            result = kb.type_text("Hello")
            mock_clip.assert_called_once_with("Hello")

    @patch("subprocess.run")
    def test_press_key_success(self, mock_run):
        """Test pressing a key."""
        mock_run.return_value = MagicMock(returncode=0)

        kb = KeyboardSimulator()
        kb._ydotool_available = True

        result = kb.press_key("return")
        assert result is True

    @patch("subprocess.run")
    def test_press_unknown_key(self, mock_run):
        """Test pressing unknown key."""
        kb = KeyboardSimulator()
        kb._ydotool_available = True

        result = kb.press_key("unknown_key")
        assert result is False

    def test_press_key_without_ydotool(self):
        """Test key press without ydotool."""
        kb = KeyboardSimulator()
        kb._ydotool_available = False

        result = kb.press_key("return")
        assert result is False

    def test_is_available(self):
        """Test checking availability."""
        kb = KeyboardSimulator()
        # Result depends on system tools
        result = kb.is_available()
        assert isinstance(result, bool)

    def test_list_requirements(self):
        """Test listing required tools."""
        requirements = KeyboardSimulator.list_requirements()
        assert isinstance(requirements, dict)
        assert "ydotool" in requirements
        assert "xclip" in requirements
