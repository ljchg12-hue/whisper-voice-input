#!/usr/bin/env python3
"""
마이크 진단 스크립트 v1.0
실시간으로 마이크 신호를 모니터링하고 문제를 진단합니다.
"""

import sys
import os
import time
import numpy as np

# Activate virtual environment
venv_path = os.path.expanduser("~/whisper_venv")
sys.path.insert(0, os.path.join(venv_path, "lib/python3.12/site-packages"))

import sounddevice as sd


def list_input_devices():
    """입력 장치 목록 출력"""
    print("\n📋 사용 가능한 입력 장치:")
    print("-" * 60)
    devices = sd.query_devices()
    input_devices = []
    for i, d in enumerate(devices):
        if d['max_input_channels'] > 0:
            default_marker = " ← 기본" if i == sd.default.device[0] else ""
            print(f"  [{i}] {d['name']}")
            print(f"      채널: {d['max_input_channels']}, "
                  f"샘플레이트: {int(d['default_samplerate'])}Hz{default_marker}")
            input_devices.append(i)
    return input_devices


def realtime_monitor(device=None, duration=10):
    """실시간 오디오 레벨 모니터링"""
    sample_rate = 44100
    block_size = 1024

    print(f"\n🎤 실시간 모니터링 시작 ({duration}초)")
    print("   마이크에 대고 말하거나 톡톡 두드려보세요!")
    print("-" * 60)
    print("레벨:  |" + " " * 50 + "|")

    max_seen = 0
    start_time = time.time()

    def callback(indata, frames, time_info, status):
        nonlocal max_seen
        if status:
            print(f"상태: {status}")

        rms = np.sqrt(np.mean(indata**2))
        peak = np.max(np.abs(indata))
        max_seen = max(max_seen, peak)

        # Visual bar (scaled for typical mic levels)
        bar_len = int(min(rms * 200, 50))
        bar = "█" * bar_len + "░" * (50 - bar_len)

        # Status indicator
        if rms > 0.1:
            status_icon = "🟢"
        elif rms > 0.03:
            status_icon = "🟡"
        elif rms > 0.01:
            status_icon = "🟠"
        else:
            status_icon = "⚪"

        elapsed = time.time() - start_time
        print(f"\r{status_icon} {elapsed:5.1f}s |{bar}| RMS={rms:.4f} Peak={peak:.4f}",
              end="", flush=True)

    try:
        with sd.InputStream(device=device, channels=1, samplerate=sample_rate,
                           blocksize=block_size, callback=callback):
            sd.sleep(int(duration * 1000))
    except Exception as e:
        print(f"\n❌ 오류: {e}")
        return False

    print(f"\n\n📊 결과: 최대 Peak = {max_seen:.4f}")

    if max_seen > 0.3:
        print("✅ 마이크 정상 작동!")
        return True
    elif max_seen > 0.1:
        print("⚠️ 신호가 약합니다. 마이크 볼륨을 높이거나 가까이 대세요.")
        return True
    elif max_seen > 0.02:
        print("⚠️ 매우 약한 신호. 마이크 연결 상태를 확인하세요.")
        return False
    else:
        print("❌ 신호 없음. 마이크가 연결되지 않았거나 고장났을 수 있습니다.")
        return False


def continuous_monitor(device=None):
    """무한 실시간 모니터링 - 마이크 버튼 테스트용"""
    sample_rate = 44100
    block_size = 1024

    print("\n" + "=" * 70)
    print("🎤 무한 실시간 모니터 (마이크 버튼 테스트용)")
    print("=" * 70)
    print("마이크 버튼을 누르면서 레벨 변화를 확인하세요!")
    print("Ctrl+C를 눌러 종료")
    print("-" * 70)
    print()
    print("  상태  │ 레벨 미터                                        │ 수치")
    print("────────┼──────────────────────────────────────────────────┼─────────────")

    max_seen = 0
    baseline_rms = 0.02  # 초기 노이즈 플로어 추정치
    samples_count = 0
    noise_sum = 0

    def callback(indata, frames, time_info, status):
        nonlocal max_seen, baseline_rms, samples_count, noise_sum

        rms = np.sqrt(np.mean(indata**2))
        peak = np.max(np.abs(indata))
        max_seen = max(max_seen, peak)

        # 노이즈 플로어 계산 (처음 20샘플로 기준선 설정)
        if samples_count < 20:
            noise_sum += rms
            samples_count += 1
            if samples_count == 20:
                baseline_rms = noise_sum / 20

        # 신호 대 노이즈 비율 계산
        signal_above_noise = max(0, rms - baseline_rms)
        snr = signal_above_noise / baseline_rms if baseline_rms > 0 else 0

        # Visual bar (scaled for better visibility)
        bar_len = int(min(rms * 300, 50))
        bar = "█" * bar_len + "░" * (50 - bar_len)

        # 상태 표시 - 신호 강도에 따라
        if rms > 0.15:
            status_text = "🔊 강함  "
            status_color = "\033[92m"  # 초록색
        elif rms > 0.05:
            status_text = "🔉 중간  "
            status_color = "\033[93m"  # 노란색
        elif rms > baseline_rms * 2:
            status_text = "🔈 약함  "
            status_color = "\033[94m"  # 파란색
        else:
            status_text = "🔇 무음  "
            status_color = "\033[90m"  # 회색

        reset_color = "\033[0m"

        # 변화 감지 표시
        change_indicator = ""
        if snr > 3:
            change_indicator = " ⬆️ 입력감지!"
        elif snr > 1.5:
            change_indicator = " ↑"

        print(f"\r{status_color}{status_text}{reset_color}│{bar}│ RMS={rms:.4f} Peak={peak:.4f}{change_indicator}   ",
              end="", flush=True)

    try:
        with sd.InputStream(device=device, channels=1, samplerate=sample_rate,
                           blocksize=block_size, callback=callback):
            while True:
                sd.sleep(100)  # 무한 루프
    except KeyboardInterrupt:
        print("\n")
        print("-" * 70)
        print(f"📊 세션 결과: 최대 Peak = {max_seen:.4f}")
        print(f"📊 기준 노이즈: {baseline_rms:.4f}")

        if max_seen > 0.3:
            print("✅ 마이크 신호 감지됨! 마이크가 작동합니다.")
        elif max_seen > baseline_rms * 3:
            print("⚠️ 약한 신호가 감지되었습니다. 볼륨을 높이거나 마이크를 가까이 대세요.")
        else:
            print("❌ 노이즈 외 신호 없음. 마이크 버튼이 활성화되어 있는지 확인하세요.")
        print("=" * 70)


def record_and_analyze(device=None, duration=5):
    """녹음 후 상세 분석"""
    sample_rate = 44100

    print(f"\n🔴 녹음 중... ({duration}초)")
    print("   마이크에 대고 말씀하세요!")

    audio = sd.rec(int(duration * sample_rate), samplerate=sample_rate,
                   channels=1, dtype='float32', device=device)
    sd.wait()
    audio = audio.flatten()

    print("\n📊 초별 분석:")
    print("-" * 60)

    for sec in range(duration):
        start = sec * sample_rate
        end = (sec + 1) * sample_rate
        sec_audio = audio[start:end]
        rms = np.sqrt(np.mean(sec_audio**2))
        peak = np.max(np.abs(sec_audio))
        bar = "█" * int(min(rms * 200, 50))
        print(f"  초 {sec+1}: RMS={rms:.4f} Peak={peak:.4f} |{bar}")

    total_rms = np.sqrt(np.mean(audio**2))
    total_peak = np.max(np.abs(audio))

    print("-" * 60)
    print(f"📈 전체: RMS={total_rms:.4f}, Peak={total_peak:.4f}")

    return audio, sample_rate


def diagnose_hardware():
    """하드웨어 진단 정보 출력"""
    print("\n🔧 하드웨어 진단")
    print("=" * 60)

    # ALSA info
    try:
        import subprocess
        result = subprocess.run(['arecord', '-l'], capture_output=True, text=True)
        print("\n[ALSA 캡처 장치]")
        print(result.stdout if result.stdout else "  장치 없음")
    except Exception:
        print("  ALSA 정보를 가져올 수 없습니다.")

    # Check mixer levels
    try:
        result = subprocess.run(['amixer', '-c', '2', 'sget', 'Capture'],
                               capture_output=True, text=True)
        print("\n[Capture 볼륨]")
        for line in result.stdout.split('\n'):
            if 'Capture' in line or '%' in line:
                print(f"  {line.strip()}")
    except Exception:
        pass

    # PipeWire volume
    try:
        result = subprocess.run(['wpctl', 'get-volume', '@DEFAULT_SOURCE@'],
                               capture_output=True, text=True)
        print(f"\n[PipeWire 소스 볼륨]")
        print(f"  {result.stdout.strip()}")
    except Exception:
        pass

    print("\n" + "=" * 60)


def main():
    print("=" * 60)
    print("🎤 마이크 진단 도구 v1.0")
    print("=" * 60)

    # List devices
    input_devices = list_input_devices()

    if not input_devices:
        print("\n❌ 입력 장치를 찾을 수 없습니다!")
        return

    # Hardware diagnosis
    diagnose_hardware()

    # Menu
    while True:
        print("\n📌 메뉴:")
        print("  1. 실시간 모니터링 (10초)")
        print("  2. 녹음 및 분석 (5초)")
        print("  3. 장치 목록 새로고침")
        print("  4. 볼륨 최대화 시도")
        print("  5. 🆕 무한 모니터 (마이크 버튼 테스트)")
        print("  q. 종료")

        choice = input("\n선택: ").strip().lower()

        if choice == '1':
            realtime_monitor(duration=10)
        elif choice == '2':
            record_and_analyze(duration=5)
        elif choice == '3':
            list_input_devices()
        elif choice == '5':
            continuous_monitor()
        elif choice == '4':
            try:
                import subprocess
                # ALSA
                subprocess.run(['amixer', '-c', '2', 'sset', 'Capture', '100%', 'cap'],
                              capture_output=True)
                subprocess.run(['amixer', '-c', '2', 'sset', 'Rear Mic Boost', '100%'],
                              capture_output=True)
                subprocess.run(['amixer', '-c', '2', 'sset', 'Front Mic Boost', '100%'],
                              capture_output=True)
                # PipeWire
                subprocess.run(['wpctl', 'set-volume', '@DEFAULT_SOURCE@', '1.5'],
                              capture_output=True)
                print("✅ 볼륨 최대화 완료!")
            except Exception as e:
                print(f"❌ 오류: {e}")
        elif choice == 'q':
            print("\n👋 종료합니다.")
            break
        else:
            print("❓ 알 수 없는 선택입니다.")


if __name__ == "__main__":
    main()
