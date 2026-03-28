"""
토익 Part 5 문제 자동 생성기
Claude API → 구조화된 문제 JSON 반환
"""

import json
import re
import anthropic
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent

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


def generate_question(category: str, difficulty: str, exclude_sentences: list[str] | None = None) -> dict:
    client = anthropic.Anthropic()

    exclude_note = ""
    if exclude_sentences:
        samples = exclude_sentences[-5:]
        exclude_note = "\n\n이미 출제된 문장(중복 금지):\n" + "\n".join(f"- {s}" for s in samples)

    user_prompt = (
        f"카테고리: {category}\n"
        f"난이도: {difficulty} ({DIFFICULTY_MAP[difficulty]})\n"
        f"오늘 날짜: {date.today().isoformat()}"
        + exclude_note
    )

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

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
    questions_dir = ROOT / "content" / "questions"
    if not questions_dir.exists():
        return []

    files = sorted(questions_dir.glob("*.json"), reverse=True)[:n]
    sentences = []
    for f in files:
        try:
            data = json.loads(f.read_text())
            sentences.append(data["sentence"])
        except Exception:
            continue
    return sentences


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
