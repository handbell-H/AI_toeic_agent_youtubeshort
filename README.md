# 토익 Part 5 YouTube Shorts 자동화

토익 Part 5 문법 문제를 Claude AI로 자동 생성하고, YouTube Shorts 영상으로 만들어주는 파이프라인입니다.

## 동작 방식

```
Claude API → 문제 생성 → Pillow 프레임 렌더링 → FFmpeg MP4 인코딩
```

1. Claude API가 토익 Part 5 문제를 난이도별(하/중/상)로 3개 생성
2. Pillow로 1080×1920 프레임을 직접 렌더링 (다크 테마)
3. FFmpeg으로 프레임 + 효과음을 합성해 MP4 출력

### 영상 구조 (총 38초)

| 구간 | 시간 |
|------|------|
| Q1 문제 + 카운트다운(5초) + 해설 | 11초 |
| Q2 전환 + 문제 + 카운트다운 + 해설 | 12초 |
| Q3 전환 + 문제 + 카운트다운 + 해설 | 12초 |
| 아웃트로 | 3초 |

## 설치

### 요구사항
- Python 3.10+
- FFmpeg (시스템에 설치 및 PATH 등록 필요)

```bash
# FFmpeg 설치 (Windows)
winget install ffmpeg

# 패키지 설치
pip install -r requirements.txt
```

### API 키 설정

```bash
# 환경변수로 설정 (권장)
export ANTHROPIC_API_KEY="sk-ant-..."

# Windows
set ANTHROPIC_API_KEY=sk-ant-...
```

또는 `config/secrets.example.yaml`을 복사해 `config/secrets.yaml`로 저장 후 키를 입력하세요.
`secrets.yaml`은 `.gitignore`에 포함되어 있어 커밋되지 않습니다.

## 실행

```bash
# 오늘 날짜 영상 1개 생성
python run.py

# 영상 3개 연속 생성
python run.py --count 3

# 특정 날짜로 생성
python run.py --date 20260328

# API 호출 없이 더미 문제로 테스트
python run.py --dry-run
```

생성된 영상은 `output/toeic_shorts_YYYYMMDD_N.mp4` 형식으로 저장됩니다.

## 프로젝트 구조

```
youtube-shorts-automation/
├── run.py                     # 메인 진입점
├── requirements.txt
├── config/
│   ├── settings.yaml          # 채널 설정 (문법 카테고리, 난이도 등)
│   └── secrets.example.yaml   # API 키 설정 템플릿
├── content/
│   └── question_generator.py  # Claude API로 문제 생성
├── video/
│   ├── renderer.py            # Pillow 프레임 렌더링
│   ├── composer.py            # FFmpeg 영상 합성
│   └── sound.py               # 효과음 생성 (사인파 기반)
├── upload/                    # YouTube 업로드 (미구현)
└── scheduler/                 # 자동 스케줄링 (미구현)
```

## 구현 현황

| 기능 | 상태 |
|------|------|
| Claude API 문제 생성 | ✅ 완료 |
| Pillow 프레임 렌더링 | ✅ 완료 |
| FFmpeg MP4 인코딩 | ✅ 완료 |
| 효과음 생성 (사인파) | ✅ 완료 |
| 중복 문제 방지 | ✅ 완료 |
| Google TTS 음성 합성 | 🔧 미구현 |
| YouTube 자동 업로드 | 🔧 미구현 |
| 일일 자동 스케줄링 | 🔧 미구현 |

## 기술 스택

- **문제 생성**: Anthropic Claude API
- **이미지 렌더링**: Pillow
- **영상 인코딩**: FFmpeg
- **설정 관리**: PyYAML
