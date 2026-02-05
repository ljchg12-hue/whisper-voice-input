"""Tests for audio recorder module."""

import numpy as np
import pytest

from src.audio.recorder import AudioRecorder


class TestAudioRecorder:
    """Test cases for AudioRecorder class."""

    def test_init(self):
        """Test initialization."""
        recorder = AudioRecorder()
        assert recorder.sample_rate == 16000
        assert recorder.channels == 1
        assert recorder.vad_threshold == 0.5

    def test_custom_params(self):
        """Test initialization with custom parameters."""
        recorder = AudioRecorder(
            sample_rate=22050,
            channels=2,
            vad_threshold=0.3,
            min_duration=1.0,
            max_duration=60.0,
        )

        assert recorder.sample_rate == 22050
        assert recorder.channels == 2
        assert recorder.vad_threshold == 0.3
        assert recorder.min_duration == 1.0
        assert recorder.max_duration == 60.0

    def test_list_devices(self):
        """Test listing audio devices."""
        recorder = AudioRecorder()
        devices = recorder.list_devices()

        assert isinstance(devices, list)
        # Should have at least one input device on most systems
        # (May fail in CI environment without audio)
        if devices:
            assert "name" in devices[0]
            assert "index" in devices[0]

    def test_calculate_audio_level(self):
        """Test audio level calculation."""
        recorder = AudioRecorder()

        # Silent audio
        silent = np.zeros(1000, dtype=np.float32)
        level = recorder.calculate_audio_level(silent)
        assert level == 0.0

        # Loud audio
        loud = np.ones(1000, dtype=np.float32) * 0.5
        level = recorder.calculate_audio_level(loud)
        assert level > 0.4

        # Empty audio
        empty = np.array([], dtype=np.float32)
        level = recorder.calculate_audio_level(empty)
        assert level == 0.0

    def test_trim_silence(self):
        """Test silence trimming."""
        recorder = AudioRecorder(vad_threshold=0.1)

        # Create audio with silence at start and end
        silence = np.zeros(1000, dtype=np.float32)
        speech = np.ones(1000, dtype=np.float32) * 0.5
        audio = np.concatenate([silence, speech, silence])

        # Trim silence
        trimmed = recorder.trim_silence(audio)

        # Should be shorter than original
        assert len(trimmed) < len(audio)
        # Should still contain speech portion
        assert len(trimmed) >= len(speech) * 0.8

    def test_recording_state(self):
        """Test recording state management."""
        recorder = AudioRecorder()

        assert not recorder.is_recording()

        recorder.start_recording()
        assert recorder.is_recording()

        audio = recorder.stop_recording()
        assert not recorder.is_recording()
        # Audio might be None if no input available
        assert audio is None or isinstance(audio, np.ndarray)

    def test_stop_without_start(self):
        """Test stopping recording without starting."""
        recorder = AudioRecorder()
        audio = recorder.stop_recording()
        assert audio is None

    @pytest.mark.skipif(
        not AudioRecorder().list_devices(),
        reason="No audio devices available",
    )
    def test_record_duration(self):
        """Test recording for specific duration."""
        recorder = AudioRecorder()

        # Record for 0.1 seconds
        audio = recorder.record(duration=0.1)

        assert isinstance(audio, np.ndarray)
        assert audio.dtype == np.float32

        # Check approximate duration (allow 10% tolerance)
        expected_samples = int(0.1 * recorder.sample_rate)
        assert abs(len(audio) - expected_samples) < expected_samples * 0.1
