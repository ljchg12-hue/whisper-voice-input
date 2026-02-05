# 마이크 진단 보고서

## 시스템 정보

- **OS**: Ubuntu Linux
- **오디오 서버**: PipeWire 1.0.5
- **사운드 카드**: HDA Intel PCH (Card 2)
- **코덱**: Realtek ALC1220

## 사운드 카드 구성

| 카드 | 이름 | 용도 | 마이크 지원 |
|------|------|------|-------------|
| 0 | NVidia | HDMI 오디오 출력 | ❌ |
| 1 | USB Audio & HID | USB 오디오 출력 | ❌ (출력 전용) |
| 2 | HDA Intel PCH | 내장 사운드카드 | ✅ ALC1220 |

## HDA 코덱 신호 경로 분석

### Capture Mixer (Node 0x23)

```
입력 → Capture Mixer (0x23) → Audio Input (0x08) → ADC

연결 목록:
[0] 0x18 - Front Mic    [MUTED: 0x80 0x80]
[1] 0x19 - (unused)     [MUTED: 0x80 0x80]
[2] 0x1a - Rear Mic     [UNMUTED: 0x00 0x00] ✅
[3] 0x1b - Line In      [MUTED: 0x80 0x80]
...
```

### 진단 결과

| 항목 | 상태 | 설명 |
|------|------|------|
| PipeWire 소스 볼륨 | ✅ 150% | `wpctl get-volume @DEFAULT_SOURCE@` |
| ALSA Capture | ✅ 활성화 | Card 2 캡처 장치 정상 |
| Rear Mic 믹서 | ✅ 언뮤트 | Index 2 = [0x00 0x00] |
| Front Mic 믹서 | ⚠️ 뮤트됨 | Index 0 = [0x80 0x80] |
| ADC 신호 | ⚠️ 노이즈만 | RMS ≈ 0.015-0.017 |

## 테스트 결과

### 1. 시작 시 팝 노이즈 테스트
```
Peak = 0.8158 ← ADC 정상 작동 확인
```
ADC가 신호를 캡처할 수 있음을 확인했습니다.

### 2. 음성 녹음 테스트
```
초 1: RMS=0.0168 Peak=0.1044
초 2: RMS=0.0156 Peak=0.0946
초 3: RMS=0.0152 Peak=0.0904
초 4: RMS=0.0158 Peak=0.0983
초 5: RMS=0.0165 Peak=0.1012
```
일관된 노이즈 플로어만 캡처됨 - 음성 신호 없음

### 3. 파이프라인 테스트
```
✅ 모델 로딩 완료 (faster-whisper base)
✅ 녹음 완료: 132300 샘플
✅ 리샘플링: 44100Hz → 16000Hz
✅ 언어 감지: ko (100%)
⚠️ 세그먼트 수: 0 (음성 없음)
```
소프트웨어 파이프라인은 완전히 작동합니다.

## 결론

### 확인된 사항
1. ✅ 소프트웨어 파이프라인 완전 작동
   - sounddevice 녹음 정상
   - scipy 리샘플링 정상
   - faster-whisper 인식 정상
2. ✅ ADC 작동 확인 (시작 팝 Peak=0.8158)
3. ✅ 믹서 설정 정상 (Rear Mic 언뮤트)
4. ✅ PipeWire 볼륨 설정 정상 (150%)

### 문제점
- ❌ 실제 마이크 신호가 ADC에 도달하지 않음
- 노이즈 플로어만 캡처됨 (RMS ≈ 0.015)

### 권장 조치

1. **물리적 마이크 연결 확인**
   - Rear Mic 잭(분홍색)에 마이크가 올바르게 연결되어 있는지 확인
   - 마이크 케이블이 완전히 삽입되었는지 확인

2. **마이크 하드웨어 테스트**
   - 다른 기기(휴대폰, 다른 PC)에서 마이크 작동 테스트
   - 다른 마이크로 테스트

3. **BIOS 설정 확인**
   - 온보드 오디오 활성화 여부 확인
   - 마이크 입력 설정 확인

4. **진단 도구 사용**
   ```bash
   python mic_diagnostic.py
   # 메뉴에서 "1. 실시간 모니터링" 선택
   # 마이크에 대고 말하면서 신호 레벨 확인
   ```

## 사용된 도구

- `mic_diagnostic.py` - 실시간 마이크 레벨 모니터링
- `voice_input.py` - faster-whisper 통합 음성 입력 도구
- `arecord -l` - ALSA 캡처 장치 목록
- `wpctl` - PipeWire 볼륨 제어
- `amixer` - ALSA 믹서 제어

---
*보고서 생성일: 2026-02-05*
