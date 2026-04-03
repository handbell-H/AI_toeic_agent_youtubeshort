"""
토익 Part 5 문제 자동 생성기
Claude API → 구조화된 문제 JSON 반환
"""

import json
import re
import time
from collections import Counter
import anthropic
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent

_STOP_WORDS = {
    "the", "a", "an", "is", "was", "are", "were", "be", "been", "has", "have",
    "had", "will", "would", "can", "could", "should", "may", "might", "do",
    "does", "did", "of", "in", "on", "at", "to", "for", "with", "by", "from",
    "that", "which", "and", "or", "but", "not", "no", "it", "its", "this",
    "these", "their", "our", "we", "he", "she", "they", "all", "as", "if",
    "so", "than", "more", "most", "very", "new", "next", "after", "before",
    "during", "since", "per", "each", "also", "please", "mr", "ms", "your",
    "been", "both", "such", "into", "just", "about", "when", "while",
}

DIFFICULTY_MAP = {
    "easy":   "600~700점 수준, 기본 문법 1가지만 테스트",
    "medium": "750~850점 수준, 실전 어휘+문법 복합",
    "hard":   "900점 이상 수준, 혼동하기 쉬운 고급 포인트",
}

SYSTEM_PROMPT = """당신은 20년 경력의 토익 전문 강사입니다.
실제 토익 시험과 동일한 형식으로 Part 5 문제를 출제하세요.

반드시 아래 JSON 형식만 반환하세요. 마크다운, 설명, 백틱 없이 순수 JSON만.

{
  "sentence": "빈칸이 _____ 로 표시된 완성된 문장",
  "choices": {
    "A": "보기A",
    "B": "보기B",
    "C": "보기C",
    "D": "보기D"
  },
  "answer": "A",
  "level": "easy|medium|hard",
  "category": "문법 카테고리",
  "explanation_full": "토익 강사 스타일 상세해설. 왜 이 자리에 이 품사/형태가 와야 하는지 문법 구조를 짚고, 각 오답이 왜 틀렸는지 한 줄씩 명확히 설명. 수험생 눈높이의 구어체 한국어 4~5문장.",
  "explanation_short": "핵심공식 한 줄. 수식처럼 압축. 예) be pp 사이는 부사자리 / to 뒤는 동사원형 / 접속사 뒤엔 완전한 절"
}"""


def generate_question(
    category: str,
    difficulty: str,
    exclude_sentences: list[str] | None = None,
    exclude_vocab: list[str] | None = None,
    exclude_choice_words: list[str] | None = None,
    trend_context: str = "",
    pattern_context: str = "",
    feedback: str = "",
) -> dict:
    client = anthropic.Anthropic()

    exclude_note = ""
    if exclude_sentences:
        samples = exclude_sentences[-5:]
        exclude_note = "\n\n출제 금지 문장:\n" + "\n".join(f"- {s}" for s in samples)

    vocab_note = ""
    if exclude_vocab:
        vocab_note = "\n\n사용 금지 어휘 (문장에 반복 사용됨):\n" + ", ".join(exclude_vocab)

    choice_note = ""
    if exclude_choice_words:
        choice_note = "\n\n보기(A/B/C/D)에 사용 금지 단어 (최근 반복 출제됨 — 반드시 다른 표현으로):\n" + ", ".join(exclude_choice_words)

    trend_note = f"\n\n{trend_context}" if trend_context else ""
    pattern_note = f"\n\n{pattern_context}" if pattern_context else ""
    feedback_note = f"\n\n[이전 검토 피드백 — 반드시 반영]\n{feedback}" if feedback else ""

    user_prompt = (
        f"카테고리: {category}\n"
        f"난이도: {difficulty} ({DIFFICULTY_MAP[difficulty]})\n"
        f"오늘 날짜: {date.today().isoformat()}"
        + exclude_note
        + vocab_note
        + choice_note
        + trend_note
        + pattern_note
        + feedback_note
    )

    for attempt in range(3):
        try:
            message = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            break
        except anthropic.RateLimitError:
            if attempt == 2:
                raise
            wait = 60
            print(f"\n    [대기] Rate limit — {wait}초 후 재시도...", end=" ", flush=True)
            time.sleep(wait)

    raw = message.content[0].text.strip()
    raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()

    question = json.loads(raw)
    question["generated_at"] = date.today().isoformat()
    return question


def save_question(question: dict, output_dir: Path | None = None) -> Path:
    if output_dir is None:
        output_dir = ROOT / "content" / "questions"
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{question['generated_at']}.json"
    path = output_dir / filename
    path.write_text(json.dumps(question, ensure_ascii=False, indent=2))
    print(f"✅ 저장 완료: {path}")
    return path


def load_recent_sentences(n: int = 30) -> list[str]:
    log_dir = ROOT / "logs"
    if not log_dir.exists():
        return []

    files = sorted(log_dir.glob("*.json"), reverse=True)[:n]
    sentences = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else [data]
            for q in items:
                if s := q.get("sentence"):
                    sentences.append(s)
        except Exception:
            try:
                data = json.loads(f.read_text(encoding="cp949"))
                items = data if isinstance(data, list) else [data]
                for q in items:
                    if s := q.get("sentence"):
                        sentences.append(s)
            except Exception:
                continue
    return sentences[-n:]


def load_frequent_vocab(top_n: int = 20) -> list[str]:
    """최근 로그에서 자주 쓰인 어휘 추출 (문장 기준, 중복 방지용)"""
    log_dir = ROOT / "logs"
    if not log_dir.exists():
        return []

    words: list[str] = []
    for f in sorted(log_dir.glob("*.json"), reverse=True)[:14]:  # 최근 2주
        try:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                data = json.loads(f.read_text(encoding="cp949"))
            items = data if isinstance(data, list) else [data]
            for q in items:
                text = q.get("sentence", "")
                words.extend(re.findall(r"[a-zA-Z']{4,}", text.lower()))
        except Exception:
            continue

    counts = Counter(w for w in words if w not in _STOP_WORDS)
    return [w for w, c in counts.most_common(top_n) if c >= 2]


def load_used_choice_words(top_n: int = 30) -> list[str]:
    """최근 로그에서 보기(A/B/C/D)로 쓰인 단어 추출 — 보기 중복 방지용"""
    log_dir = ROOT / "logs"
    if not log_dir.exists():
        return []

    words: list[str] = []
    for f in sorted(log_dir.glob("*.json"), reverse=True)[:14]:  # 최근 2주
        try:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                data = json.loads(f.read_text(encoding="cp949"))
            items = data if isinstance(data, list) else [data]
            for q in items:
                for v in q.get("choices", {}).values():
                    # 보기는 단어 1~3개 수준 — 전체 표현 그대로 수집
                    stripped = v.strip().lower()
                    if stripped:
                        words.append(stripped)
                    # 개별 단어도 추출 (복합 보기 대비)
                    words.extend(re.findall(r"[a-zA-Z']{4,}", stripped))
        except Exception:
            continue

    counts = Counter(w for w in words if w not in _STOP_WORDS)
    return [w for w, c in counts.most_common(top_n) if c >= 2]


if __name__ == "__main__":
    import yaml

    settings = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())
    categories = settings["content"]["grammar_categories"]
    difficulties = settings["content"]["difficulty_rotation"]

    weekday = date.today().weekday()
    category   = categories[weekday % len(categories)]
    difficulty = difficulties[weekday % len(difficulties)]

    print(f"📅 {date.today()} | {category} | {difficulty}")

    recent   = load_recent_sentences()
    question = generate_question(category, difficulty, exclude_sentences=recent)

    print(json.dumps(question, ensure_ascii=False, indent=2))
    save_question(question)
