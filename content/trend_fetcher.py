"""
토익 Part 5 최신 출제 경향 수집기
Claude API web_search tool로 최신 경향 파악 → config/recent_trends.yaml 저장
주 1회 실행 권장 (run.py에서 자동 체크)
"""

import json
import re
import anthropic
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
TRENDS_FILE = ROOT / "config" / "recent_trends.json"

SEARCH_PROMPT = """웹 검색을 통해 최근 1~2년간 토익 Part 5 출제 경향을 조사해주세요.

조사 항목:
1. 최근 토익에서 자주 출제되는 문법/어휘 카테고리 (빈도 높은 순)
2. 최근 강화되거나 새롭게 등장한 출제 패턴
3. 어휘 문제에서 자주 혼동되는 표현 유형

조사 후 아래 JSON 형식으로만 답하세요. 마크다운·백틱·설명 없이 순수 JSON만.

{
  "frequent_categories": ["카테고리1", "카테고리2"],
  "emerging_patterns": ["패턴 설명1", "패턴 설명2"],
  "vocab_focus": ["어휘 유형1", "어휘 유형2"],
  "notes": "기타 참고사항"
}
"""


def fetch_trends() -> dict:
    client = anthropic.Anthropic()

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tools=[{"type": "web_search_20250305", "name": "web_search"}],
        messages=[{"role": "user", "content": SEARCH_PROMPT}],
    )

    text = ""
    for block in response.content:
        if hasattr(block, "text"):
            text += block.text

    # JSON 블록 추출 — 여러 전략 순차 시도
    candidate = None

    # 1) ```json ... ``` 블록
    match = re.search(r"```json\s*(.*?)```", text, re.DOTALL)
    if match:
        candidate = match.group(1).strip()

    # 2) ``` ... ``` 블록
    if not candidate:
        match = re.search(r"```\s*(.*?)```", text, re.DOTALL)
        if match:
            candidate = match.group(1).strip()

    # 3) { ... } 가장 바깥 중괄호
    if not candidate:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            candidate = match.group(0)

    if candidate:
        try:
            trends = json.loads(candidate)
            trends["fetched_at"] = date.today().isoformat()
            return trends
        except json.JSONDecodeError:
            pass

    # 파싱 실패 시 — fetched_at만 기록한 최소 결과 반환 (재호출 방지)
    return {
        "fetched_at": date.today().isoformat(),
        "frequent_categories": [],
        "emerging_patterns": [],
        "vocab_focus": [],
        "notes": "파싱 실패 — 다음 갱신 주기에 재시도",
    }


def save_trends(trends: dict):
    TRENDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    TRENDS_FILE.write_text(json.dumps(trends, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  트렌드 저장: {TRENDS_FILE.name}")


def load_trends() -> dict:
    if not TRENDS_FILE.exists():
        return {}
    try:
        return json.loads(TRENDS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def is_stale(days: int = 7) -> bool:
    trends = load_trends()
    fetched = trends.get("fetched_at")
    if not fetched:
        return True
    return (date.today() - date.fromisoformat(fetched)).days >= days


def format_trend_context(trends: dict) -> str:
    """프롬프트에 삽입할 트렌드 요약 문자열 반환"""
    if not trends:
        return ""

    lines = ["[최신 토익 출제 경향 참고 (참고용, 강제 아님)]"]

    cats = trends.get("frequent_categories", [])
    if cats:
        lines.append("최근 자주 출제: " + ", ".join(cats[:5]))

    patterns = trends.get("emerging_patterns", [])
    if patterns:
        lines.append("주목 패턴: " + " / ".join(patterns[:3]))

    vocab = trends.get("vocab_focus", [])
    if vocab:
        lines.append("어휘 포인트: " + " / ".join(vocab[:3]))

    return "\n".join(lines)


if __name__ == "__main__":
    print("🔍 최신 토익 출제 경향 조사 중...")
    trends = fetch_trends()
    save_trends(trends)
    print(json.dumps(trends, ensure_ascii=False, indent=2))
