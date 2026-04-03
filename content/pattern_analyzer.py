"""
출제 패턴 분석기
최근 로그를 읽어 카테고리·난이도 분포를 분석하고,
다음 출제 카테고리를 추천한다.
"""

import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent

ALL_CATEGORIES = [
    "품사 (부사 자리)",
    "품사 (형용사 자리)",
    "품사 (명사 자리)",
    "동사 형태 (시제)",
    "동사 형태 (수 일치)",
    "to부정사 vs 동명사",
    "전치사",
    "접속사 vs 전치사",
    "관계대명사",
    "분사 (현재분사 vs 과거분사)",
    "수동태",
    "가정법",
    "어휘 (동사 혼동)",
    "어휘 (명사 혼동)",
    "어휘 (형용사 혼동)",
]


def _parse_date(s: str) -> date | None:
    try:
        return date.fromisoformat(s)
    except Exception:
        return None


def load_all_questions(days: int = 60) -> list[dict]:
    log_dir = ROOT / "logs"
    if not log_dir.exists():
        return []

    cutoff = date.today() - timedelta(days=days)
    questions = []
    for f in sorted(log_dir.glob("*.json")):
        raw_stem = f.stem  # e.g. "20260327"
        if len(raw_stem) == 8:
            log_date = _parse_date(f"{raw_stem[:4]}-{raw_stem[4:6]}-{raw_stem[6:8]}")
            if log_date and log_date < cutoff:
                continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            questions.extend(data if isinstance(data, list) else [data])
        except Exception:
            continue
    return questions


def analyze(days: int = 60) -> dict:
    questions = load_all_questions(days)
    cat_counter: Counter = Counter()
    level_counter: Counter = Counter()
    recent_cats: list[str] = []  # 최근 7일 카테고리

    cutoff_7 = date.today() - timedelta(days=7)

    for q in questions:
        cat = q.get("category", "")
        lvl = q.get("level", "")
        generated = q.get("generated_at", "")

        cat_counter[cat] += 1
        level_counter[lvl] += 1

        d = _parse_date(generated)
        if d and d >= cutoff_7:
            recent_cats.append(cat)

    return {
        "total_questions": len(questions),
        "category_counts": dict(cat_counter),
        "level_counts": dict(level_counter),
        "recent_categories": recent_cats,
    }


def recommend_categories(difficulties: list[str]) -> dict[str, str]:
    """
    각 난이도별로 다음에 출제할 카테고리를 추천한다.
    - 최근 7일 내 나온 카테고리는 우선순위 하락
    - 전체 출제 횟수가 적은 카테고리 우선
    - 같은 세트 안에서 중복 카테고리 배제
    """
    stats = analyze()
    cat_counts = stats["category_counts"]
    recent_set = set(stats["recent_categories"])

    # 정렬 키: (최근 나왔으면 1, 아니면 0), (총 출제 횟수 오름차순)
    sorted_cats = sorted(
        ALL_CATEGORIES,
        key=lambda c: (1 if c in recent_set else 0, cat_counts.get(c, 0)),
    )

    recommendations: dict[str, str] = {}
    used: set[str] = set()
    for difficulty in difficulties:
        for cat in sorted_cats:
            if cat not in used:
                recommendations[difficulty] = cat
                used.add(cat)
                break

    return recommendations


def summary_for_prompt(days: int = 14) -> str:
    """문제 생성 프롬프트에 삽입할 간략 분석 요약"""
    stats = analyze(days=days)
    recent = stats["recent_categories"]
    if not recent:
        return ""

    from collections import Counter
    top = Counter(recent).most_common(5)
    lines = ["[최근 출제 패턴 (중복 자제 요청)]"]
    lines.append("최근 자주 나온 카테고리: " + ", ".join(f"{c}({n}회)" for c, n in top))
    return "\n".join(lines)


if __name__ == "__main__":
    stats = analyze()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    recs = recommend_categories(["easy", "medium", "hard"])
    print("\n추천 카테고리:", json.dumps(recs, ensure_ascii=False))
    print("\n프롬프트 요약:\n", summary_for_prompt())
