#!/usr/bin/env python3
"""
Linux Voice Input Tool v1.0
SuperWhisper-like voice-to-text for Linux using faster-whisper

Usage:
    python voice_input.py              # Interactive mode
    python voice_input.py --record 5   # Record 5 seconds and transcribe
    python voice_input.py --stream     # Streaming mode (real-time)
"""

import sys
import os
import argparse
import time
import wave
import numpy as np
from threading import Thread
from queue import Queue

# Activate virtual environment
venv_path = os.path.expanduser("~/whisper_venv")
sys.path.insert(0, os.path.join(venv_path, "lib/python3.12/site-packages"))

import sounddevice as sd
from scipy import signal
from faster_whisper import WhisperModel


class VoiceInput:
    """Voice input handler with whisper transcription"""

    def __init__(self, model_size="base", device="cuda", compute_type="float16"):
        print(f"🔄 모델 로딩 중: {model_size}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
        print("✅ 모델 로딩 완료")

        # Audio settings
        self.sample_rate = 16000  # Whisper expects 16kHz
        self.native_rate = 44100  # Recording rate
        self.channels = 1

        # Streaming state
        self.recording = False
        self.audio_queue = Queue()

    def record(self, duration=5, normalize=True):
        """Record audio for specified duration"""
        print(f"\n🔴 녹음 시작... ({duration}초)")

        # Record at native rate
        audio = sd.rec(
            int(duration * self.native_rate),
            samplerate=self.native_rate,
            channels=self.channels,
            dtype='float32'
        )
        sd.wait()
        audio = audio.flatten()

        print(f"✅ 녹음 완료: {len(audio)} 샘플")

        # Resample to 16kHz for Whisper
        if self.native_rate != self.sample_rate:
            num_samples = int(len(audio) * self.sample_rate / self.native_rate)
            audio = signal.resample(audio, num_samples).astype(np.float32)
            print(f"📊 리샘플링: {self.native_rate}Hz → {self.sample_rate}Hz")

        # Normalize if needed
        if normalize:
            rms = np.sqrt(np.mean(audio**2))
            if rms > 0.001 and rms < 0.2:
                gain = 0.3 / rms
                audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)
                print(f"📈 정규화: 게인 {gain:.2f}x")

        # Audio stats
        rms = np.sqrt(np.mean(audio**2))
        peak = np.max(np.abs(audio))
        print(f"📊 오디오: RMS={rms:.4f}, Peak={peak:.4f}")

        return audio

    def transcribe(self, audio, language=None, task="transcribe"):
        """Transcribe audio using faster-whisper"""
        print("\n📝 음성 인식 중...")

        # Transcription options
        options = {
            "beam_size": 5,
            "vad_filter": True,  # Filter out silence
            "vad_parameters": {"min_silence_duration_ms": 500},
        }

        if language:
            options["language"] = language

        if task == "translate":
            options["task"] = "translate"

        segments, info = self.model.transcribe(audio, **options)
        segments = list(segments)

        print(f"   언어: {info.language} ({info.language_probability*100:.1f}%)")

        # Collect results
        result_text = ""
        for seg in segments:
            result_text += seg.text
            print(f"   [{seg.start:.2f}-{seg.end:.2f}] {seg.text}")

        return result_text.strip(), info

    def record_and_transcribe(self, duration=5, language=None):
        """Convenience method: record then transcribe"""
        audio = self.record(duration)
        return self.transcribe(audio, language)

    def streaming_callback(self, indata, frames, time_info, status):
        """Callback for streaming recording"""
        if status:
            print(f"⚠️ {status}")
        self.audio_queue.put(indata.copy())

    def stream(self, chunk_duration=3, overlap=0.5, language="ko"):
        """
        Streaming transcription mode
        Processes audio in overlapping chunks for near-real-time transcription
        """
        print("\n🎙️ 스트리밍 모드 시작")
        print("   Ctrl+C를 눌러 중지")
        print("-" * 50)

        chunk_samples = int(chunk_duration * self.native_rate)
        overlap_samples = int(overlap * self.native_rate)
        audio_buffer = np.array([], dtype=np.float32)

        self.recording = True

        try:
            with sd.InputStream(
                samplerate=self.native_rate,
                channels=self.channels,
                dtype='float32',
                callback=self.streaming_callback,
                blocksize=1024
            ):
                while self.recording:
                    # Collect audio from queue
                    while not self.audio_queue.empty():
                        chunk = self.audio_queue.get()
                        audio_buffer = np.append(audio_buffer, chunk.flatten())

                    # Process when we have enough audio
                    if len(audio_buffer) >= chunk_samples:
                        # Take chunk for processing
                        chunk_audio = audio_buffer[:chunk_samples]
                        audio_buffer = audio_buffer[chunk_samples - overlap_samples:]

                        # Resample to 16kHz
                        num_samples = int(len(chunk_audio) * self.sample_rate / self.native_rate)
                        resampled = signal.resample(chunk_audio, num_samples).astype(np.float32)

                        # Quick RMS check
                        rms = np.sqrt(np.mean(resampled**2))
                        if rms > 0.01:  # Only transcribe if there's audio
                            # Normalize
                            if rms < 0.2:
                                gain = min(0.3 / rms, 10)
                                resampled = np.clip(resampled * gain, -1.0, 1.0).astype(np.float32)

                            # Transcribe
                            segments, info = self.model.transcribe(
                                resampled,
                                language=language,
                                beam_size=3,
                                vad_filter=True
                            )
                            segments = list(segments)

                            for seg in segments:
                                if seg.text.strip():
                                    print(f"📝 {seg.text.strip()}")

                    time.sleep(0.1)

        except KeyboardInterrupt:
            print("\n\n🛑 스트리밍 중지")
            self.recording = False


def save_wav(filename, audio, sample_rate):
    """Save audio to WAV file"""
    audio_int16 = (audio * 32767).astype(np.int16)
    with wave.open(filename, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())


def main():
    parser = argparse.ArgumentParser(description="Linux Voice Input Tool")
    parser.add_argument("--record", type=int, help="Record and transcribe for N seconds")
    parser.add_argument("--stream", action="store_true", help="Streaming mode")
    parser.add_argument("--model", default="base", help="Whisper model (tiny/base/small/medium/large)")
    parser.add_argument("--language", default=None, help="Language code (ko, en, etc.)")
    parser.add_argument("--translate", action="store_true", help="Translate to English")
    parser.add_argument("--save", help="Save audio to file")

    args = parser.parse_args()

    print("=" * 50)
    print("🎤 Linux Voice Input Tool v1.0")
    print("=" * 50)

    # Initialize
    vi = VoiceInput(model_size=args.model)

    if args.stream:
        # Streaming mode
        vi.stream(language=args.language or "ko")

    elif args.record:
        # Single recording mode
        audio = vi.record(duration=args.record)

        if args.save:
            save_wav(args.save, audio, vi.sample_rate)
            print(f"💾 저장됨: {args.save}")

        task = "translate" if args.translate else "transcribe"
        text, info = vi.transcribe(audio, language=args.language, task=task)

        print("\n" + "=" * 50)
        print("📝 결과:")
        print(text if text else "(인식된 텍스트 없음)")
        print("=" * 50)

    else:
        # Interactive mode
        print("\n📌 사용법:")
        print("  r [초]    - 녹음 및 인식 (기본 5초)")
        print("  s         - 스트리밍 모드")
        print("  l [언어]  - 언어 설정 (ko, en, ja 등)")
        print("  q         - 종료")

        language = "ko"

        while True:
            try:
                cmd = input(f"\n[{language}] > ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                break

            if cmd.startswith('r'):
                parts = cmd.split()
                duration = int(parts[1]) if len(parts) > 1 else 5
                text, _ = vi.record_and_transcribe(duration, language)
                if text:
                    print(f"\n💬 {text}")

            elif cmd == 's':
                vi.stream(language=language)

            elif cmd.startswith('l'):
                parts = cmd.split()
                language = parts[1] if len(parts) > 1 else "ko"
                print(f"언어 설정: {language}")

            elif cmd == 'q':
                break

            else:
                print("❓ 알 수 없는 명령. r, s, l, q 중 선택하세요.")

        print("\n👋 종료")


if __name__ == "__main__":
    main()
