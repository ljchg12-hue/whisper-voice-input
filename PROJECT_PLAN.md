# Linux 음성 입력 도구 (Voice Input Assistant) - 프로젝트 계획서

## 📋 프로젝트 개요

### 목적
- Linux 환경에서 시스템 전역으로 사용 가능한 음성-텍스트 변환 도구 개발
- 키보드 입력을 대체할 수 있는 빠르고 정확한 음성 입력 시스템 구축
- 대화형 개발 환경에서 샘플로 활용 가능한 고품질 구현

### 핵심 가치
- **신속성**: Faster-Whisper를 활용한 실시간 응답
- **정확성**: Whisper large-v3를 통한 고품질 인식
- **다국어**: 한국어, 영어 등 다국어 지원
- **확장성**: 모듈화된 설계로 기능 확장 용이

## 🎯 요구사항 정의

### 기능 요구사항

#### 1. 음성 인식 (Voice Recognition)
- **듀얼 엔진 시스템**
  - Faster-Whisper: 실시간 응답용 (기본)
  - Whisper large-v3: 고정확도 필요 시
- **다국어 지원**: 한국어, 영어, 일본어, 중국어 등
- **모델 자동 다운로드**: 첫 실행 시 필요 모델 자동 설치
- **오프라인 동작**: 로컬 실행, 네트워크 불필요

#### 2. 음성 입력 트리거
- **단축키 방식** (기본)
  - 푸시-투-톡: 키를 누르고 있는 동안 녹음
  - 기본 단축키: `Ctrl+Shift+Space`
  - 사용자 정의 가능
- **확장 가능한 트리거**
  - 토글 모드: 한 번 누르면 시작, 다시 누르면 정지
  - VAD (Voice Activity Detection): 자동 음성 감지
  - 하드웨어 버튼: USB 풋 페달, 외부 버튼 지원 (향후)

#### 3. 텍스트 입력 방식
- **키보드 시뮬레이션** (기본)
  - ydotool 사용 (Wayland/X11 모두 지원)
  - xdotool 대체 지원 (X11 전용)
- **다중 입력 방식**
  - 클립보드 복사
  - 클립보드 + 자동 붙여넣기
  - 직접 입력 주입
  - 애플리케이션별 설정 가능

#### 4. 실시간 스트리밍 인식
- **스트리밍 모드**
  - 말하는 동안 실시간으로 텍스트 표시
  - 청크 단위 처리 (500ms 단위)
  - 문장 경계 자동 감지
- **버퍼링 전략**
  - 컨텍스트 유지를 위한 슬라이딩 윈도우
  - 중복 처리 방지

#### 5. 음성 명령어 처리
- **시스템 명령어**
  - "새 줄", "삭제", "실행 취소" 등
  - 특수 문자 입력: "마침표", "쉼표", "느낌표" 등
- **애플리케이션 제어**
  - "복사", "붙여넣기", "저장" 등
- **커스텀 매크로**
  - 사용자 정의 명령어 추가 가능
  - YAML 설정 파일로 관리

#### 6. 텍스트 후처리
- **자동 구두점 삽입**
  - 문장 끝 자동 감지
  - 쉼표, 마침표 위치 추론
- **대소문자 보정**
  - 문장 시작 대문자화
  - 고유명사 인식
- **띄어쓰기 보정**
  - 한국어 띄어쓰기 규칙 적용
  - 언어별 규칙 플러그인

#### 7. 히스토리 및 로깅
- **입력 히스토리**
  - 최근 입력 기록 저장
  - 재사용 및 편집 기능
- **통계 정보**
  - 사용 시간, 입력 횟수
  - 인식 정확도 트래킹
- **로그 관리**
  - 디버그 로그
  - 에러 추적
  - 로그 레벨 조정 가능

### 비기능 요구사항

#### 성능
- **응답 시간**
  - Faster-Whisper: 1초 이내 응답 목표
  - Whisper large-v3: 3초 이내 응답 목표
- **메모리 사용량**
  - Faster-Whisper: ~6GB VRAM
  - Whisper large-v3: ~10GB VRAM
  - 시스템 RAM: ~2GB
- **CPU 사용률**
  - 대기 중: <5%
  - 인식 중: <30% (GPU 사용 시)

#### 안정성
- **에러 처리**
  - Graceful degradation
  - 자동 재시작
  - 에러 로깅 및 알림
- **리소스 관리**
  - 메모리 누수 방지
  - GPU 메모리 자동 정리
  - 장시간 실행 안정성

#### 사용성
- **설치 편의성**
  - pip를 통한 간편 설치
  - 의존성 자동 해결
  - 첫 실행 설정 가이드
- **설정 관리**
  - YAML 설정 파일
  - GUI 설정 도구 (향후)
  - 프로필 시스템

## 🏗️ 시스템 아키텍처

### 전체 구조

```
┌─────────────────────────────────────────────────────────┐
│                   User Interface Layer                  │
│  - System Tray Icon                                     │
│  - Floating Widget (Phase 2)                            │
│  - Notification System                                  │
│  - GUI Settings (Phase 3)                               │
└────────────────┬────────────────────────────────────────┘
                 │
┌────────────────▼────────────────────────────────────────┐
│                  Application Layer                      │
│  ┌──────────────────────────────────────────────────┐  │
│  │ Main Controller                                   │  │
│  │  - Event Loop                                     │  │
│  │  - State Management                               │  │
│  │  - Configuration Manager                          │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────┬────────────────────────────────────────┘
                 │
┌────────────────▼────────────────────────────────────────┐
│                   Service Layer                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   Audio      │  │  Recognition │  │    Input     │ │
│  │   Service    │  │   Service    │  │   Service    │ │
│  │              │  │              │  │              │ │
│  │ - Recorder   │  │ - Whisper    │  │ - Keyboard   │ │
│  │ - VAD        │  │   Engine     │  │   Simulator  │ │
│  │ - Stream     │  │ - Model Mgr  │  │ - Clipboard  │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   Command    │  │     Text     │  │   History    │ │
│  │   Service    │  │  Processing  │  │   Service    │ │
│  │              │  │   Service    │  │              │ │
│  │ - Parser     │  │ - Post-proc  │  │ - Storage    │ │
│  │ - Executor   │  │ - Formatter  │  │ - Search     │ │
│  │ - Macros     │  │ - Language   │  │ - Stats      │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────┘
                 │
┌────────────────▼────────────────────────────────────────┐
│                 Infrastructure Layer                    │
│  - System Integration (hotkey, clipboard)               │
│  - GPU/CUDA Management                                  │
│  - File System (config, logs, models)                   │
│  - IPC (D-Bus, Unix Sockets)                            │
└─────────────────────────────────────────────────────────┘
```

### 모듈 설계

#### 1. Audio Module
```python
# src/audio/recorder.py
class AudioRecorder:
    - record_stream()      # 스트리밍 녹음
    - record_buffer()      # 버퍼 녹음
    - get_devices()        # 오디오 장치 목록

# src/audio/vad.py
class VoiceActivityDetector:
    - detect()            # 음성 활동 감지
    - set_threshold()     # 임계값 설정
```

#### 2. Recognition Module
```python
# src/recognition/base_engine.py
class BaseRecognitionEngine:
    - transcribe()        # 음성 → 텍스트
    - transcribe_stream() # 실시간 변환
    - get_languages()     # 지원 언어 목록

# src/recognition/faster_whisper_engine.py
class FasterWhisperEngine(BaseRecognitionEngine):
    - load_model()        # 모델 로드
    - switch_model()      # 모델 전환

# src/recognition/whisper_engine.py
class WhisperEngine(BaseRecognitionEngine):
    - load_model()
    - switch_model()
```

#### 3. Input Module
```python
# src/input/keyboard_sim.py
class KeyboardSimulator:
    - type_text()         # 텍스트 입력
    - press_key()         # 키 입력
    - get_backend()       # ydotool/xdotool

# src/input/clipboard.py
class ClipboardManager:
    - copy()              # 클립보드 복사
    - paste()             # 붙여넣기
```

#### 4. Command Module
```python
# src/commands/command_parser.py
class CommandParser:
    - parse()             # 명령어 파싱
    - register()          # 명령어 등록

# src/commands/actions.py
class ActionExecutor:
    - execute()           # 액션 실행
    - get_actions()       # 사용 가능 액션 목록
```

## 📦 기술 스택

### Core Dependencies

#### 음성 인식
- **faster-whisper** (v1.0+)
  - CTranslate2 기반, 4배 빠른 속도
  - VRAM 효율적
  - 공식 Whisper API 호환
- **openai-whisper** (v20231117+)
  - 고정확도 모드용
  - 대체 엔진으로 사용

#### 오디오 처리
- **sounddevice** (v0.5.5+)
  - PortAudio 바인딩
  - 크로스 플랫폼 지원
  - NumPy 통합
- **numpy** (v1.26+)
  - 오디오 데이터 처리
- **scipy** (v1.12+)
  - WAV 파일 처리
  - 신호 처리

#### 키보드 시뮬레이션
- **ydotool** (system package)
  - Wayland/X11 지원
  - uinput 기반
- **python-xlib** (X11 대체)
  - X11 직접 제어
  - xdotool 대체

#### GUI/시스템 통합
- **PyQt6** / **PySide6**
  - 시스템 트레이
  - 설정 GUI (Phase 3)
- **pynput**
  - 글로벌 단축키
  - 키보드/마우스 이벤트
- **pyperclip**
  - 클립보드 관리

#### 설정 및 유틸리티
- **PyYAML**
  - 설정 파일 관리
- **loguru**
  - 로깅 시스템
- **click**
  - CLI 인터페이스

### Development Tools
- **pytest**: 테스트 프레임워크
- **black**: 코드 포맷터
- **mypy**: 타입 체킹
- **ruff**: 린터

### System Requirements
- **OS**: Linux (Ubuntu 22.04+, Fedora 39+, Arch)
- **Python**: 3.10+
- **CUDA**: 12.0+ (선택, GPU 사용 시)
- **VRAM**: 8GB+ (권장: 12GB+)
- **RAM**: 8GB+
- **Disk**: 5GB+ (모델 저장 공간)

## 📁 프로젝트 구조

```
voice-input-linux/
├── README.md                 # 프로젝트 설명
├── LICENSE                   # MIT License
├── requirements.txt          # Python 의존성
├── requirements-dev.txt      # 개발 의존성
├── setup.py                  # 설치 스크립트
├── pyproject.toml           # 프로젝트 메타데이터
├── config.example.yaml      # 설정 예제
│
├── src/
│   ├── __init__.py
│   ├── main.py              # 진입점
│   ├── config.py            # 설정 관리
│   ├── controller.py        # 메인 컨트롤러
│   │
│   ├── audio/               # 오디오 처리
│   │   ├── __init__.py
│   │   ├── recorder.py      # 오디오 녹음
│   │   ├── vad.py           # 음성 활동 감지
│   │   └── stream.py        # 스트리밍 처리
│   │
│   ├── recognition/         # 음성 인식
│   │   ├── __init__.py
│   │   ├── base_engine.py   # 베이스 클래스
│   │   ├── faster_whisper_engine.py
│   │   ├── whisper_engine.py
│   │   ├── model_manager.py # 모델 다운로드/관리
│   │   └── streaming.py     # 실시간 인식
│   │
│   ├── input/               # 텍스트 입력
│   │   ├── __init__.py
│   │   ├── base_input.py    # 베이스 클래스
│   │   ├── keyboard_sim.py  # 키보드 시뮬레이션
│   │   ├── clipboard.py     # 클립보드 관리
│   │   └── detector.py      # 입력 방식 자동 감지
│   │
│   ├── commands/            # 명령어 처리
│   │   ├── __init__.py
│   │   ├── command_parser.py
│   │   ├── actions.py
│   │   ├── macros.py        # 사용자 정의 매크로
│   │   └── builtin.py       # 내장 명령어
│   │
│   ├── processing/          # 텍스트 후처리
│   │   ├── __init__.py
│   │   ├── punctuation.py   # 구두점 처리
│   │   ├── capitalization.py # 대소문자 처리
│   │   ├── spacing.py       # 띄어쓰기 처리
│   │   └── language/        # 언어별 규칙
│   │       ├── korean.py
│   │       ├── english.py
│   │       └── japanese.py
│   │
│   ├── ui/                  # 사용자 인터페이스
│   │   ├── __init__.py
│   │   ├── tray.py          # 시스템 트레이
│   │   ├── notification.py  # 알림
│   │   ├── widget.py        # 플로팅 위젯 (Phase 2)
│   │   └── settings_gui.py  # 설정 GUI (Phase 3)
│   │
│   ├── history/             # 히스토리 관리
│   │   ├── __init__.py
│   │   ├── storage.py       # 저장소
│   │   ├── search.py        # 검색
│   │   └── stats.py         # 통계
│   │
│   └── utils/               # 유틸리티
│       ├── __init__.py
│       ├── logger.py        # 로깅
│       ├── hotkey.py        # 단축키 관리
│       ├── system.py        # 시스템 정보
│       └── gpu.py           # GPU 관리
│
├── tests/                   # 테스트
│   ├── __init__.py
│   ├── conftest.py          # pytest 설정
│   ├── test_audio.py
│   ├── test_recognition.py
│   ├── test_input.py
│   ├── test_commands.py
│   └── test_processing.py
│
├── docs/                    # 문서
│   ├── installation.md      # 설치 가이드
│   ├── configuration.md     # 설정 가이드
│   ├── usage.md             # 사용법
│   ├── development.md       # 개발 가이드
│   └── api.md               # API 문서
│
├── scripts/                 # 유틸리티 스크립트
│   ├── install_deps.sh      # 의존성 설치
│   ├── download_models.py   # 모델 다운로드
│   └── setup_ydotool.sh     # ydotool 설정
│
├── configs/                 # 설정 예제
│   ├── default.yaml
│   ├── minimal.yaml
│   └── advanced.yaml
│
└── models/                  # 모델 저장 (gitignore)
    └── .gitkeep
```

## 🎯 단계별 구현 계획

### Phase 1: MVP (Minimum Viable Product) - 2주

#### 목표
기본 음성 입력 기능 구현 및 검증

#### 구현 항목

**Week 1: 핵심 기능**
- [ ] 프로젝트 구조 설정
- [ ] 기본 설정 시스템 (config.yaml)
- [ ] 오디오 녹음 (sounddevice)
  - 푸시-투-톡 녹음
  - WAV 파일 저장
- [ ] Faster-Whisper 통합
  - 모델 다운로드
  - 기본 인식 기능
- [ ] 키보드 시뮬레이션 (ydotool)
  - 텍스트 자동 입력
  - 특수 문자 처리

**Week 2: 통합 및 안정화**
- [ ] 메인 컨트롤러 구현
- [ ] 단축키 시스템 (pynput)
- [ ] 기본 에러 처리
- [ ] 로깅 시스템
- [ ] 터미널 UI
  - 상태 표시
  - 진행 상황
- [ ] 시스템 알림 통합
- [ ] 기본 테스트 작성
- [ ] README 및 설치 가이드

#### 성공 기준
- [ ] Ctrl+Shift+Space로 음성 입력 가능
- [ ] 한국어/영어 인식 동작
- [ ] 인식된 텍스트가 활성 창에 입력됨
- [ ] 5초 이내 응답 시간
- [ ] 안정적인 장시간 실행

### Phase 2: 고급 기능 - 3주

#### 목표
실시간 인식, 명령어 처리, 텍스트 후처리

#### 구현 항목

**Week 3: 실시간 스트리밍**
- [ ] 스트리밍 오디오 처리
- [ ] 실시간 Whisper 인식
- [ ] 청크 단위 처리
- [ ] 문장 경계 감지
- [ ] 중복 방지 로직

**Week 4: 명령어 시스템**
- [ ] 명령어 파서 구현
- [ ] 내장 명령어
  - 편집 명령 (삭제, 실행 취소)
  - 특수 문자 입력
  - 포맷팅 명령
- [ ] 사용자 정의 매크로
- [ ] 명령어 설정 파일

**Week 5: 텍스트 후처리**
- [ ] 구두점 자동 삽입
- [ ] 대소문자 보정
- [ ] 한국어 띄어쓰기
- [ ] 언어별 규칙 플러그인
- [ ] 플로팅 위젯 UI
  - 녹음 상태 표시
  - 텍스트 미리보기
  - 모델 전환 버튼

#### 성공 기준
- [ ] 실시간으로 텍스트 표시
- [ ] "새 줄" 같은 명령어 동작
- [ ] 자동 구두점 삽입
- [ ] 시각적 피드백

### Phase 3: 완성도 향상 - 2주

#### 목표
히스토리, GUI, 최적화

#### 구현 항목

**Week 6: 히스토리 및 통계**
- [ ] SQLite 기반 히스토리 저장
- [ ] 입력 기록 검색
- [ ] 사용 통계
- [ ] 인식 정확도 추적
- [ ] 로그 분석 도구

**Week 7: GUI 및 최적화**
- [ ] Qt 기반 설정 GUI
  - 모델 선택
  - 단축키 설정
  - 입력 방식 설정
  - 명령어 관리
- [ ] 성능 최적화
  - 메모리 사용량 감소
  - 응답 시간 개선
  - GPU 메모리 관리
- [ ] 패키징
  - pip 패키지
  - AppImage
  - Debian 패키지

#### 성공 기준
- [ ] 완전한 GUI 설정 인터페이스
- [ ] 히스토리 검색 및 재사용
- [ ] 1초 이내 응답 (Faster-Whisper)
- [ ] 배포 가능한 패키지

## 📚 참고 자료 및 영감

### 유사 프로젝트

#### Linux
- [**SoupaWhisper**](https://www.ksred.com/soupawhisper-how-i-replaced-superwhisper-on-linux/) - ~250줄 Python 스크립트, F12 홀드 방식
- [**WhisperNow**](https://github.com/shinglyu/WhisperNow) - faster-whisper 기반 Linux 도구
- [**voice-typing-linux**](https://github.com/GitJuhb/voice-typing-linux) - Wayland/X11 모두 지원
- [**nerd-dictation**](https://github.com/ideasman42/nerd-dictation) - VOSK 기반 오프라인 음성 입력

#### Mac (참고)
- **SuperWhisper** - Mac 음성 입력의 표준 (유료)
- YouTube 영상: [Mac 음성 입력 도구](https://www.youtube.com/watch?v=qwS0lBADIug)

### 기술 문서
- [faster-whisper GitHub](https://github.com/SYSTRAN/faster-whisper)
- [OpenAI Whisper 공식 문서](https://github.com/openai/whisper)
- [ydotool 문서](https://github.com/ReimuNotMoe/ydotool)
- [sounddevice 문서](https://python-sounddevice.readthedocs.io/)
- [Voice Typing on Ubuntu (Wayland)](https://alterflow.ai/blog/offline-voice-typing-on-ubuntu)

## 🚀 시작하기

### 개발 환경 설정

```bash
# 1. 저장소 클론 (향후)
git clone https://github.com/yourusername/voice-input-linux.git
cd voice-input-linux

# 2. 가상 환경 생성
python3 -m venv venv
source venv/bin/activate

# 3. 의존성 설치
pip install -r requirements-dev.txt

# 4. 시스템 패키지 설치 (Ubuntu/Debian)
sudo apt install -y \
    portaudio19-dev \
    python3-dev \
    ydotool \
    libxdo-dev

# 5. ydotool 설정
sudo systemctl enable ydotool
sudo systemctl start ydotool
sudo usermod -aG input $USER

# 6. 첫 실행 (모델 다운로드)
python -m src.main --setup

# 7. 테스트 실행
pytest tests/
```

### 빠른 시작 (Phase 1 MVP 완료 후)

```bash
# 기본 실행
python -m src.main

# 설정 파일 지정
python -m src.main --config config.yaml

# 디버그 모드
python -m src.main --debug

# 모델 선택
python -m src.main --model large-v3
```

## ⚙️ 설정 예제

### config.yaml

```yaml
# 기본 설정
general:
  language: ko              # 인식 언어
  log_level: INFO           # 로그 레벨

# 오디오 설정
audio:
  sample_rate: 16000        # 샘플링 레이트
  channels: 1               # 채널 수
  chunk_size: 1024          # 청크 크기
  vad_threshold: 0.5        # VAD 임계값

# 인식 엔진
recognition:
  engine: faster-whisper    # faster-whisper | whisper
  model: base               # tiny | base | small | medium | large-v3
  device: cuda              # cuda | cpu
  compute_type: float16     # float16 | int8 | float32

# 입력 방식
input:
  method: keyboard          # keyboard | clipboard | clipboard_auto
  backend: ydotool          # ydotool | xdotool | xlib
  typing_delay: 0.01        # 키 입력 간 딜레이 (초)

# 단축키
hotkeys:
  trigger: ctrl+shift+space # 음성 입력 트리거
  toggle: ctrl+shift+t      # 토글 모드
  stop: ctrl+shift+x        # 중지

# 명령어
commands:
  enabled: true             # 명령어 활성화
  prefix: "명령:"           # 명령어 프리픽스
  custom_file: macros.yaml  # 사용자 정의 매크로

# 후처리
processing:
  auto_punctuation: true    # 자동 구두점
  auto_capitalization: true # 자동 대소문자
  korean_spacing: true      # 한국어 띄어쓰기

# 히스토리
history:
  enabled: true             # 히스토리 저장
  max_entries: 1000         # 최대 저장 개수
  database: history.db      # 데이터베이스 파일

# UI
ui:
  tray_icon: true           # 시스템 트레이
  notifications: true       # 알림 표시
  widget_enabled: false     # 플로팅 위젯 (Phase 2)
```

## 🧪 테스트 전략

### Unit Tests
- 각 모듈별 독립 테스트
- Mock을 사용한 외부 의존성 격리
- 커버리지 80% 이상 목표

### Integration Tests
- 오디오 → 인식 → 입력 파이프라인
- 명령어 처리 플로우
- 설정 로드/저장

### E2E Tests
- 실제 환경에서 동작 검증
- 다양한 시나리오 테스트
- 성능 벤치마크

## 📈 성능 목표

### 응답 시간
- **Faster-Whisper (base)**: <1초
- **Faster-Whisper (large-v3)**: <2초
- **Whisper (large-v3)**: <3초

### 정확도
- **한국어**: WER <10%
- **영어**: WER <5%

### 리소스 사용
- **CPU**: 대기 중 <5%, 인식 중 <30%
- **VRAM**: Faster-Whisper ~6GB, Whisper ~10GB
- **RAM**: <2GB

## 🔒 보안 및 프라이버시

### 로컬 처리
- 모든 음성 데이터는 로컬에서만 처리
- 외부 서버 전송 없음
- 네트워크 연결 불필요

### 데이터 저장
- 히스토리는 암호화 저장 (선택)
- 오디오 파일은 임시 저장 후 삭제
- 사용자 동의 없이 데이터 수집 금지

## 🤝 기여 가이드

### 개발 프로세스
1. Issue 생성 또는 선택
2. Feature 브랜치 생성
3. 코드 작성 및 테스트
4. Pull Request 제출
5. 코드 리뷰
6. 병합

### 코드 스타일
- **포맷터**: Black (line length 88)
- **린터**: Ruff
- **타입 힌트**: 모든 공개 함수/메서드
- **Docstring**: Google 스타일

## 📝 라이선스

MIT License - 자유롭게 사용, 수정, 배포 가능

## 🎉 마일스톤

- **v0.1.0** (Phase 1 완료): MVP 릴리스
- **v0.2.0** (Phase 2 완료): 실시간 인식 및 명령어
- **v0.3.0** (Phase 3 완료): GUI 및 히스토리
- **v1.0.0**: 안정화 및 공식 릴리스

---

## 📞 연락처 및 지원

- **GitHub Issues**: 버그 리포트 및 기능 요청
- **Discussions**: 질문 및 아이디어 공유
- **Email**: [프로젝트 이메일]

---

**생성일**: 2026-02-05
**마지막 업데이트**: 2026-02-05
**버전**: 1.0.0
