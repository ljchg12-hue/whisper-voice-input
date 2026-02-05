#!/usr/bin/env python3
"""
Linux Voice Input System Tray Application v2.0
Full-featured voice input with settings GUI, multiple modes, and customizable options.

Features:
- System tray indicator with mic level visualization
- Multiple recording modes: Push-to-talk, Toggle, VAD, Manual
- Settings window with customizable options
- Language and model selection
- Global hotkey customization
- Auto-start on Linux boot

Usage:
    python3 voice_input_tray.py              # Start system tray
    python3 voice_input_tray.py --autostart  # Install autostart entry
"""

import sys
import os
import time
import argparse
import threading
import subprocess
import json
from queue import Queue
from pathlib import Path

# Add virtual environment packages to path (for whisper, sounddevice, etc.)
# This allows using system Python (with GTK) + venv packages
venv_path = os.path.expanduser("~/whisper_venv")
venv_site_packages = os.path.join(venv_path, "lib/python3.12/site-packages")
if venv_site_packages not in sys.path:
    sys.path.insert(0, venv_site_packages)

import numpy as np
import sounddevice as sd
from scipy import signal

# GTK imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AppIndicator3', '0.1')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, AppIndicator3, GLib, Gdk, GdkPixbuf, Pango

# Whisper imports
from faster_whisper import WhisperModel

# Global hotkey
from pynput import keyboard

# Config file path
CONFIG_PATH = Path.home() / ".config" / "voice-input" / "settings.json"

# Default settings
DEFAULT_SETTINGS = {
    "mode": "push_to_talk",  # push_to_talk, toggle, vad, manual
    "output_mode": "input",  # input (keyboard replacement), translation (subtitles), recording (clipboard)
    "hotkey": "ctrl+shift+space",
    "vad_sensitivity": 0.7,
    "language": "ko",  # ko, en, auto
    "model": "large-v3-turbo",  # tiny, base, small, medium, large-v3, large-v3-turbo
    "show_level_window": False,
    "translation_target": "en"  # Target language for translation mode
}


def load_settings():
    """Load settings from config file."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, 'r') as f:
                saved = json.load(f)
                settings = DEFAULT_SETTINGS.copy()
                settings.update(saved)
                return settings
        except Exception as e:
            print(f"Error loading settings: {e}")
    return DEFAULT_SETTINGS.copy()


def save_settings(settings):
    """Save settings to config file."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(CONFIG_PATH, 'w') as f:
            json.dump(settings, f, indent=2)
    except Exception as e:
        print(f"Error saving settings: {e}")


class AudioLevelMonitor:
    """Real-time audio level monitor for mic visualization."""

    def __init__(self, sample_rate=44100, block_size=1024):
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.rms_level = 0.0
        self.peak_level = 0.0
        self.is_monitoring = False
        self._stream = None
        self._lock = threading.Lock()
        self._level_callbacks = []

    def add_level_callback(self, callback):
        """Add a callback to be notified of level changes."""
        self._level_callbacks.append(callback)

    def remove_level_callback(self, callback):
        """Remove a level callback."""
        if callback in self._level_callbacks:
            self._level_callbacks.remove(callback)

    def _audio_callback(self, indata, frames, time_info, status):
        """Process audio data and update levels."""
        with self._lock:
            audio = indata.flatten()
            self.rms_level = np.sqrt(np.mean(audio**2))
            self.peak_level = np.max(np.abs(audio))

        # Notify callbacks (in main thread)
        level = self.get_level()
        for callback in self._level_callbacks:
            GLib.idle_add(callback, level)

    def start(self):
        """Start audio monitoring."""
        if self.is_monitoring:
            return

        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype='float32',
                blocksize=self.block_size,
                callback=self._audio_callback
            )
            self._stream.start()
            self.is_monitoring = True
        except Exception as e:
            print(f"Failed to start audio monitoring: {e}")

    def stop(self):
        """Stop audio monitoring."""
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self.is_monitoring = False
        self.rms_level = 0.0
        self.peak_level = 0.0

    def get_level(self):
        """Get current RMS level (0.0 - 1.0 normalized)."""
        with self._lock:
            # Normalize to 0-1 range (typical mic RMS is 0.001-0.3)
            return min(self.rms_level * 5, 1.0)

    def get_raw_rms(self):
        """Get raw RMS value."""
        with self._lock:
            return self.rms_level


class VoiceRecorder:
    """Voice recorder with whisper transcription."""

    def __init__(self, model_size="base", language="ko", device="cuda", compute_type="float16"):
        self.model_size = model_size
        self.language = language
        self.model = None
        self._load_model(model_size, device, compute_type)

        self.sample_rate = 16000  # Whisper expects 16kHz
        self.native_rate = 44100  # Recording rate
        self.recording = False
        self.audio_buffer = []
        self._stream = None
        self._lock = threading.Lock()

    def _load_model(self, model_size, device, compute_type):
        """Load or reload the Whisper model."""
        print(f"Loading Whisper model: {model_size}...")
        try:
            self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
            self.model_size = model_size
            print("Model loaded.")
        except Exception as e:
            print(f"Error loading model with CUDA, falling back to CPU: {e}")
            self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
            print("Model loaded (CPU mode).")

    def set_model(self, model_size):
        """Change the model size."""
        if model_size != self.model_size:
            self._load_model(model_size, "cuda", "float16")

    def set_language(self, language):
        """Set the recognition language."""
        self.language = language

    def _record_callback(self, indata, frames, time_info, status):
        """Collect audio data during recording."""
        with self._lock:
            if self.recording:
                self.audio_buffer.append(indata.copy())

    def start_recording(self):
        """Start voice recording."""
        if self.recording:
            return

        self.audio_buffer = []
        self.recording = True

        try:
            self._stream = sd.InputStream(
                samplerate=self.native_rate,
                channels=1,
                dtype='float32',
                blocksize=1024,
                callback=self._record_callback
            )
            self._stream.start()
        except Exception as e:
            print(f"Failed to start recording: {e}")
            self.recording = False

    def stop_recording(self):
        """Stop recording and return audio data."""
        if not self.recording:
            return None

        self.recording = False

        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        if not self.audio_buffer:
            return None

        # Concatenate audio
        audio = np.concatenate(self.audio_buffer).flatten()
        self.audio_buffer = []

        return audio

    def transcribe(self, audio):
        """Transcribe audio using Whisper."""
        if audio is None or len(audio) == 0:
            return ""

        # Resample to 16kHz
        num_samples = int(len(audio) * self.sample_rate / self.native_rate)
        audio = signal.resample(audio, num_samples).astype(np.float32)

        # Normalize
        rms = np.sqrt(np.mean(audio**2))
        if rms > 0.001 and rms < 0.2:
            gain = 0.3 / rms
            audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)

        # Transcribe options
        language = None if self.language == "auto" else self.language

        # Transcribe
        segments, info = self.model.transcribe(
            audio,
            language=language,
            beam_size=5,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500}
        )

        text = "".join(seg.text for seg in segments).strip()
        return text


class MicLevelWindow(Gtk.Window):
    """Floating window showing mic level orb visualization."""

    def __init__(self, audio_monitor):
        super().__init__(title="Mic Level")

        self.audio_monitor = audio_monitor
        self.orb_size = 100
        self.is_recording = False
        self.recording_mode = "idle"  # idle, listening, recording

        # Window setup
        self.set_default_size(self.orb_size + 20, self.orb_size + 20)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        self.set_accept_focus(False)  # CRITICAL: Don't steal keyboard focus
        self.set_focus_on_map(False)  # Don't take focus when shown

        # Make window transparent
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        # Position at bottom-right
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor()
        geometry = monitor.get_geometry()
        self.move(geometry.width - self.orb_size - 50, geometry.height - self.orb_size - 100)

        # Drawing area
        self.drawing_area = Gtk.DrawingArea()
        self.drawing_area.connect("draw", self.on_draw)
        self.add(self.drawing_area)

        # Drag support - using GTK built-in window move
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._on_button_press)

        # Update timer
        self._update_id = None

    def start_animation(self):
        """Start the orb animation."""
        if self._update_id is None:
            self._update_id = GLib.timeout_add(50, self._update)  # 20 FPS
            self.show_all()

    def stop_animation(self):
        """Stop the orb animation."""
        if self._update_id:
            GLib.source_remove(self._update_id)
            self._update_id = None
        self.hide()

    def set_mode(self, mode):
        """Set visual mode: idle, listening, recording."""
        self.recording_mode = mode
        self.queue_draw()

    def set_recording(self, is_recording):
        """Set recording state for visual feedback."""
        self.is_recording = is_recording
        self.recording_mode = "recording" if is_recording else "idle"
        self.queue_draw()

    def _update(self):
        """Update animation frame."""
        self.queue_draw()
        return True

    def on_draw(self, widget, cr):
        """Draw the mic level orb."""
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()

        # Clear background (transparent)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(0)  # CAIRO_OPERATOR_CLEAR
        cr.paint()
        cr.set_operator(2)  # CAIRO_OPERATOR_OVER

        # Get mic level
        level = self.audio_monitor.get_level()

        # Draw outer glow
        center_x, center_y = width / 2, height / 2
        radius = self.orb_size / 2

        # Pulsing effect based on level
        pulse = radius * (0.7 + 0.3 * level)

        # Color based on mode
        if self.recording_mode == "recording":
            # Recording: Red/Orange gradient
            r, g, b = 1.0, 0.3 + level * 0.4, 0.1
        elif self.recording_mode == "listening":
            # VAD Listening: Yellow/Orange
            r, g, b = 1.0, 0.7 + level * 0.3, 0.2
        else:
            # Idle/Monitoring: Green/Cyan gradient
            r, g, b = 0.1, 0.7 + level * 0.3, 0.5 + level * 0.5

        # Draw glow layers
        for i in range(5):
            alpha = (0.3 - i * 0.05) * (0.5 + level * 0.5)
            glow_radius = pulse + i * 5
            cr.set_source_rgba(r, g, b, alpha)
            cr.arc(center_x, center_y, glow_radius, 0, 2 * 3.14159)
            cr.fill()

        # Draw core orb
        cr.set_source_rgba(r, g, b, 0.9)
        cr.arc(center_x, center_y, pulse * 0.6, 0, 2 * 3.14159)
        cr.fill()

        # Draw highlight
        cr.set_source_rgba(1, 1, 1, 0.3 + level * 0.2)
        cr.arc(center_x - pulse * 0.2, center_y - pulse * 0.2, pulse * 0.2, 0, 2 * 3.14159)
        cr.fill()

        return True

    def _on_button_press(self, widget, event):
        """Handle mouse button press for dragging using GTK built-in."""
        if event.button == 1:  # Left click
            self.begin_move_drag(
                event.button,
                int(event.x_root),
                int(event.y_root),
                event.time
            )
        return True


class SubtitleWindow(Gtk.Window):
    """Floating subtitle window for translation/conversation mode."""

    def __init__(self):
        super().__init__(title="Voice Subtitle")

        self.set_default_size(600, 80)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        self.set_accept_focus(False)  # Don't steal keyboard focus
        self.set_focus_on_map(False)  # Don't take focus when shown

        # Make window semi-transparent
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        # Position at bottom center
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor()
        geometry = monitor.get_geometry()
        self.move((geometry.width - 600) // 2, geometry.height - 120)

        # Main container
        self.main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.main_box.set_margin_start(10)
        self.main_box.set_margin_end(10)
        self.main_box.set_margin_top(10)
        self.main_box.set_margin_bottom(10)
        self.add(self.main_box)

        # Original text label
        self.original_label = Gtk.Label()
        self.original_label.set_markup("<span size='large' foreground='#FFFFFF'>...</span>")
        self.original_label.set_line_wrap(True)
        self.original_label.set_max_width_chars(60)
        self.main_box.pack_start(self.original_label, True, True, 0)

        # Translation label
        self.translation_label = Gtk.Label()
        self.translation_label.set_markup("<span size='medium' foreground='#AAFFAA'>...</span>")
        self.translation_label.set_line_wrap(True)
        self.translation_label.set_max_width_chars(60)
        self.main_box.pack_start(self.translation_label, True, True, 0)

        # Style with CSS
        css_provider = Gtk.CssProvider()
        css_provider.load_from_data(b"""
            window {
                background-color: rgba(0, 0, 0, 0.75);
                border-radius: 10px;
            }
        """)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.connect("draw", self._on_draw)

    def _on_draw(self, widget, cr):
        """Draw rounded rectangle background."""
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        radius = 10

        # Clear with transparency
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(0)  # CLEAR
        cr.paint()
        cr.set_operator(2)  # OVER

        # Draw rounded rectangle
        cr.set_source_rgba(0, 0, 0, 0.75)
        cr.move_to(radius, 0)
        cr.line_to(width - radius, 0)
        cr.arc(width - radius, radius, radius, -0.5 * 3.14159, 0)
        cr.line_to(width, height - radius)
        cr.arc(width - radius, height - radius, radius, 0, 0.5 * 3.14159)
        cr.line_to(radius, height)
        cr.arc(radius, height - radius, radius, 0.5 * 3.14159, 3.14159)
        cr.line_to(0, radius)
        cr.arc(radius, radius, radius, 3.14159, 1.5 * 3.14159)
        cr.close_path()
        cr.fill()

        return False

    def set_text(self, original, translation=None):
        """Set subtitle text."""
        # Escape markup characters
        original_safe = GLib.markup_escape_text(original)
        self.original_label.set_markup(f"<span size='large' foreground='#FFFFFF'>{original_safe}</span>")

        if translation:
            trans_safe = GLib.markup_escape_text(translation)
            self.translation_label.set_markup(f"<span size='medium' foreground='#AAFFAA'>{trans_safe}</span>")
            self.translation_label.show()
        else:
            self.translation_label.hide()

    def clear(self):
        """Clear subtitle text."""
        self.original_label.set_markup("<span size='large' foreground='#666666'>대기 중...</span>")
        self.translation_label.set_markup("")


class SettingsWindow(Gtk.Window):
    """Settings window for Voice Input configuration."""

    def __init__(self, app):
        super().__init__(title="Voice Input 설정")

        self.app = app
        self.settings = load_settings()

        self.set_default_size(400, 500)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(15)

        # Main container
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        self.add(main_box)

        # Title
        title_label = Gtk.Label()
        title_label.set_markup("<span size='large' weight='bold'>🎤 Voice Input 설정</span>")
        main_box.pack_start(title_label, False, False, 0)

        # Separator
        main_box.pack_start(Gtk.Separator(), False, False, 5)

        # Recording Mode Section
        mode_frame = Gtk.Frame(label="  작동 모드  ")
        mode_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        mode_box.set_border_width(10)
        mode_frame.add(mode_box)
        main_box.pack_start(mode_frame, False, False, 0)

        self.mode_buttons = {}
        modes = [
            ("push_to_talk", "푸시투톡 - 키를 누르고 있는 동안 녹음"),
            ("toggle", "토글 - 누르면 시작, 다시 누르면 종료"),
            ("vad", "VAD 자동감지 - 음성 감지 시 자동 녹음"),
            ("manual", "수동 - 트레이 메뉴에서 시작/종료")
        ]

        first_button = None
        for mode_id, mode_label in modes:
            if first_button is None:
                button = Gtk.RadioButton.new_with_label(None, mode_label)
                first_button = button
            else:
                button = Gtk.RadioButton.new_with_label_from_widget(first_button, mode_label)

            if self.settings["mode"] == mode_id:
                button.set_active(True)
            self.mode_buttons[mode_id] = button
            mode_box.pack_start(button, False, False, 0)

        # Output Mode Section (입력/번역/녹음)
        output_frame = Gtk.Frame(label="  출력 모드  ")
        output_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        output_box.set_border_width(10)
        output_frame.add(output_box)
        main_box.pack_start(output_frame, False, False, 0)

        self.output_buttons = {}
        output_modes = [
            ("input", "⌨️ 입력 모드 - 음성→텍스트를 바로 키보드 입력 (ydotool)"),
            ("translation", "🌐 번역/대화 모드 - 실시간 자막 + 번역 표시"),
            ("recording", "📋 녹음 모드 - AI 분석 후 클립보드에 복사")
        ]

        first_output = None
        for out_id, out_label in output_modes:
            if first_output is None:
                button = Gtk.RadioButton.new_with_label(None, out_label)
                first_output = button
            else:
                button = Gtk.RadioButton.new_with_label_from_widget(first_output, out_label)

            if self.settings.get("output_mode", "input") == out_id:
                button.set_active(True)
            self.output_buttons[out_id] = button
            output_box.pack_start(button, False, False, 0)

        # Translation target language (only for translation mode)
        trans_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        trans_row.set_margin_top(5)
        trans_label = Gtk.Label(label="번역 대상:")
        trans_label.set_width_chars(10)
        trans_row.pack_start(trans_label, False, False, 0)

        self.trans_combo = Gtk.ComboBoxText()
        self.trans_combo.append("en", "English")
        self.trans_combo.append("ko", "한국어")
        self.trans_combo.append("ja", "日本語")
        self.trans_combo.append("zh", "中文")
        self.trans_combo.set_active_id(self.settings.get("translation_target", "en"))
        trans_row.pack_start(self.trans_combo, True, True, 0)
        output_box.pack_start(trans_row, False, False, 0)

        # Hotkey Section
        hotkey_frame = Gtk.Frame(label="  단축키  ")
        hotkey_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hotkey_box.set_border_width(10)
        hotkey_frame.add(hotkey_box)
        main_box.pack_start(hotkey_frame, False, False, 0)

        hotkey_label = Gtk.Label(label="단축키:")
        hotkey_box.pack_start(hotkey_label, False, False, 0)

        self.hotkey_entry = Gtk.Entry()
        self.hotkey_entry.set_text(self.settings["hotkey"])
        self.hotkey_entry.set_editable(False)
        self.hotkey_entry.set_width_chars(20)
        hotkey_box.pack_start(self.hotkey_entry, True, True, 0)

        self.hotkey_btn = Gtk.Button(label="변경")
        self.hotkey_btn.connect("clicked", self.on_change_hotkey)
        hotkey_box.pack_start(self.hotkey_btn, False, False, 0)

        # VAD Sensitivity Section
        vad_frame = Gtk.Frame(label="  VAD 민감도  ")
        vad_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        vad_box.set_border_width(10)
        vad_frame.add(vad_box)
        main_box.pack_start(vad_frame, False, False, 0)

        self.vad_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.1, 1.0, 0.1)
        self.vad_scale.set_value(self.settings["vad_sensitivity"])
        self.vad_scale.set_digits(1)
        self.vad_scale.add_mark(0.3, Gtk.PositionType.BOTTOM, "낮음")
        self.vad_scale.add_mark(0.7, Gtk.PositionType.BOTTOM, "보통")
        self.vad_scale.add_mark(0.95, Gtk.PositionType.BOTTOM, "높음")
        vad_box.pack_start(self.vad_scale, False, False, 0)

        # Language and Model Section
        lang_model_frame = Gtk.Frame(label="  언어 및 모델  ")
        lang_model_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        lang_model_box.set_border_width(10)
        lang_model_frame.add(lang_model_box)
        main_box.pack_start(lang_model_frame, False, False, 0)

        # Language row
        lang_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lang_label = Gtk.Label(label="언어:")
        lang_label.set_width_chars(8)
        lang_label.set_xalign(0)
        lang_row.pack_start(lang_label, False, False, 0)

        self.lang_combo = Gtk.ComboBoxText()
        self.lang_combo.append("ko", "한국어")
        self.lang_combo.append("en", "English")
        self.lang_combo.append("ja", "日本語")
        self.lang_combo.append("zh", "中文")
        self.lang_combo.append("auto", "자동 감지")
        self.lang_combo.set_active_id(self.settings["language"])
        lang_row.pack_start(self.lang_combo, True, True, 0)
        lang_model_box.pack_start(lang_row, False, False, 0)

        # Model row
        model_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        model_label = Gtk.Label(label="모델:")
        model_label.set_width_chars(8)
        model_label.set_xalign(0)
        model_row.pack_start(model_label, False, False, 0)

        self.model_combo = Gtk.ComboBoxText()
        self.model_combo.append("tiny", "tiny (가장 빠름, 정확도 낮음)")
        self.model_combo.append("base", "base (빠름)")
        self.model_combo.append("small", "small (보통)")
        self.model_combo.append("medium", "medium (느림, 정확도 높음)")
        self.model_combo.append("large-v3", "large-v3 (정확도 최고)")
        self.model_combo.append("large-v3-turbo", "large-v3-turbo (권장 - 빠르고 정확)")
        self.model_combo.set_active_id(self.settings["model"])
        model_row.pack_start(self.model_combo, True, True, 0)
        lang_model_box.pack_start(model_row, False, False, 0)

        # Mic Level Section
        level_frame = Gtk.Frame(label="  마이크 레벨  ")
        level_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        level_box.set_border_width(10)
        level_frame.add(level_box)
        main_box.pack_start(level_frame, False, False, 0)

        # Level bar
        level_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.level_bar = Gtk.LevelBar()
        self.level_bar.set_min_value(0)
        self.level_bar.set_max_value(1.0)
        self.level_bar.set_value(0)
        self.level_bar.set_size_request(250, 20)
        level_row.pack_start(self.level_bar, True, True, 0)

        self.level_label = Gtk.Label(label="0%")
        self.level_label.set_width_chars(5)
        level_row.pack_start(self.level_label, False, False, 0)
        level_box.pack_start(level_row, False, False, 0)

        # Status label
        self.status_label = Gtk.Label(label="상태: 대기 중")
        self.status_label.set_xalign(0)
        level_box.pack_start(self.status_label, False, False, 0)

        # Register for level updates
        self.app.audio_monitor.add_level_callback(self._on_level_update)

        # Buttons
        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        button_box.set_halign(Gtk.Align.END)
        main_box.pack_start(button_box, False, False, 10)

        cancel_btn = Gtk.Button(label="취소")
        cancel_btn.connect("clicked", self.on_cancel)
        button_box.pack_start(cancel_btn, False, False, 0)

        save_btn = Gtk.Button(label="저장")
        save_btn.get_style_context().add_class("suggested-action")
        save_btn.connect("clicked", self.on_save)
        button_box.pack_start(save_btn, False, False, 0)

        # Hotkey recording state
        self.recording_hotkey = False
        self.recorded_keys = set()

        self.connect("destroy", self._on_destroy)
        self.show_all()

    def _on_level_update(self, level):
        """Update level bar when audio level changes."""
        self.level_bar.set_value(level)
        self.level_label.set_text(f"{int(level * 100)}%")

        if level > 0.1:
            self.status_label.set_text("상태: 입력 감지됨 ✓")
        else:
            self.status_label.set_text("상태: 대기 중")

    def _on_destroy(self, widget):
        """Cleanup when window is destroyed."""
        self.app.audio_monitor.remove_level_callback(self._on_level_update)

    def on_change_hotkey(self, button):
        """Start hotkey recording."""
        if not self.recording_hotkey:
            self.recording_hotkey = True
            self.recorded_keys = set()
            self.hotkey_entry.set_text("키 조합을 누르세요...")
            self.hotkey_btn.set_label("완료")

            # Connect key events
            self.connect("key-press-event", self._on_key_press)
            self.connect("key-release-event", self._on_key_release)
        else:
            self.recording_hotkey = False
            self.hotkey_btn.set_label("변경")

            # Build hotkey string
            if self.recorded_keys:
                key_names = []
                for key in sorted(self.recorded_keys, key=lambda x: (x != "ctrl", x != "shift", x != "alt")):
                    key_names.append(key)
                self.hotkey_entry.set_text("+".join(key_names))

    def _on_key_press(self, widget, event):
        """Record pressed keys."""
        if not self.recording_hotkey:
            return False

        key_name = Gdk.keyval_name(event.keyval).lower()

        # Normalize modifier names
        if "control" in key_name:
            key_name = "ctrl"
        elif "shift" in key_name and key_name != "shift":
            key_name = "shift"
        elif "alt" in key_name:
            key_name = "alt"

        self.recorded_keys.add(key_name)

        # Update display
        key_names = []
        for key in sorted(self.recorded_keys, key=lambda x: (x != "ctrl", x != "shift", x != "alt")):
            key_names.append(key)
        self.hotkey_entry.set_text("+".join(key_names))

        return True

    def _on_key_release(self, widget, event):
        """Handle key release."""
        return True

    def on_cancel(self, button):
        """Cancel and close window."""
        self.destroy()

    def on_save(self, button):
        """Save settings and close window."""
        # Get selected mode
        for mode_id, radio_btn in self.mode_buttons.items():
            if radio_btn.get_active():
                self.settings["mode"] = mode_id
                break

        # Get selected output mode
        for out_id, radio_btn in self.output_buttons.items():
            if radio_btn.get_active():
                self.settings["output_mode"] = out_id
                break

        # Get other settings
        self.settings["hotkey"] = self.hotkey_entry.get_text()
        self.settings["vad_sensitivity"] = self.vad_scale.get_value()
        self.settings["language"] = self.lang_combo.get_active_id()
        self.settings["model"] = self.model_combo.get_active_id()
        self.settings["translation_target"] = self.trans_combo.get_active_id()

        # Save to file
        save_settings(self.settings)

        # Apply settings to app
        self.app.apply_settings(self.settings)

        self.destroy()


class VoiceInputTray:
    """Main system tray application."""

    def __init__(self):
        self.settings = load_settings()

        # Components
        self.audio_monitor = AudioLevelMonitor()
        self.recorder = None  # Lazy load
        self.level_window = None
        self.settings_window = None
        self.subtitle_window = None  # For translation/conversation mode

        # State
        self.is_recording = False
        self.hotkey_pressed = False
        self.vad_active = False
        self.vad_triggered = False

        # Create indicator
        self.indicator = AppIndicator3.Indicator.new(
            "voice-input",
            "audio-input-microphone",
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_title("Voice Input")

        # Create menu
        self.menu = self._create_menu()
        self.indicator.set_menu(self.menu)

        # Setup global hotkey
        self._setup_hotkey()

        # Start audio monitoring
        self.audio_monitor.start()

        # VAD callback
        if self.settings["mode"] == "vad":
            self._start_vad_mode()

        # Update indicator periodically
        GLib.timeout_add(500, self._update_indicator)

    def _create_menu(self):
        """Create indicator menu."""
        menu = Gtk.Menu()

        # Status item
        self.status_item = Gtk.MenuItem(label="상태: 준비됨")
        self.status_item.set_sensitive(False)
        menu.append(self.status_item)

        # Mode info
        mode_names = {
            "push_to_talk": "푸시투톡",
            "toggle": "토글",
            "vad": "VAD 자동",
            "manual": "수동"
        }
        self.mode_item = Gtk.MenuItem(label=f"모드: {mode_names.get(self.settings['mode'], '?')}")
        self.mode_item.set_sensitive(False)
        menu.append(self.mode_item)

        menu.append(Gtk.SeparatorMenuItem())

        # Manual record controls
        self.start_item = Gtk.MenuItem(label="🎙️ 마이크 입력 시작")
        self.start_item.connect("activate", self.on_start_recording)
        menu.append(self.start_item)

        self.stop_item = Gtk.MenuItem(label="⏹️ 마이크 입력 중지")
        self.stop_item.connect("activate", self.on_stop_recording)
        self.stop_item.set_sensitive(False)
        menu.append(self.stop_item)

        menu.append(Gtk.SeparatorMenuItem())

        # Show/Hide level window
        self.level_toggle = Gtk.CheckMenuItem(label="🔊 마이크 레벨 표시")
        self.level_toggle.set_active(self.settings.get("show_level_window", False))
        self.level_toggle.connect("toggled", self.on_level_toggle)
        menu.append(self.level_toggle)

        menu.append(Gtk.SeparatorMenuItem())

        # Settings
        settings_item = Gtk.MenuItem(label="⚙️ 설정...")
        settings_item.connect("activate", self.on_open_settings)
        menu.append(settings_item)

        # Hotkey info
        self.hotkey_item = Gtk.MenuItem(label=f"단축키: {self.settings['hotkey']}")
        self.hotkey_item.set_sensitive(False)
        menu.append(self.hotkey_item)

        menu.append(Gtk.SeparatorMenuItem())

        # Quit
        quit_item = Gtk.MenuItem(label="❌ 종료")
        quit_item.connect("activate", self.on_quit)
        menu.append(quit_item)

        menu.show_all()
        return menu

    def _setup_hotkey(self):
        """Setup global hotkey listener."""
        self.current_keys = set()
        self._parse_hotkey(self.settings["hotkey"])

        self.hotkey_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release
        )
        self.hotkey_listener.start()
        print(f"Hotkey listener started: {self.settings['hotkey']}")

    def _parse_hotkey(self, hotkey_str):
        """Parse hotkey string into key set."""
        self.target_keys = set()
        parts = hotkey_str.lower().split("+")

        for part in parts:
            part = part.strip()
            if part in ("ctrl", "control"):
                self.target_keys.add(keyboard.Key.ctrl_l)
            elif part == "shift":
                self.target_keys.add(keyboard.Key.shift)
            elif part == "alt":
                self.target_keys.add(keyboard.Key.alt_l)
            elif part == "space":
                self.target_keys.add(keyboard.Key.space)
            elif len(part) == 1:
                self.target_keys.add(keyboard.KeyCode.from_char(part))

    def _normalize_key(self, key):
        """Normalize modifier keys."""
        if key == keyboard.Key.ctrl_r:
            return keyboard.Key.ctrl_l
        if key == keyboard.Key.shift_r or key == keyboard.Key.shift_l:
            return keyboard.Key.shift
        if key == keyboard.Key.alt_r:
            return keyboard.Key.alt_l
        return key

    def _on_key_press(self, key):
        """Handle key press."""
        normalized = self._normalize_key(key)
        self.current_keys.add(normalized)

        # Check if hotkey combination is pressed
        if self.target_keys.issubset(self.current_keys):
            if not self.hotkey_pressed:
                self.hotkey_pressed = True

                mode = self.settings["mode"]
                if mode == "push_to_talk":
                    GLib.idle_add(self._start_recording)
                elif mode == "toggle":
                    if self.is_recording:
                        GLib.idle_add(self._stop_recording)
                    else:
                        GLib.idle_add(self._start_recording)

    def _on_key_release(self, key):
        """Handle key release."""
        normalized = self._normalize_key(key)
        self.current_keys.discard(normalized)

        # Check if hotkey released (push-to-talk)
        if self.hotkey_pressed and not self.target_keys.issubset(self.current_keys):
            self.hotkey_pressed = False

            if self.settings["mode"] == "push_to_talk" and self.is_recording:
                GLib.idle_add(self._stop_recording)

    def _start_vad_mode(self):
        """Start VAD (Voice Activity Detection) mode."""
        self.vad_active = True
        self.vad_triggered = False
        self.audio_monitor.add_level_callback(self._vad_callback)

        if self.level_window:
            self.level_window.set_mode("listening")

        self._update_status("VAD 대기 중...")
        print("VAD mode started")

    def _stop_vad_mode(self):
        """Stop VAD mode."""
        self.vad_active = False
        self.audio_monitor.remove_level_callback(self._vad_callback)

    def _vad_callback(self, level):
        """VAD callback - detect voice activity."""
        if not self.vad_active:
            return

        threshold = self.settings["vad_sensitivity"]

        if level > threshold and not self.is_recording and not self.vad_triggered:
            # Voice detected - start recording
            self.vad_triggered = True
            GLib.idle_add(self._start_recording)
        elif level < threshold * 0.5 and self.is_recording and self.vad_triggered:
            # Silence detected - stop recording after short delay
            GLib.timeout_add(800, self._vad_stop_check)

    def _vad_stop_check(self):
        """Check if should stop VAD recording."""
        if not self.vad_active or not self.vad_triggered:
            return False

        level = self.audio_monitor.get_level()
        threshold = self.settings["vad_sensitivity"]

        if level < threshold * 0.5 and self.is_recording:
            self.vad_triggered = False
            self._stop_recording()

            # Continue listening
            if self.level_window:
                self.level_window.set_mode("listening")

        return False

    def _start_recording(self):
        """Start recording."""
        if self.is_recording:
            return

        print("Recording started...")
        self.is_recording = True
        self._update_status("음성 입력 중...")

        # Lazy load recorder
        if self.recorder is None:
            self.recorder = VoiceRecorder(
                model_size=self.settings["model"],
                language=self.settings["language"]
            )

        # Update UI
        if self.level_window:
            self.level_window.set_recording(True)

        self.start_item.set_sensitive(False)
        self.stop_item.set_sensitive(True)

        # Change indicator icon
        self.indicator.set_icon_full("audio-input-microphone", "Recording")

        # Start recording
        self.recorder.start_recording()

    def _stop_recording(self):
        """Stop recording and transcribe."""
        if not self.is_recording:
            return

        print("Recording stopped, transcribing...")
        self.is_recording = False
        self._update_status("인식 중...")

        # Update UI
        if self.level_window:
            self.level_window.set_recording(False)

        self.start_item.set_sensitive(True)
        self.stop_item.set_sensitive(False)

        # Stop recording
        if self.recorder:
            audio = self.recorder.stop_recording()

            if audio is not None and len(audio) > 0:
                # Transcribe in thread to avoid blocking UI
                threading.Thread(target=self._transcribe_and_type, args=(audio,), daemon=True).start()
            else:
                self._update_status("소리 없음")

        # Restore indicator icon
        self.indicator.set_icon_full("audio-input-microphone", "Voice Input")

    def _transcribe_and_type(self, audio):
        """Transcribe audio and handle based on output mode."""
        try:
            text = self.recorder.transcribe(audio)

            if text:
                print(f"Transcribed: {text}")
                output_mode = self.settings.get("output_mode", "input")

                if output_mode == "input":
                    # 입력 모드: ydotool로 직접 키보드 입력
                    GLib.idle_add(self._update_status, f"입력: {text[:25]}...")
                    self._type_text(text)

                elif output_mode == "translation":
                    # 번역/대화 모드: 자막 창에 표시
                    GLib.idle_add(self._update_status, f"자막: {text[:25]}...")
                    GLib.idle_add(self._show_subtitle, text)

                elif output_mode == "recording":
                    # 녹음 모드: 클립보드에 복사
                    GLib.idle_add(self._update_status, f"복사됨: {text[:25]}...")
                    self._copy_to_clipboard(text)

            else:
                GLib.idle_add(self._update_status, "음성 인식 실패")
        except Exception as e:
            print(f"Transcription error: {e}")
            GLib.idle_add(self._update_status, f"오류: {str(e)[:20]}")

    def _detect_display_server(self):
        """Detect if running on X11 or Wayland."""
        # Check XDG_SESSION_TYPE first
        session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
        if session_type == "wayland":
            return "wayland"
        elif session_type == "x11":
            return "x11"

        # Fallback: check for WAYLAND_DISPLAY
        if os.environ.get("WAYLAND_DISPLAY"):
            return "wayland"

        # Fallback: check for DISPLAY (X11)
        if os.environ.get("DISPLAY"):
            return "x11"

        return "unknown"

    def _type_text(self, text):
        """Type text using appropriate tool based on display server.

        CRITICAL: ydotool is ASCII-only and CANNOT handle Korean/Unicode!
        For Korean text input, we MUST use xdotool (X11) or wtype (Wayland).
        """
        if not text:
            print("_type_text: Empty text, skipping")
            return

        display_server = self._detect_display_server()
        print(f"Display server detected: {display_server}")
        print(f"Text to type: {text[:50]}{'...' if len(text) > 50 else ''}")

        # Check if text contains non-ASCII (Korean, etc.)
        has_unicode = any(ord(c) > 127 for c in text)
        if has_unicode:
            print("Text contains Unicode/Korean characters - using xdotool/wtype")

        success = False

        if display_server == "x11":
            # X11: Use xdotool (supports Korean/Unicode fully)
            success = self._type_with_xdotool(text)
            if not success and not has_unicode:
                # Fallback to ydotool only for ASCII text
                print("xdotool failed, trying ydotool (ASCII only)...")
                success = self._type_with_ydotool(text)
        else:
            # Wayland: Try wtype first (supports Unicode), then ydotool
            if has_unicode:
                success = self._type_with_wtype(text)
                if not success:
                    # ydotool won't work for Korean, but try anyway
                    print("wtype failed, trying ydotool (may not work for Korean)...")
                    success = self._type_with_ydotool(text)
            else:
                # ASCII text: ydotool works fine
                success = self._type_with_ydotool(text)
                if not success:
                    success = self._type_with_wtype(text)

        if not success:
            print(f"ERROR: Failed to type text with all available methods")
            self._notify("입력 실패", "텍스트를 입력할 수 없습니다")

    def _type_with_xdotool(self, text):
        """Type text using xdotool (X11, supports Korean/Unicode)."""
        try:
            # Get current window before typing
            result = subprocess.run(
                ["xdotool", "getactivewindow"],
                capture_output=True,
                text=True,
                timeout=2
            )
            active_window = result.stdout.strip() if result.returncode == 0 else None
            if active_window:
                print(f"Active window ID: {active_window}")

            # Small delay to ensure focus is stable
            time.sleep(0.05)

            # Type the text with xdotool
            # --clearmodifiers: Release Ctrl/Alt/Shift before typing
            # --delay: Delay between keystrokes (ms)
            result = subprocess.run(
                ["xdotool", "type", "--clearmodifiers", "--delay", "12", "--", text],
                capture_output=True,
                text=True,
                timeout=30  # Longer timeout for long texts
            )

            if result.returncode == 0:
                print(f"xdotool: Successfully typed {len(text)} characters")
                return True
            else:
                print(f"xdotool failed (exit {result.returncode}): {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            print("xdotool: Timeout expired")
            return False
        except FileNotFoundError:
            print("xdotool: Not installed")
            return False
        except Exception as e:
            print(f"xdotool exception: {e}")
            return False

    def _type_with_ydotool(self, text):
        """Type text using ydotool (Wayland, ASCII ONLY!).

        WARNING: ydotool can only handle ASCII characters!
        Korean and other Unicode text will be silently dropped!
        """
        try:
            # Check if ydotoold daemon is running
            result = subprocess.run(
                ["pgrep", "-x", "ydotoold"],
                capture_output=True,
                timeout=2
            )
            if result.returncode != 0:
                print("ydotool: ydotoold daemon not running")
                return False

            # Type the text
            # --key-delay: Delay between keystrokes (ms)
            result = subprocess.run(
                ["ydotool", "type", "--key-delay", "12", "--", text],
                capture_output=True,
                text=True,
                timeout=30
            )

            # CRITICAL: ydotool returns 0 even on errors! Check stderr.
            if result.returncode == 0 and "error:" not in result.stderr.lower():
                print(f"ydotool: Successfully typed {len(text)} characters")
                return True
            else:
                stderr = result.stderr.strip()
                print(f"ydotool failed: {stderr if stderr else 'unknown error'}")
                return False

        except subprocess.TimeoutExpired:
            print("ydotool: Timeout expired")
            return False
        except FileNotFoundError:
            print("ydotool: Not installed")
            return False
        except Exception as e:
            print(f"ydotool exception: {e}")
            return False

    def _type_with_wtype(self, text):
        """Type text using wtype (Wayland, supports Unicode)."""
        try:
            result = subprocess.run(
                ["wtype", "--", text],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                print(f"wtype: Successfully typed {len(text)} characters")
                return True
            else:
                print(f"wtype failed (exit {result.returncode}): {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            print("wtype: Timeout expired")
            return False
        except FileNotFoundError:
            print("wtype: Not installed")
            return False
        except Exception as e:
            print(f"wtype exception: {e}")
            return False

    def _copy_to_clipboard(self, text):
        """Copy text to clipboard (녹음 모드)."""
        try:
            # Try wl-copy first (Wayland)
            result = subprocess.run(
                ["wl-copy", text],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                print(f"wl-copy: Text copied to clipboard")
                self._notify("클립보드에 복사됨", text[:50] + "..." if len(text) > 50 else text)
                return
        except Exception:
            pass

        try:
            # Fallback to xclip (X11)
            proc = subprocess.Popen(
                ["xclip", "-selection", "clipboard"],
                stdin=subprocess.PIPE,
                timeout=5
            )
            proc.communicate(input=text.encode('utf-8'))
            print(f"xclip: Text copied to clipboard")
            self._notify("클립보드에 복사됨", text[:50] + "..." if len(text) > 50 else text)
        except Exception as e:
            print(f"Failed to copy to clipboard: {e}")

    def _notify(self, title, body):
        """Show desktop notification."""
        try:
            subprocess.run(
                ["notify-send", title, body, "-i", "audio-input-microphone"],
                capture_output=True,
                timeout=5
            )
        except Exception:
            pass

    def _show_subtitle(self, text):
        """Show text in subtitle window (번역/대화 모드)."""
        if self.subtitle_window is None:
            self.subtitle_window = SubtitleWindow()

        # Show subtitle with optional translation
        translation = None
        if self.settings.get("translation_target") and self.settings["translation_target"] != self.settings["language"]:
            # Translation could be added here using external API
            # For now, just show original text
            pass

        self.subtitle_window.set_text(text, translation)
        self.subtitle_window.show_all()

        # Auto-hide after 5 seconds
        if hasattr(self, '_subtitle_hide_id') and self._subtitle_hide_id:
            GLib.source_remove(self._subtitle_hide_id)
        self._subtitle_hide_id = GLib.timeout_add(5000, self._hide_subtitle)

    def _hide_subtitle(self):
        """Hide subtitle window after timeout."""
        if self.subtitle_window:
            self.subtitle_window.hide()
        self._subtitle_hide_id = None
        return False

    def _update_status(self, text):
        """Update status in menu."""
        self.status_item.set_label(f"상태: {text}")

    def _update_indicator(self):
        """Periodic indicator update."""
        if not self.is_recording:
            level = self.audio_monitor.get_level()
            if level > 0.1:
                self._update_status(f"레벨: {int(level * 100)}%")
        return True

    def on_start_recording(self, widget):
        """Manual start recording."""
        self._start_recording()

    def on_stop_recording(self, widget):
        """Manual stop recording."""
        self._stop_recording()

    def on_level_toggle(self, widget):
        """Toggle mic level window."""
        if widget.get_active():
            if self.level_window is None:
                self.level_window = MicLevelWindow(self.audio_monitor)
            self.level_window.start_animation()

            if self.vad_active:
                self.level_window.set_mode("listening")
        else:
            if self.level_window:
                self.level_window.stop_animation()

        # Save preference
        self.settings["show_level_window"] = widget.get_active()
        save_settings(self.settings)

    def on_open_settings(self, widget):
        """Open settings window."""
        if self.settings_window is None or not self.settings_window.get_visible():
            self.settings_window = SettingsWindow(self)

    def apply_settings(self, new_settings):
        """Apply new settings."""
        old_mode = self.settings["mode"]
        old_hotkey = self.settings["hotkey"]
        old_model = self.settings.get("model", "base")
        old_lang = self.settings.get("language", "ko")

        self.settings = new_settings

        # Update mode
        mode_names = {
            "push_to_talk": "푸시투톡",
            "toggle": "토글",
            "vad": "VAD 자동",
            "manual": "수동"
        }
        self.mode_item.set_label(f"모드: {mode_names.get(new_settings['mode'], '?')}")

        # Handle mode change
        if old_mode != new_settings["mode"]:
            if old_mode == "vad":
                self._stop_vad_mode()
            if new_settings["mode"] == "vad":
                self._start_vad_mode()

        # Update hotkey
        if old_hotkey != new_settings["hotkey"]:
            self._parse_hotkey(new_settings["hotkey"])
            self.hotkey_item.set_label(f"단축키: {new_settings['hotkey']}")

        # Update model/language
        if self.recorder:
            if old_model != new_settings["model"]:
                self.recorder.set_model(new_settings["model"])
            if old_lang != new_settings["language"]:
                self.recorder.set_language(new_settings["language"])

        self._update_status("설정 적용됨")
        print(f"Settings applied: mode={new_settings['mode']}, hotkey={new_settings['hotkey']}")

    def on_quit(self, widget):
        """Quit application."""
        self.cleanup()
        Gtk.main_quit()

    def cleanup(self):
        """Cleanup resources."""
        self.audio_monitor.stop()
        if self.hotkey_listener:
            self.hotkey_listener.stop()
        if self.level_window:
            self.level_window.stop_animation()
        if self.vad_active:
            self._stop_vad_mode()

    def run(self):
        """Run the application."""
        print("Voice Input Tray v2.0 started")
        print(f"Mode: {self.settings['mode']}")
        print(f"Hotkey: {self.settings['hotkey']}")
        Gtk.main()


def install_autostart():
    """Install autostart .desktop file."""
    autostart_dir = Path.home() / ".config" / "autostart"
    autostart_dir.mkdir(parents=True, exist_ok=True)

    desktop_file = autostart_dir / "voice-input.desktop"
    script_path = Path(__file__).resolve()

    content = f"""[Desktop Entry]
Type=Application
Name=Voice Input
Comment=Voice input tool with system tray and faster-whisper
Exec=/usr/bin/python3 {script_path}
Icon=audio-input-microphone
Terminal=false
Categories=Utility;AudioVideo;
StartupNotify=false
X-GNOME-Autostart-enabled=true
"""

    desktop_file.write_text(content)
    print(f"Autostart entry installed: {desktop_file}")
    print("Voice Input will start automatically on login.")


def main():
    parser = argparse.ArgumentParser(description="Voice Input System Tray v2.0")
    parser.add_argument("--autostart", action="store_true", help="Install autostart entry")
    args = parser.parse_args()

    if args.autostart:
        install_autostart()
        return

    # Check for required dependencies
    try:
        import gi
        gi.require_version('AppIndicator3', '0.1')
    except Exception as e:
        print(f"Error: Missing dependency - {e}")
        print("Install with: sudo apt install gir1.2-appindicator3-0.1")
        sys.exit(1)

    # Run application
    app = VoiceInputTray()
    try:
        app.run()
    except KeyboardInterrupt:
        app.cleanup()


if __name__ == "__main__":
    main()
