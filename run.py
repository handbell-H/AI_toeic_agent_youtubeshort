"""
run.py — 토익 Part 5 숏폼 영상 생성 파이프라인

사용법:
  python run.py --count 3        # 3개 만들때
  python run.py                  # 오늘 날짜 영상 생성
  python run.py --date 20260323  # 특정 날짜로 생성
  python run.py --dry-run        # API 호출 없이 더미 문제로 테스트
"""

import argparse
import json
import os
import sys
import time
from datetime import date, datetime
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from content.question_generator import generate_question, load_recent_sentences, load_frequent_vocab, load_used_choice_words
from content.pattern_analyzer import recommend_categories, summary_for_prompt
from content.question_reviewer import review_question
from content.trend_fetcher import is_stale, fetch_trends, save_trends, load_trends, format_trend_context
from video.composer import build_video

OUTPUT_DIR = ROOT / "output"
LOG_DIR    = ROOT / "logs"

LEVEL_MAP = {
    "easy":   "하",
    "medium": "중",
    "hard":   "상",
}

DUMMY_QUESTIONS = [
    {
        "sentence": "Please _____ the form and return it by Friday.",
        "choices": {"A": "complete", "B": "completed", "C": "completing", "D": "completion"},
        "answer": "A",
        "level": "하",
        "explanation_full": (
            "정답은 A, complete예요. Please 뒤에는 반드시 동사원형이 와야 합니다. "
            "이건 명령문의 기본 구조예요. B의 completed는 과거형이라 명령문에 쓸 수 없고, "
            "C의 completing은 동명사라 동사 역할을 못 해요. D의 completion은 아예 명사라 탈락이에요."
        ),
        "explanation_short": "Please + 동사원형 → 명령문 공식",
    },
    {
        "sentence": "The new policy will be _____ implemented across all departments next quarter.",
        "choices": {"A": "full", "B": "fully", "C": "fullness", "D": "fuller"},
        "answer": "B",
        "level": "중",
        "explanation_full": (
            "정답은 B, fully예요. be동사와 과거분사(implemented) 사이는 부사 자리입니다. "
            "동사를 수식하는 건 부사의 역할이고, fully가 바로 full의 부사형이에요. "
            "A의 full은 형용사, C의 fullness는 명사, D의 fuller는 비교급 형용사라 모두 탈락이에요."
        ),
        "explanation_short": "be pp 사이 → 부사자리",
    },
    {
        "sentence": "_____ the merger was finalized, both companies resumed normal operations.",
        "choices": {"A": "Despite", "B": "Once", "C": "However", "D": "Therefore"},
        "answer": "B",
        "level": "상",
        "explanation_full": (
            "정답은 B, Once예요. 빈칸 뒤에 완전한 절이 오므로 접속사가 필요합니다. "
            "Once는 '~하자마자, ~한 이후'의 시간 접속사예요. "
            "A의 Despite는 전치사라 명사(구)만 받고, "
            "C의 However와 D의 Therefore는 부사라 절을 연결할 수 없어요."
        ),
        "explanation_short": "빈칸 뒤 완전한 절 → 접속사만 가능",
    },
]


def check_api_key():
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key or not key.startswith("sk-"):
        print("[오류] ANTHROPIC_API_KEY 환경변수가 없거나 올바르지 않아요.")
        print("   export ANTHROPIC_API_KEY='sk-ant-...'")
        sys.exit(1)


def _refresh_trends_if_needed() -> str:
    """트렌드 파일이 7일 이상 지났으면 갱신, 항상 context 문자열 반환"""
    if is_stale(days=7):
        print("  트렌드 갱신 중 (웹 검색)...", end=" ", flush=True)
        try:
            trends = fetch_trends()
            save_trends(trends)
            print("OK")
        except Exception as e:
            print(f"[경고] 트렌드 갱신 실패 ({e}), 기존 파일 사용")
    return format_trend_context(load_trends())


def generate_three_questions(trend_context: str = "") -> list[dict]:
    """하/중/상 문제 3개를 순서대로 생성 (패턴 분석 + 검토 포함)"""
    difficulties = ["easy", "medium", "hard"]

    # 1. 최근 출제 패턴 분석 → 카테고리 추천
    recommended = recommend_categories(difficulties)
    pattern_context = summary_for_prompt(days=14)

    # 3. 최근 문장 목록 + 자주 쓰인 어휘 + 보기 단어 (중복 방지용)
    recent_sentences = load_recent_sentences(30)
    frequent_vocab = load_frequent_vocab(top_n=20)
    used_choice_words = load_used_choice_words(top_n=30)
    if frequent_vocab:
        print(f"  반복 어휘 차단: {', '.join(frequent_vocab[:10])}{'...' if len(frequent_vocab) > 10 else ''}")
    if used_choice_words:
        print(f"  반복 보기 차단: {', '.join(used_choice_words[:10])}{'...' if len(used_choice_words) > 10 else ''}")
    recent_questions: list[dict] = []  # 검토 에이전트용

    questions = []
    for difficulty in difficulties:
        category = recommended[difficulty]
        level_kr = LEVEL_MAP[difficulty]
        print(f"  생성 중: {level_kr} ({category}) ...", end=" ", flush=True)

        feedback = ""
        raw = {}
        for attempt in range(2):  # 최초 1회 + 재시도 1회
            raw = generate_question(
                category,
                difficulty,
                exclude_sentences=recent_sentences,
                exclude_vocab=frequent_vocab,
                exclude_choice_words=used_choice_words,
                trend_context=trend_context,
                pattern_context=pattern_context,
                feedback=feedback,
            )

            review = review_question(raw, difficulty, recent_questions)
            if review["pass"]:
                break

            issues = ", ".join(review["issues"])
            feedback = review["suggestions"]
            print(f"\n    [재생성 {attempt + 1}/3] {issues}", end=" ", flush=True)
        else:
            # 3회 모두 실패해도 마지막 생성 결과 사용
            print("\n    [경고] 3회 검토 실패, 마지막 결과 사용", end=" ", flush=True)

        q = {
            "sentence":          raw.get("sentence", ""),
            "choices":           raw.get("choices", {}),
            "answer":            raw.get("answer", "A"),
            "level":             LEVEL_MAP.get(raw.get("level", difficulty), level_kr),
            "explanation_full":  raw.get("explanation_full", ""),
            "explanation_short": raw.get("explanation_short", ""),
            "category":          raw.get("category", category),
            "generated_at":      raw.get("generated_at", date.today().isoformat()),
        }
        questions.append(q)
        recent_sentences.append(q["sentence"])
        recent_questions.append(q)
        print("OK")
        time.sleep(10)  # rate limit 방지

    return questions


def save_questions_log(questions: list[dict], date_str: str):
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"{date_str}.json"
    path.write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  문제 로그 저장: {path.name}")


def main(trend_context: str = ""):
    parser = argparse.ArgumentParser()
    parser.add_argument("--date",    default=None, help="날짜 (YYYYMMDD). 기본값: 오늘")
    parser.add_argument("--dry-run", action="store_true", help="API 호출 없이 더미 문제로 테스트")
    parser.add_argument("--count",   default=1, type=int, help="생성할 영상 개수 (기본값: 1)")
    args = parser.parse_args()

    date_str   = args.date or datetime.now().strftime("%Y%m%d")
    existing = list(OUTPUT_DIR.glob(f"toeic_shorts_{date_str}_*.mp4"))
    episode = len(existing) + 1
    output_path = OUTPUT_DIR / f"toeic_shorts_{date_str}_{episode}.mp4"

    print(f"\n{'='*50}")
    print(f"  토익 Part 5 숏폼 생성")
    print(f"  날짜: {date_str}")
    print(f"  출력: {output_path}")
    print(f"{'='*50}\n")

    # 문제 생성
    if args.dry_run:
        print("[dry-run] 더미 문제 사용\n")
        questions = DUMMY_QUESTIONS
    else:
        print("[생성] 문제 생성 중...\n")
        questions = generate_three_questions(trend_context=trend_context)
        save_questions_log(questions, date_str)

    # 영상 합성
    print("\n[합성] 영상 합성 중...\n")
    build_video(questions, str(output_path))

    print(f"\n완료!")
    print(f"   파일: {output_path}")
    print(f"   크기: {output_path.stat().st_size / 1024:.0f} KB")
    print(f"\n유튜브에 직접 업로드하세요!")


if __name__ == "__main__":
    args_pre = argparse.ArgumentParser(add_help=False)
    args_pre.add_argument("--count", default=1, type=int)
    args_pre.add_argument("--dry-run", action="store_true")
    pre, _ = args_pre.parse_known_args()

    # 트렌드는 전체 세션에서 1번만 조회
    _trend_context = ""
    if not pre.dry_run:
        check_api_key()
        _trend_context = _refresh_trends_if_needed()

    for i in range(pre.count):
        if pre.count > 1:
            print(f"\n{'='*50}")
            print(f"  {i+1}/{pre.count}번째 영상")
        main(trend_context=_trend_context)
