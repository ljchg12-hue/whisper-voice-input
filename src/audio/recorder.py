"""Audio recording with voice activity detection.

This module handles microphone audio capture with basic VAD
for detecting speech vs silence.
"""

import threading
import time

import numpy as np
import sounddevice as sd
from loguru import logger


class AudioRecorder:
    """Audio recorder with voice activity detection.

    Captures audio from microphone with configurable sample rate
    and basic energy-based voice activity detection.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 1024,
        device_index: int | None = None,
        vad_threshold: float = 0.5,
        min_duration: float = 0.5,
        max_duration: float = 30.0,
    ):
        """Initialize audio recorder.

        Args:
            sample_rate: Audio sample rate in Hz.
            channels: Number of audio channels (1 for mono).
            chunk_size: Size of audio chunks for processing.
            device_index: Input device index (None for default).
            vad_threshold: VAD energy threshold (0.0-1.0).
            min_duration: Minimum recording duration in seconds.
            max_duration: Maximum recording duration in seconds.
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.device_index = device_index
        self.vad_threshold = vad_threshold
        self.min_duration = min_duration
        self.max_duration = max_duration

        self._recording = False
        self._audio_buffer: list[np.ndarray] = []
        self._record_thread: threading.Thread | None = None
        self._stream: sd.InputStream | None = None
        self._lock = threading.Lock()

        # Verify audio device
        self._verify_device()

    def _verify_device(self) -> None:
        """Verify audio input device is available.

        Raises:
            RuntimeError: If no valid input device found.
        """
        try:
            devices = sd.query_devices()
            if self.device_index is None:
                # Use default input device
                default_device = sd.query_devices(kind="input")
                logger.info(f"Using default input device: {default_device['name']}")
            else:
                # Verify specified device exists
                if self.device_index >= len(devices):
                    raise RuntimeError(
                        f"Device index {self.device_index} out of range (0-{len(devices) - 1})"
                    )
                device_info = devices[self.device_index]
                logger.info(f"Using input device {self.device_index}: {device_info['name']}")

        except Exception as e:
            logger.error(f"Failed to verify audio device: {e}")
            raise RuntimeError(f"Audio device error: {e}") from e

    def list_devices(self) -> list[dict]:
        """Get list of available audio devices.

        Returns:
            List of device information dictionaries.
        """
        try:
            devices = sd.query_devices()
            input_devices = []
            for idx, device in enumerate(devices):
                if device["max_input_channels"] > 0:
                    input_devices.append(
                        {
                            "index": idx,
                            "name": device["name"],
                            "channels": device["max_input_channels"],
                            "sample_rate": device["default_samplerate"],
                        }
                    )
            return input_devices
        except Exception as e:
            logger.error(f"Failed to list devices: {e}")
            return []

    def record(self, duration: float | None = None) -> np.ndarray:
        """Record audio for specified duration.

        Args:
            duration: Recording duration in seconds. If None, records until stopped.

        Returns:
            Recorded audio as numpy array (float32, mono).

        Raises:
            RuntimeError: If recording fails.
        """
        if duration is None:
            duration = self.max_duration

        try:
            logger.debug(
                f"Recording audio: duration={duration}s, "
                f"sample_rate={self.sample_rate}, channels={self.channels}"
            )

            audio = sd.rec(
                int(duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                device=self.device_index,
            )

            sd.wait()  # Wait until recording is finished

            # Convert to mono if stereo
            if self.channels > 1:
                audio = np.mean(audio, axis=1)
            else:
                audio = audio.flatten()

            logger.debug(
                f"Recording complete: {len(audio)} samples, {len(audio) / self.sample_rate:.2f}s"
            )

            return audio

        except Exception as e:
            logger.error(f"Recording failed: {e}")
            raise RuntimeError(f"Recording failed: {e}") from e

    def record_until_silence(self, silence_duration: float = 0.5) -> np.ndarray:
        """Record audio until silence is detected.

        Args:
            silence_duration: Duration of silence to stop recording (seconds).

        Returns:
            Recorded audio as numpy array.
        """
        logger.debug("Starting recording with silence detection")
        self._audio_buffer = []
        self._recording = True

        silence_samples = int(silence_duration * self.sample_rate)
        silence_counter = 0
        start_time = time.time()

        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                device=self.device_index,
                blocksize=self.chunk_size,
            ) as stream:
                while self._recording:
                    # Read audio chunk
                    chunk, overflowed = stream.read(self.chunk_size)

                    if overflowed:
                        logger.warning("Audio buffer overflow")

                    # Convert to mono if needed
                    if self.channels > 1:
                        chunk = np.mean(chunk, axis=1)
                    else:
                        chunk = chunk.flatten()

                    self._audio_buffer.append(chunk)

                    # Check for silence using energy
                    energy = np.sqrt(np.mean(chunk**2))
                    is_silent = energy < self.vad_threshold

                    if is_silent:
                        silence_counter += len(chunk)
                    else:
                        silence_counter = 0

                    # Stop if silence detected
                    elapsed = time.time() - start_time
                    if silence_counter >= silence_samples and elapsed >= self.min_duration:
                        logger.debug(f"Silence detected after {elapsed:.2f}s")
                        break

                    # Stop if max duration reached
                    if elapsed >= self.max_duration:
                        logger.debug(f"Max duration reached: {self.max_duration}s")
                        break

            # Combine all chunks
            audio = np.concatenate(self._audio_buffer)
            logger.debug(f"Recording complete: {len(audio) / self.sample_rate:.2f}s")

            return audio

        except Exception as e:
            logger.error(f"Recording with silence detection failed: {e}")
            raise RuntimeError(f"Recording failed: {e}") from e

        finally:
            self._recording = False
            self._audio_buffer = []

    def start_recording(self) -> None:
        """Start recording (for manual stop control).

        Opens an audio input stream and starts capturing audio in a background thread.
        Call stop_recording() to stop and retrieve the audio data.
        """
        if self._recording:
            logger.warning("Recording already in progress")
            return

        self._recording = True
        self._audio_buffer = []

        # Start recording in background thread
        self._record_thread = threading.Thread(target=self._record_loop, daemon=True)
        self._record_thread.start()
        logger.debug("Recording started")

    def _record_loop(self) -> None:
        """Background recording loop that captures audio chunks."""
        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                device=self.device_index,
                blocksize=self.chunk_size,
            ) as stream:
                self._stream = stream
                start_time = time.time()

                while self._recording:
                    # Read audio chunk
                    chunk, overflowed = stream.read(self.chunk_size)

                    if overflowed:
                        logger.warning("Audio buffer overflow")

                    # Convert to mono if needed
                    if self.channels > 1:
                        chunk = np.mean(chunk, axis=1)
                    else:
                        chunk = chunk.flatten()

                    # Thread-safe buffer append
                    with self._lock:
                        self._audio_buffer.append(chunk)

                    # Check max duration
                    elapsed = time.time() - start_time
                    if elapsed >= self.max_duration:
                        logger.debug(f"Max duration reached: {self.max_duration}s")
                        self._recording = False
                        break

        except Exception as e:
            logger.error(f"Recording loop error: {e}")
            self._recording = False
        finally:
            self._stream = None

    def stop_recording(self) -> np.ndarray | None:
        """Stop recording and return audio.

        Returns:
            Recorded audio or None if no audio recorded.
        """
        self._recording = False

        # Wait for recording thread to finish
        if self._record_thread is not None:
            self._record_thread.join(timeout=2.0)
            self._record_thread = None

        # Thread-safe buffer access
        with self._lock:
            if not self._audio_buffer:
                logger.warning("No audio recorded")
                return None

            audio = np.concatenate(self._audio_buffer)
            self._audio_buffer = []

        logger.debug(f"Recording stopped: {len(audio) / self.sample_rate:.2f}s")
        return audio

    def is_recording(self) -> bool:
        """Check if currently recording.

        Returns:
            True if recording in progress, False otherwise.
        """
        return self._recording

    def calculate_audio_level(self, audio: np.ndarray) -> float:
        """Calculate audio energy level.

        Args:
            audio: Audio data.

        Returns:
            RMS energy level (0.0-1.0).
        """
        if len(audio) == 0:
            return 0.0
        return float(np.sqrt(np.mean(audio**2)))

    def trim_silence(self, audio: np.ndarray, threshold: float | None = None) -> np.ndarray:
        """Trim silence from beginning and end of audio.

        Args:
            audio: Audio data.
            threshold: Silence threshold (uses VAD threshold if None).

        Returns:
            Trimmed audio.
        """
        if threshold is None:
            threshold = self.vad_threshold

        # Find non-silent regions
        energy = np.array(
            [
                np.sqrt(np.mean(audio[i : i + self.chunk_size] ** 2))
                for i in range(0, len(audio), self.chunk_size)
            ]
        )

        non_silent = energy > threshold

        if not np.any(non_silent):
            # All silence, return original
            return audio

        # Find start and end of non-silent region
        start_idx = np.argmax(non_silent) * self.chunk_size
        end_idx = (len(non_silent) - np.argmax(non_silent[::-1])) * self.chunk_size

        return audio[start_idx:end_idx]
