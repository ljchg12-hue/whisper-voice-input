# 🎤 Voice Input Assistant for Linux

> 빠르고 정확한 Linux용 음성 입력 도구 - 대화형 개발을 위한 완벽한 솔루션

[![Python Version](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-in%20development-yellow.svg)]()

## ✨ 주요 기능

- 🚀 **빠른 응답**: Faster-Whisper로 1초 이내 응답
- 🎯 **높은 정확도**: Whisper large-v3로 고품질 인식
- 🌍 **다국어 지원**: 한국어, 영어, 일본어, 중국어 등
- 🔒 **완전 오프라인**: 로컬 실행, 프라이버시 보호
- ⌨️ **시스템 전역**: 모든 애플리케이션에서 사용 가능
- 🎨 **확장 가능**: 플러그인 시스템, 사용자 정의 명령어

## 🎬 데모

```bash
# Ctrl+Shift+Space를 누르고 말하기
"안녕하세요, 이것은 음성 입력 테스트입니다."

# 자동으로 활성 창에 입력됨
→ 안녕하세요, 이것은 음성 입력 테스트입니다.
```

## 📦 설치

### 시스템 요구사항

- **OS**: Ubuntu 22.04+ / Fedora 39+ / Arch Linux
- **Python**: 3.10 이상
- **VRAM**: 8GB+ (권장: 12GB+)
- **RAM**: 8GB+
- **CUDA**: 12.0+ (선택, GPU 사용 시)

### 빠른 설치

```bash
# 1. 시스템 패키지 설치 (Ubuntu/Debian)
sudo apt install -y portaudio19-dev python3-dev ydotool libxdo-dev

# 2. ydotool 설정
sudo systemctl enable ydotool
sudo systemctl start ydotool
sudo usermod -aG input $USER
# 로그아웃 후 다시 로그인

# 3. Python 패키지 설치 (향후)
pip install voice-input-linux

# 4. 첫 실행 (모델 자동 다운로드)
voice-input --setup
```

### 수동 설치 (개발 버전)

```bash
# 1. 저장소 클론
git clone https://github.com/yourusername/voice-input-linux.git
cd voice-input-linux

# 2. 가상 환경 생성
python3 -m venv venv
source venv/bin/activate

# 3. 의존성 설치
pip install -r requirements.txt

# 4. 개발 모드로 설치
pip install -e .

# 5. 첫 실행
python -m src.main --setup
```

## 🚀 사용법

### 독립 실행 스크립트 (즉시 사용 가능)

```bash
# 마이크 진단 도구 실행
python mic_diagnostic.py

# 음성 입력 도구 - 대화형 모드
python voice_input.py

# 음성 입력 도구 - 5초 녹음 후 인식
python voice_input.py --record 5

# 음성 입력 도구 - 실시간 스트리밍 모드
python voice_input.py --stream

# 음성 입력 도구 - 모델 지정
python voice_input.py --model large --language ko
```

### 기본 사용 (패키지 설치 후)

```bash
# 백그라운드 실행
voice-input

# 설정 파일 지정
voice-input --config my-config.yaml

# 디버그 모드
voice-input --debug
```

### 단축키

- **Ctrl+Shift+Space**: 음성 입력 시작/종료 (푸시-투-톡)
- **Ctrl+Shift+T**: 토글 모드 (한 번 누르면 계속 녹음)
- **Ctrl+Shift+X**: 강제 중지

### 음성 명령어

입력 중 음성 명령어를 사용할 수 있습니다:

```
"새 줄"          → Enter 키
"삭제"           → Backspace
"탭"             → Tab 키
"마침표"         → .
"쉼표"           → ,
"느낌표"         → !
"물음표"         → ?
```

## ⚙️ 설정

### 기본 설정 파일 생성

```bash
voice-input --generate-config > ~/.config/voice-input/config.yaml
```

### 설정 예제

```yaml
general:
  language: ko              # 인식 언어

recognition:
  engine: faster-whisper    # 인식 엔진
  model: base               # 모델 크기
  device: cuda              # cuda | cpu

input:
  method: keyboard          # 입력 방식
  backend: ydotool          # ydotool | xdotool

hotkeys:
  trigger: ctrl+shift+space # 트리거 단축키
```

자세한 설정은 [설정 가이드](docs/configuration.md)를 참조하세요.

## 📚 문서

- [설치 가이드](docs/installation.md)
- [설정 가이드](docs/configuration.md)
- [사용법](docs/usage.md)
- [개발 가이드](docs/development.md)
- [API 문서](docs/api.md)
- [FAQ](docs/faq.md)

## 🗺️ 로드맵

### Phase 1: MVP (현재) - 2주
- [x] 프로젝트 계획서 작성
- [x] 기본 음성 인식 (faster-whisper 통합)
- [x] 마이크 진단 도구 (mic_diagnostic.py)
- [x] 독립 실행 스크립트 (voice_input.py)
- [ ] 키보드 시뮬레이션
- [ ] 단축키 시스템
- [ ] 터미널 UI

### Phase 2: 고급 기능 - 3주
- [ ] 실시간 스트리밍 인식
- [ ] 음성 명령어 처리
- [ ] 텍스트 후처리
- [ ] 플로팅 위젯 UI

### Phase 3: 완성도 향상 - 2주
- [ ] 히스토리 및 통계
- [ ] GUI 설정 창
- [ ] 성능 최적화
- [ ] 패키징 및 배포

## 🤝 기여하기

기여를 환영합니다! 다음 방법으로 참여할 수 있습니다:

1. 🐛 **버그 리포트**: [Issues](https://github.com/yourusername/voice-input-linux/issues)에 등록
2. 💡 **기능 제안**: [Discussions](https://github.com/yourusername/voice-input-linux/discussions)에서 논의
3. 🔧 **Pull Request**: [기여 가이드](CONTRIBUTING.md) 참조

### 개발 환경 설정

```bash
# 개발 의존성 설치
pip install -r requirements-dev.txt

# 테스트 실행
pytest tests/

# 코드 포맷팅
black src/ tests/

# 린팅
ruff check src/ tests/

# 타입 체크
mypy src/
```

## 🙏 감사의 말

이 프로젝트는 다음 오픈소스 프로젝트들로부터 영감을 받았습니다:

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) - CTranslate2 기반 Whisper 구현
- [SoupaWhisper](https://www.ksred.com/soupawhisper-how-i-replaced-superwhisper-on-linux/) - Mac SuperWhisper의 Linux 포트
- [WhisperNow](https://github.com/shinglyu/WhisperNow) - Linux 음성 입력 도구
- [nerd-dictation](https://github.com/ideasman42/nerd-dictation) - VOSK 기반 음성 입력

## 📄 라이선스

MIT License - 자세한 내용은 [LICENSE](LICENSE) 참조

## 📞 연락처

- **GitHub**: [yourusername/voice-input-linux](https://github.com/yourusername/voice-input-linux)
- **Issues**: [버그 리포트 및 기능 요청](https://github.com/yourusername/voice-input-linux/issues)
- **Discussions**: [질문 및 아이디어 공유](https://github.com/yourusername/voice-input-linux/discussions)

## ⭐ Star History

프로젝트가 도움이 되었다면 ⭐️ Star를 눌러주세요!

---

**Made with ❤️ for the Linux community**
