# 토익 Part 5 YouTube Shorts 자동화

토익 Part 5 문법 문제를 Claude AI 멀티 에이전트로 자동 생성하고, YouTube Shorts 영상으로 만들어주는 파이프라인입니다.

## 동작 방식

```
TrendFetcher → PatternAnalyzer → QuestionGenerator → QuestionReviewer → 렌더링 → MP4
```

1. **TrendFetcher**: 주 1회 웹 검색으로 최신 토익 출제 경향 파악 (캐시 기반)
2. **PatternAnalyzer**: 최근 60일 로그를 분석해 덜 나온 카테고리 자동 추천
3. **QuestionGenerator**: Claude API가 난이도별(하/중/상) 문제 생성 — 반복 어휘·보기 차단 프롬프트 주입
4. **QuestionReviewer**: 코드 구조검사 → haiku AI 내용검토 2단계 검증
5. **Renderer**: Pillow로 1080×1920 프레임 렌더링 (요일별 컬러 테마)
6. **Composer**: FFmpeg으로 프레임 + 효과음 합성 → MP4 출력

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

## 실행

```bash
# 오늘 날짜 영상 3개 생성
python run.py --count 3

# 영상 1개 생성
python run.py

# 특정 날짜로 생성
python run.py --date 20260403

# API 호출 없이 더미 문제로 테스트
python run.py --dry-run
```

생성된 영상은 `output/toeic_shorts_YYYYMMDD_N.mp4` 형식으로 저장됩니다.

## 프로젝트 구조

```
youtube-shorts-automation/
├── run.py                        # 메인 진입점
├── requirements.txt
├── config/
│   ├── settings.yaml             # 채널 설정
│   └── recent_trends.json        # 트렌드 캐시 (자동 생성)
├── content/
│   ├── question_generator.py     # Claude API 문제 생성
│   ├── question_reviewer.py      # 2단계 문제 검토 에이전트
│   ├── pattern_analyzer.py       # 출제 패턴 분석 에이전트
│   └── trend_fetcher.py          # 최신 토익 경향 수집 에이전트
├── video/
│   ├── renderer.py               # Pillow 프레임 렌더링
│   ├── composer.py               # FFmpeg 영상 합성
│   └── sound.py                  # 효과음 생성
├── logs/                         # 날짜별 생성 문제 로그 (자동 생성)
├── output/                       # 완성된 영상 저장
├── upload/                       # 공개 X
└── scheduler/                    # 공개 X
```

## 구현 현황

| 기능 | 상태 |
|------|------|
| Claude API 문제 생성 | ✅ |
| 멀티 에이전트 파이프라인 | ✅ |
| 반복 어휘·보기 중복 차단 | ✅ |
| 출제 패턴 분석 및 카테고리 추천 | ✅ |
| 최신 트렌드 수집 (웹 검색) | ✅ |
| 2단계 문제 검토 (코드 + AI) | ✅ |
| 요일별 컬러 테마 렌더링 | ✅ |
| FFmpeg MP4 인코딩 | ✅ |
| YouTube 자동 업로드 | 공개 X |
| 일일 자동 스케줄링 | 공개 X |

## API 비용

| 역할 | 모델 | 빈도 |
|------|------|------|
| 문제 생성 | claude-haiku-4-5 | 매일 × 3 |
| 문제 검토 | claude-haiku-4-5 | 매일 × 3 |
| 트렌드 조회 | claude-sonnet-4-6 | 주 1회 |

월 예상 비용: **~$0.20**

## 기술 스택

- **문제 생성**: Anthropic Claude API (haiku / sonnet)
- **이미지 렌더링**: Pillow + NumPy
- **영상 인코딩**: FFmpeg
- **패턴 분석**: 자체 로그 기반 (API 불필요)
